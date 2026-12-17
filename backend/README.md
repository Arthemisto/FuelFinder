# FuelFinder Backend Runbook

For the verified test scope, scenarios, commands and known limitations see
[TESTING.md](../TESTING.md).

## Verified local Oracle (Windows)

The existing `oraxe` container uses Oracle XE 21c, service XEPDB1, port 1521 and
the persistent Docker volume `oradata`. Start it without recreating the volume:

```powershell
docker start oraxe
docker exec oraxe healthcheck.sh
```

From backend, create `.env.oracle.local` using `.env.oracle.local.example` and
the existing local database credentials. This profile is gitignored. Google,
Geoapify and the real session signing key continue to come from backend/.env.
Neither local script changes backend/.env or the cloud-oriented .env.compose.

Run the complete test suite against local Oracle:

```powershell
powershell -ExecutionPolicy Bypass -File .\run-oracle-tests.ps1
```

Verified result: 39 passed (including the 21 existing API tests and three opt-in
Oracle checks). With SQLite: 36 passed and the three Oracle checks skipped.
The account flow uses a mocked Google response and real Oracle transactions.
Temporary test accounts are removed; existing station and price row counts
remain unchanged. Only the missing app_users, user_sessions and user_preferences
tables are created. No seed, table drop or existing-column migration is run.

For a manual app test, stop the SQLite backend that owns port 8000, then run:

```powershell
powershell -ExecutionPolicy Bypass -File .\run-oracle-local.ps1
```

The frontend at 127.0.0.1:5173 and the configured Google callback stay the same.
To return to SQLite, stop that backend and run run-local.ps1. The launch script
is limited to localhost/127.0.0.1 Oracle targets and disables cloud wallet use.
Real Google login against Oracle and the full Docker frontend/backend stack
remain separate manual checks.

Oracle-specific fix: a new account's required name/email are set before the
first INSERT. Missing/empty names fall back to the verified email; empty strings
cannot be inserted into Oracle NOT NULL columns. Other integrity errors are
re-raised rather than being mistaken for a concurrent account creation.

## Google sign-in and sessions

Install requirements, then configure the following in the untracked `backend/.env`:

```env
GOOGLE_CLIENT_ID=your_client_id
GOOGLE_CLIENT_SECRET=your_client_secret
GOOGLE_REDIRECT_URI=http://127.0.0.1:8000/api/auth/google/callback
FRONTEND_URL=http://127.0.0.1:5173
SESSION_SECRET=your_random_signing_key
```

Generate the signing key once with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
Register the exact callback URI in Google Auth Platform (Web application client).
Use the same hostname (`127.0.0.1`) for frontend and backend during local tests.
Restart the backend after changing configuration.

The app requests only `openid email profile`. Authlib handles OAuth state, PKCE
and ID token/nonce validation. Users are identified by Google's stable `sub`,
not by email. Google access and refresh tokens are not stored.

Startup creates only missing `app_users`, `user_sessions` and `user_preferences` tables; existing
fuel data is preserved. Session cookies are HttpOnly, SameSite=Lax, scoped to
`/api`, and expire after seven days. Only a SHA-256 hash of each random session
token is stored in the DB. Login rotates the current session; POST logout
invalidates it server-side and checks the frontend Origin. Expired sessions are
rejected and cleaned up on subsequent successful logins.

For Docker, put these settings in `.env.compose`. For HTTPS deployment set both
URLs to the public HTTPS domain and register that callback in Google Console;
Secure cookies are enabled when FRONTEND_URL uses HTTPS. Keep SESSION_SECRET
stable across backend instances and restarts.

Signed-in users' fuel type and radius are saved in `user_preferences` (one row
per user, keyed by `app_users.id`). Startup creates this table if missing.
GET/PUT `/api/account/preferences` require a valid session; PUT also checks the
frontend Origin. New users receive diesel / 5 km defaults. Only supported fuel
codes and the UI's radius values are accepted; a client cannot supply user_id.
Preferences survive logout and session expiry. Addresses and geolocation are
not persisted. Private responses use `Cache-Control: no-store`.

Endpoints: GET `/api/auth/google/login`, GET `/api/auth/google/callback`,
GET `/api/auth/me`, POST `/api/auth/logout`.

Isolated checks (no Google calls or production database writes):
`python -m pytest tests/test_auth_sessions.py -q`.

Manual smoke test: sign in, verify your name, reload to verify the session,
sign out, and reload again to verify guest mode. Cancelled or invalid OAuth
callbacks return to the frontend with a friendly error.

## Local SQLite launch (Windows)

From `backend/`, prepare a virtual environment with a standard Windows Python:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run `powershell -ExecutionPolicy Bypass -File .\run-local.ps1` from `backend/`.
This uses the existing SQLite database and overrides Oracle settings only for
the current process; `backend/.env` remains unchanged.

In a second terminal, from `frontend/`, run:

```powershell
npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://127.0.0.1:5173`. The API is at `http://127.0.0.1:8000`;
verify database connectivity at `http://127.0.0.1:8000/api/status`.

## Database modes

This runbook is the short operational guide for running the FuelFinder backend
locally with SQLite, local Oracle Docker, or Oracle Autonomous Database.

The backend uses one code path for both databases. The active database is chosen
through `DATABASE_URL` in `backend/.env` or `.env.compose`.

Do not commit `backend/.env`; it can contain real credentials.

For the full app container stack, use the root-level Docker Compose files:

```text
docker-compose.yml
.env.compose.example
.env.compose local only
```

## Environment Files

Use `backend/.env.example` as the template:

```powershell
Copy-Item .env.example .env
```

Then choose one database mode in `.env`.

### SQLite Mode

Use this for lightweight local/demo work:

```env
APP_NAME=FuelFinder API
APP_VERSION=1.0.0
ENVIRONMENT=local

DATABASE_URL=sqlite:///./data/fuelfinder.db

CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

SQLite stores data in:

```text
backend/data/fuelfinder.db
```

### Oracle Docker Mode

Use this for the verified Oracle local setup:

```env
APP_NAME=FuelFinder API
APP_VERSION=1.0.0
ENVIRONMENT=oracle-local

DATABASE_URL=oracle+oracledb://FUELFINDER:your_password@localhost:1521/?service_name=XEPDB1

CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Verified local Oracle image:

```text
gvenzl/oracle-xe:21-slim
```

Typical container ports:

```text
localhost:1521 -> Oracle listener
localhost:5500 -> Oracle Enterprise Manager
```

### Oracle Autonomous Database Wallet Mode

Use this for Oracle Cloud Autonomous Database through wallet/mTLS:

```env
APP_NAME=FuelFinder API
APP_VERSION=1.0.0
ENVIRONMENT=oracle-cloud-local-test

DATABASE_URL=oracle+oracledb://FUELFINDER:your_db_password@fuelfinder_low

ORACLE_WALLET_LOCATION=C:\Users\your_user\Downloads\Wallet_FUELFINDER
ORACLE_WALLET_PASSWORD=your_wallet_password

CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080,https://fuelfinder.duckdns.org
```

The wallet directory must contain:

```text
cwallet.sso
ewallet.p12
ewallet.pem
sqlnet.ora
tnsnames.ora
```

The deployed OCI VM mounts the wallet into the backend container at:

```text
/opt/oracle/wallet
```

## Install Dependencies

From `backend/`:

```powershell
python -m pip install -r requirements.txt
```

Oracle support requires:

```text
oracledb
```

## Verify Active Configuration

From `backend/`:

```powershell
python -c "from app.config import settings; print(settings.environment); print(settings.database_url)"
```

Expected SQLite example:

```text
local
sqlite:///./data/fuelfinder.db
```

Expected Oracle example:

```text
oracle-local
oracle+oracledb://...
```

## Seed Database

The seed job creates tables and inserts demo data into the currently configured
database.

From `backend/`:

```powershell
python -m app.jobs.seed_database
```

Expected output:

```text
Database seed started.
Fuel types seeded.
Stations seeded.
Station fuel types seeded.
Current price records seeded.
Historical price records seeded.
Database seed finished.
```

Current demo seed shape:

```text
25 stations
32208 historical demo records
0 electric price records
```

## Run Backend

From `backend/`:

```powershell
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Health check:

```text
http://127.0.0.1:8000/health
```

API docs:

```text
http://127.0.0.1:8000/docs
```

Status check:

```text
http://127.0.0.1:8000/api/status
```

For Oracle mode, the status response should include:

```json
{
  "databaseStatus": "connected",
  "environment": "oracle-local"
}
```

## Run Tests

Tests use whichever database is active in `backend/.env`.

From `backend/`:

```powershell
python -m pytest
```

Latest verified result:

```text
26 passed
```

Both SQLite mode and Oracle Docker mode have been verified with the same test
suite. Oracle Autonomous Database has also been verified with the same suite;
the cloud run is slower because it uses a remote database and mTLS.

## Useful Smoke Checks

From `backend/`:

```powershell
python -c "from fastapi.testclient import TestClient; from app.main import app; client = TestClient(app); print(client.get('/api/status').json())"
```

```powershell
python -c "from fastapi.testclient import TestClient; from app.main import app; client = TestClient(app); r = client.get('/api/search', params={'latitude': 56.9496, 'longitude': 24.1052, 'radius_km': 10, 'fuel_type': 'diesel'}); print(r.status_code); print(len(r.json()['stations']))"
```

Expected search smoke result:

```text
200
```

The station count depends on radius, active database seed state, and selected
fuel type.

## Frontend Pairing

The frontend does not care whether the backend uses SQLite or Oracle. It only
needs an API path.

Default backend URL used by the frontend:

```text
http://127.0.0.1:8000
```

Production container mode uses relative `/api` requests and lets Nginx proxy
them to the backend.

Frontend commands from `frontend/`:

```powershell
npm run build
npm run dev
```

If PowerShell blocks `npm.ps1`, use:

```powershell
npm.cmd run build
npm.cmd run dev
```

## Backend Docker

Build backend image from the project root:

```powershell
docker build -t fuelfinder-backend ./backend
```

Run backend container against local Oracle Docker:

```powershell
docker run --rm --name fuelfinder-backend-local -p 8000:8000 `
  -e APP_NAME="FuelFinder API" `
  -e APP_VERSION="1.0.0" `
  -e ENVIRONMENT="oracle-local-docker-backend" `
  -e DATABASE_URL="oracle+oracledb://FUELFINDER:your_password@host.docker.internal:1521/?service_name=XEPDB1" `
  -e CORS_ORIGINS="http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080" `
  fuelfinder-backend
```

Check:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/status
```

## Frontend Docker

Build frontend image from the project root:

```powershell
docker build -t fuelfinder-frontend ./frontend
```

Run frontend container manually with Nginx `/api` proxy:

```powershell
docker run --rm --name fuelfinder-frontend-local -p 8080:80 `
  -e BACKEND_UPSTREAM="host.docker.internal:8000" `
  fuelfinder-frontend
```

Open:

```text
http://127.0.0.1:8080
```

Check proxy:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/api/status
```

## Docker Compose App Stack

The root-level Compose stack runs:

```text
frontend container
backend container
Oracle Docker or Oracle Autonomous Database
```

Create local `.env.compose` from `.env.compose.example` and fill the real
Oracle password. Do not commit `.env.compose`.

Run:

```powershell
docker compose --env-file .env.compose up --build
```

Run in background:

```powershell
docker compose --env-file .env.compose up --build -d
```

Stop:

```powershell
docker compose down
```

Smoke check through frontend Nginx:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/api/status
```

Open:

```text
http://127.0.0.1:8080
```

For local production-style HTTPS on the OCI VM, Caddy listens on host ports
`80` and `443`, while the frontend container stays on host port `8080`.

Current public demo:

```text
https://fuelfinder.duckdns.org
```

The Caddy config is tracked at:

```text
deploy/Caddyfile
```

The backend port is bound to localhost only:

```text
127.0.0.1:8000->8000
```

This keeps the backend out of direct public internet exposure while still
allowing Nginx/Caddy proxy traffic.

## OCI VM Deployment Notes

Verified OCI deployment shape:

```text
OCI VM Oracle Linux 9
Docker + Docker Compose
Caddy HTTPS reverse proxy
DuckDNS domain
Oracle Autonomous Database wallet/mTLS
```

Small Always Free VM memory note:
- `VM.Standard.E2.1.Micro` has 1 GB RAM;
- Docker install/build may need additional swap;
- verified swap file size: 4 GB.

Minimal VM setup commands used:

```bash
sudo dd if=/dev/zero of=/swapfile bs=1M count=4096 status=progress
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Docker was installed through the Docker CE repository on Oracle Linux 9.

Required public ingress rules:

```text
TCP 22  SSH
TCP 80  HTTP / Let's Encrypt redirect
TCP 443 HTTPS
```

The VM firewall must also allow HTTP and HTTPS:

```bash
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --reload
```

## Oracle Compatibility Notes

The codebase includes small compatibility choices so the same backend works with
SQLite and Oracle:

- primary keys use SQLAlchemy `Identity()`;
- primary key columns do not add redundant `index=True`;
- boolean query filters use SQLAlchemy equality expressions;
- database health checks use `SELECT 1 FROM DUAL` for Oracle;
- analytics date grouping is handled in Python instead of database-specific
  date SQL.

## Final Deployment Hygiene

Before final presentation:

1. Rotate any exposed demo credentials and DuckDNS tokens.
2. Keep `.env`, `.env.compose`, wallet files, and SSH keys out of git.
3. Verify `https://fuelfinder.duckdns.org/api/status`.
4. Verify browser geolocation over HTTPS.
5. Run a UI smoke test across Search, Results, Map, Analytics, and All Stations.
