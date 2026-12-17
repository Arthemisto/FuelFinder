$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$oracleTestPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $oracleTestPython)) { throw 'Create backend/.venv and install requirements first.' }
if (-not (Test-Path '.env.oracle.local')) { throw 'Create .env.oracle.local from .env.oracle.local.example first.' }

& $oracleTestPython -c @'
import os
from dotenv import dotenv_values
from sqlalchemy.engine import make_url
configuration = dotenv_values('.env.oracle.local')
url = configuration.get('DATABASE_URL', '')
parsed = make_url(url)
if parsed.get_backend_name() != 'oracle' or parsed.host not in ('localhost', '127.0.0.1'):
    raise SystemExit('Refusing to run: .env.oracle.local must target a local Oracle instance.')
os.environ.update(
    DATABASE_URL=url, FUELFINDER_ORACLE_TEST_URL=url, ENVIRONMENT='oracle-local-test',
    ORACLE_WALLET_LOCATION='', ORACLE_WALLET_PASSWORD='',
    SESSION_SECRET='isolated-oracle-tests-not-a-live-session-key',
)
import pytest
raise SystemExit(pytest.main(['tests/', '-q', '--tb=short']))
'@
exit $LASTEXITCODE
