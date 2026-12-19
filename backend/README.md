# FuelFinder Backend and Deployment

FastAPI, SQLAlchemy, Pydantic, HTTPX and Authlib. See [Frontend](../frontend/README.md)
for UI/SEO and [Database](../DATABASE.md) for all seven tables and database modes.

## Local Python setup

Python 3.11 is used in Docker. From `backend/`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Copy the example only when creating a profile; preserve existing configured
files. Fill local `.env` privately. Scripts use process overrides rather than
switching the normal profile permanently:

```powershell
.\run-local.ps1
.\run-oracle-local.ps1
```

Choose one backend on port 8000. Oracle requires `.env.oracle.local`; SQLite
requires the existing populated `data/fuelfinder.db`. Do not seed an existing DB.

## Local Docker (commands from repository root)

Docker Desktop, an existing populated `oraxe` / `oradata`, and local profiles
are required. `tools/prepare_docker_local.py` creates the ignored Docker profile
from backend settings and refuses to overwrite an existing profile:

```powershell
.\backend\.venv\Scripts\python.exe tools\prepare_docker_local.py
.\run-docker-local.ps1 -Database oracle -Build
```

Stop a host backend owning port 8000 first. Open `http://127.0.0.1:8080/search`;
backend is `http://127.0.0.1:8000`. Local Google callback:
`http://127.0.0.1:8000/api/auth/google/callback`. Use 127.0.0.1, not a mixture
of localhost and 127.0.0.1, so cookies follow the callback.

```powershell
.\run-docker-local.ps1 -Database sqlite
.\run-docker-local.ps1 -Database oracle
.\run-docker-local.ps1 -Database oracle -Stop
```

Use the active mode for Stop. Switching does not migrate accounts/preferences.
The script waits for Oracle and app readiness, refreshes the Nginx upstream
by recreating both app containers, and preserves external Oracle/SQLite data.
Use `-Build` after source changes. The common local file plus a mode override
is separate from cloud `docker-compose.yml`. Internet is still needed for
Google, Geoapify and map tiles; initial builds download dependencies/images.

## Configuration and API

For isolated local-Docker/Autonomous Database 19c preparation, place the new
Wallet outside the repository at `~/.fuelfinder/wallets/FUELFINDER-19c`, then
run from the repository root in an interactive PowerShell:

```powershell
.\backend\.venv\Scripts\python.exe tools\prepare_adb_local.py
```

It asks privately for the FUELFINDER_APP and Wallet passwords, selects the LOW
service without displaying Wallet contents, and creates Git-ignored
`.env.adb.local`. It never overwrites an existing profile or connects/seeds a
database. The file uses Docker Compose quoting/interpolation rules; consume
its secrets through Compose rather than loading it with Python dotenv.
Existing local profiles stay unchanged. `compose.adb.yml` defines a separate
stack on localhost ports 18000/18080 in local-adb-test mode. Its backend image
passed API tests against ADB after the demo transfer; the permanent application
stack and public deployment remain pending. Register its new callback before
OAuth tests. See `../DATABASE.md` for migration results and `../tools/verify_adb.sql`
for SELECT-only database checks.

After changing the FUELFINDER_APP password in Oracle, update only its local
profile password without re-entering the Wallet password:

```powershell
.\backend\.venv\Scripts\python.exe tools\prepare_adb_local.py --update-db-password
```

The hidden prompts require matching entries, with no surrounding SQL quotes.
The update is atomic, preserves all other settings, and does not connect to a DB.

| Settings | Purpose |
| --- | --- |
| DATABASE_URL, ENVIRONMENT | Selected database/mode |
| FRONTEND_URL, CORS_ORIGINS | Frontend origin and browser CORS allowlist |
| GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REDIRECT_URI | Google OIDC |
| SESSION_SECRET | Signed temporary OAuth cookie; use a random long secret |
| GEOAPIFY_API_KEY | Server-side address lookup |
| ORACLE_WALLET_LOCATION / ORACLE_WALLET_PASSWORD | Cloud driver configuration |
| ORACLE_WALLET_HOST_PATH | Compose host mount path, not an app setting |

Public read API: `/health`, `/api/status`, `/api/fuel-types`, `/api/stations`,
`/api/stations/filters`, `/api/stations/{id}`, `/api/search`,
`/api/analytics/fuel-trends`, `/api/analytics/forecast`,
`/api/geocoding/search`. FastAPI provides backend `/docs` and `/openapi.json`;
Nginx proxies `/api/`, not the backend documentation paths.

Authentication: GET `/api/auth/google/login`, GET `/api/auth/google/callback`,
GET `/api/auth/me`, POST `/api/auth/logout`. Preferences: GET/PUT
`/api/account/preferences`. Mutating account requests require a trusted Origin.
Geoapify text length is 3-200; coordinates/radius, sorting and saved preferences
are validated server-side. Provider failures produce controlled 502/503/504;
Geoapify has a ten-second timeout, OAuth 15 seconds. Status reports DB loss and
pooled connections are checked before reuse; Oracle setup timeout is five seconds.

## Authentication, sessions and access control

Google uses Authorization Code + OpenID Connect through Authlib, with state,
nonce and PKCE S256. ID Token verification follows Authlib's active OIDC path;
FuelFinder additionally requires sub, email and email_verified=True. Accounts
are identified by Google sub. Google passwords/tokens are not persisted.

A random 32-byte session token goes into an HttpOnly, SameSite=Lax cookie
(Path=/api); only its SHA-256 hash is stored in the DB. Lifetime is seven days,
checked per request. Login replaces the current session; logout deletes it
and its cookie. Expired rows are cleaned during new login, not by a scheduler.
Temporary signed OAuth state cookie lasts 600 seconds and is not encrypted.
Secure cookies depend on the configured HTTPS frontend origin. There is no
idle timeout/global logout; FuelFinder logout does not end Google SSO.

Guests may search/view public data. Preferences require a session; user_id is
resolved server-side and cannot be supplied in the body. Responses use no-store.
Exact Origin validation protects PUT preferences and POST logout; there is no
separate CSRF token. CORS is not authentication. No RBAC/admin UI is implemented.

## Rate limits, logs and container security

| Variable | Sliding 60-second default |
| --- | --- |
| API_RATE_LIMIT_PER_MINUTE | 180 per peer |
| GEOCODING_RATE_LIMIT_PER_MINUTE | 10 per peer |
| GEOCODING_GLOBAL_RATE_LIMIT_PER_MINUTE | 30 per process |
| AUTH_RATE_LIMIT_PER_MINUTE | 10 login starts per peer |

Limits return HTTP 429 + Retry-After. Health/status and CORS preflights are
exempt. Memory is bounded; a proxy may group users under one peer. Docker/local
launchers disable proxy-header parsing, so arbitrary forwarded IPs cannot select
limiter identity. Multi-worker/replica deployment needs a shared quota store and
explicit trusted-proxy design. The limiter does not guarantee a daily provider quota.

Docker backend runs as UID/GID 10001, with capabilities dropped and
no-new-privileges. Linux SQLite bind mounts need write/traverse access for that
UID; Wallet mounts need read/traverse access. Use narrow ACL/group permissions,
not world-readable Wallet files. Windows SQLite writes were verified.

Docker Uvicorn access logs are disabled; other launches strip entire queries.
Nginx logs omit query strings/Referer/cookies and suppress per-request error
URI details; HTTPX/httpcore verbose logs are disabled. Historical logs were not
purged. Browser CSP/headers are documented in the frontend README.

## Secrets and secret scanning

Keep working profiles, keys and Wallet outside Git. `.gitignore` and build
ignores cover environment files/Wallet material. Values in `.env` and Docker
environment are not encrypted; OS/Docker administrator access remains sensitive.

From root, Windows:

```powershell
.\backend\.venv\Scripts\python.exe tools\scan_secrets.py
.\backend\.venv\Scripts\python.exe tools\scan_secrets.py --staged
.\backend\.venv\Scripts\python.exe -m unittest discover -s tools -p test_secret_scanner.py
git config --local core.hooksPath .githooks
```

The local pre-commit scans index contents. GitHub Actions Secret guard scans
the checked-out tracked tree on push/PR using read-only permissions and pinned
checkout. It reports paths/lines/rules, never matched values. It is heuristic,
not a complete entropy/history audit. See the database README for the rotated
local Oracle password; old history remains unchanged and that password must
never be reused. No force push was performed.

## Tests and latest verification

From root:

```powershell
.\backend\run-oracle-tests.ps1
.\backend\.venv\Scripts\python.exe tools\check_local_persistence.py --database oracle --restart-backend
```

The Oracle suite uses only a local profile. Persistence checks can also use
`--database sqlite` with the corresponding stack running. They create one
synthetic account, exercise preferences/session/logout across restart, remove
only that account and check fuel-table counts. They do not log in to Google.

From root with SQLite Docker mode running:

```powershell
docker compose --env-file .env.docker.local -p fuelfinder-local -f compose.local.yml -f compose.sqlite.yml run --rm --no-deps -v "${PWD}/backend/tests:/app/tests:ro" backend python -m pytest -q -p no:cacheprovider tests
```

Latest security version: Oracle 46 passed; SQLite container 43 passed and three
Oracle-only skipped. Categories: API/filter/search/analytics, distance/forecast,
sessions, Origin checks, account isolation, input validation, status recovery,
limits, query-free logs and production settings. Google responses are mocked
in most account tests; there are no separate negative signature/nonce/PKCE tests.
Two secret-guard regression tests and the GitHub Actions run passed.

Manual/HTTP verification covered headers on success/error/API, actual 429,
query probe absence from new logs, UID 10001, old-password rejection and
loopback ports. Actual Oracle stop/start recovered without backend restart;
sessions/preferences survived backend restart in both modes. Existing browser
account/preferences and map were checked; see frontend README for UI results.

No full pentest, load test, Docker-image vulnerability scan or Python SCA audit
was completed. npm audit last reported zero findings; this is not a full security audit.

## Cloud deployment preparation

Target public origin is `https://fuelfinder.arthemisto.win`, matching
`deploy/Caddyfile`. Intended chain: browser HTTPS -> Caddy -> local frontend
Nginx -> backend -> Oracle Autonomous Database. No Cloudflare Tunnel/WAF/Bot
Protection configuration was verified. The current hardened version has not
been deployed to the live cloud server.

Prepare from `.env.compose.example`, retaining existing server credentials.
Fill Google/Geoapify, random session secret (at least 32 characters), Oracle DSN
and Wallet settings. Register the exact HTTPS Google callback. For
production*/oracle-cloud* modes, startup rejects HTTP frontend/callbacks,
missing Google credentials, short session secrets and insecure CORS settings.
The backend UID 10001 must be able to read/traverse the read-only Wallet mount.

Before replacing live containers: back up configured files/current image tags,
verify server identity through OCI Console, inspect existing deployment and
prepare rollback. Do not copy private notes or local DB credentials into Git.
Use the configured cloud Compose file only after these checks; verify Caddy's
certificate/HSTS, public headers/routes, DB connectivity, real Google sign-in,
saved preferences and logout after deployment. Cloud mTLS and file permissions
require actual server verification. Never disable SSH host-key checking to
work around a mismatch; the latest connection attempt was blocked by a changed
host key and no server changes were made.
