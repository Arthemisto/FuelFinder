$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$oracleLocalPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $oracleLocalPython)) { throw 'Create backend/.venv and install requirements first.' }
if (-not (Test-Path '.env.oracle.local')) { throw 'Create .env.oracle.local from .env.oracle.local.example first.' }

& $oracleLocalPython -c @'
from dotenv import load_dotenv
from sqlalchemy.engine import make_url
load_dotenv('.env.oracle.local', override=True)
from app.config import settings
url = make_url(settings.database_url)
if url.get_backend_name() != 'oracle' or url.host not in ('localhost', '127.0.0.1'):
    raise SystemExit('Refusing to run: .env.oracle.local must target a local Oracle instance.')
import uvicorn
uvicorn.run('app.main:app', host='127.0.0.1', port=8000, proxy_headers=False)
'@
exit $LASTEXITCODE
