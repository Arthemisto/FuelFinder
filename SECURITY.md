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
  trusted. Global geocoding quota protects provider usage in the single-worker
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
