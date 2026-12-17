param(
    [ValidateSet('oracle', 'sqlite')][string]$Database = 'oracle',
    [switch]$Build,
    [switch]$Stop
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.env.docker.local')) {
    throw 'Create .env.docker.local from its example or use tools/prepare_docker_local.py with backend/.venv Python.'
}
$localComposeArgs = @('compose', '--env-file', '.env.docker.local', '-p', 'fuelfinder-local', '-f', 'compose.local.yml', '-f', "compose.$Database.yml")
if ($Stop) {
    & docker @localComposeArgs down
    exit $LASTEXITCODE
}
& docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop first.' }
$existingLocalNetwork = & docker network ls --filter 'name=^fuelfinder-local$' --format '{{.Name}}'
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect Docker networks.' }
if (-not $existingLocalNetwork) {
    & docker network create fuelfinder-local
    if ($LASTEXITCODE -ne 0) { throw 'Cannot create local Docker network.' }
}
if ($Database -eq 'oracle') {
    $oracleState = & docker inspect oraxe --format '{{.State.Running}}'
    if ($LASTEXITCODE -ne 0) { throw 'Existing local Oracle container oraxe is required.' }
    if ($oracleState -ne 'true') {
        & docker start oraxe
        if ($LASTEXITCODE -ne 0) { throw 'Cannot start oraxe.' }
    }
    $oracleNetworks = & docker inspect oraxe --format '{{json .NetworkSettings.Networks}}' | ConvertFrom-Json
    if (-not ($oracleNetworks.PSObject.Properties.Name -contains 'fuelfinder-local')) {
        & docker network connect fuelfinder-local oraxe
        if ($LASTEXITCODE -ne 0) { throw 'Cannot connect oraxe to the local app network.' }
    }
    $oracleReadyBy = (Get-Date).AddSeconds(180)
    do {
        & docker exec oraxe healthcheck.sh 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { break }
        if ((Get-Date) -ge $oracleReadyBy) { throw 'Oracle is not ready yet. Inspect its container logs.' }
        Write-Output 'Waiting for local Oracle...'
        Start-Sleep -Seconds 3
    } while ($true)
} elseif (-not (Test-Path 'backend/data/fuelfinder.db')) {
    throw 'Existing backend/data/fuelfinder.db is required; no empty database will be seeded automatically.'
}
& docker @localComposeArgs config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Local Compose configuration is invalid.' }
# Recreate Nginx too so its upstream DNS is refreshed after a backend switch.
$localUpArgs = @('up', '-d', '--force-recreate', '--wait', '--wait-timeout', '180')
if ($Build) { $localUpArgs += '--build' }
& docker @localComposeArgs @localUpArgs
if ($LASTEXITCODE -ne 0) { throw 'Local stack failed. Check whether a Python backend still owns port 8000.' }
Write-Output "FuelFinder ($Database): http://127.0.0.1:8080/search"
