$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw 'Create backend/.venv and install requirements.txt first. See README.md.'
}

# Process-only overrides: keep the Oracle configuration in .env intact.
$env:DATABASE_URL = 'sqlite:///' + (Join-Path $PSScriptRoot 'data\fuelfinder.db').Replace('\', '/')
$env:ENVIRONMENT = 'local'
$env:CORS_ORIGINS = 'http://localhost:5173,http://127.0.0.1:5173'
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
exit $LASTEXITCODE
