# FuelFinder security notes

## Local Oracle

The disclosed application-user password was rotated; only ignored local
profiles were updated. The old password remains in Git history and must never
be reused. No history rewrite or cloud credential change was performed.

The existing `oraxe` container now publishes 1521 and 5500 only on 127.0.0.1.
Its existing `oradata` volume and all seven table row counts were preserved.
`tools/harden_local_oracle.py` performs an explicit local-only rotation and
port migration. Run it only when another rotation is intended. It never prints
credentials and refuses cloud URLs or an unexpected data volume.

## Runtime protections

- Backend runs as UID/GID 10001, with dropped Linux capabilities and
  no-new-privileges in Compose. On Linux, grant this UID write access to the
  SQLite data directory and read/traverse access to a cloud Wallet before use;
  do not make a Wallet world-readable. Windows Docker bind mounts were tested.
- Sliding 60-second budgets: 180 API requests per peer, 10 geocoding requests
  per peer, 30 geocoding requests globally, and 10 login starts per peer.
  Responses include HTTP 429 and Retry-After. Health/status and CORS preflights
  are exempt. Limits are configurable through the corresponding *_PER_MINUTE
  settings in backend/app/config.py.
- Limits use bounded in-memory state per process, not Redis. A proxy can group
  multiple users under one peer address; arbitrary X-Forwarded-For is not
  trusted. Docker/local launchers disable Uvicorn proxy-header parsing;
  OAuth callback and Secure cookies use explicit URL settings instead.
  Global geocoding quota protects provider usage in the single-worker
  deployment. Multiple workers/replicas need a shared quota store and explicit
  trusted-proxy configuration before scaling.
- Docker Uvicorn access logging is disabled. Other Uvicorn launches strip the
  entire query via a logging filter. Nginx access records omit query strings,
  Referer and cookies; its per-request error logging is suppressed to avoid
  URI leakage. HTTPX/httpcore verbose logging is disabled. Historical logs are
  not rewritten or deleted.
- Nginx sets CSP, nosniff, DENY framing, Referrer-Policy and Permissions-Policy
  on successful and error responses. CSP allows same-origin scripts/API and
  OSM tile images; inline styles remain allowed for Leaflet and charts.
  OAuth uses normal top-level navigation, not a Google iframe or browser SDK.
  HSTS remains at the HTTPS Caddy edge; local HTTP is intentionally unchanged.

## Secret guard

Run `backend/.venv/Scripts/python.exe tools/scan_secrets.py` on Windows, or
`python3 tools/scan_secrets.py` on Linux. `--staged` reads index blobs, so an
unstaged replacement cannot hide a staged secret. Reports contain only paths,
line numbers and rule names. Enable the local hook with:

```
git config --local core.hooksPath .githooks
```

The Secret guard GitHub Actions workflow scans the checked-out tracked tree
on push/PR using read-only permissions and a pinned checkout action. The guard
blocks secret/Wallet filenames, provider-shaped tokens, private keys, literal
secret assignments and URL passwords; examples use explicit placeholders.
It is a heuristic guard, not a complete entropy scanner or full history audit.
Old history is intentionally retained; rotation invalidates the disclosed
local password. No force push is required. Existing CI permissions/settings
can prevent workflow execution; inspect the run after pushing.

## Cloud preparation (no server changes performed)

Use `.env.compose.example` as a template, never overwrite a configured server
profile blindly. Fill Google credentials, Geoapify key, a randomly generated
SESSION_SECRET (at least 32 characters), Oracle DSN and Wallet credentials.
The sample uses HTTPS frontend/callback/CORS URLs for the project domain.
Register the exact callback with Google and verify Caddy's certificate/HSTS.

For `production*` / `oracle-cloud*` environments the backend rejects HTTP
origins/callbacks, missing OAuth credentials, short session secrets and insecure
CORS settings. Local SQLite/Oracle HTTP configurations remain supported.

The backend UID 10001 must be able to read/traverse the Wallet's read-only
mount. Use a narrowly scoped ACL/group on the server, not world-readable files;
this deployment permission cannot be inferred or changed from the repository.
For Linux SQLite bind mounts grant UID 10001 write/traverse access to the data
directory (including journals), retaining host-user access. Windows bind-mount
writes and session persistence were verified under UID 10001.

Cloud runtime, Wallet handshake, Cloudflare settings and trusted client-IP
forwarding still require deployment verification. No live cloud environment,
wallet contents, cloud passwords or historical Git objects were modified.
