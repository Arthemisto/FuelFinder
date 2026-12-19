# FuelFinder Database

SQLAlchemy ORM supports SQLite, local Oracle XE and Oracle Autonomous Database.
API/deployment/security: [Backend](backend/README.md). UI: [Frontend](frontend/README.md).
Prices are demo data, not live fuel offers.

## Modes and credentials

| Mode | Configuration | Storage/connection |
| --- | --- | --- |
| SQLite | backend/.env or process override | backend/data/fuelfinder.db |
| Local Oracle | backend/.env.oracle.local | existing oraxe, XEPDB1, oradata volume |
| Local Docker | .env.docker.local + compose.local.yml + mode override | backend uses oraxe DNS or SQLite bind mount |
| Autonomous Database | private .env.compose, based on its example | configured DSN plus read-only Oracle Wallet |

All real profiles are ignored; examples contain placeholders only. Local Python
Oracle uses localhost/127.0.0.1; Docker uses oraxe:1521. Oracle 1521 and 5500 are
published only on 127.0.0.1. Frontend never receives DB credentials or Wallet.
Switching modes does not migrate users, sessions or preferences between databases.

## Tables

| Table | Main columns and constraints |
| --- | --- |
| stations | id PK/Identity; name, brand, address, city, latitude, longitude, is_active, created_at, updated_at |
| fuel_types | id PK/Identity; unique code, label, is_active |
| station_fuel_types | id PK/Identity; station_id FK, fuel_type_id FK, is_available; unique station/fuel pair |
| price_records | id PK/Identity; station_id FK, fuel_type_id FK, price, currency, source, recorded_at, is_current; lookup/time indexes |
| app_users | id PK/Identity; unique google_sub; required name and email |
| user_sessions | token_hash PK, user_id FK, expires_at indexed |
| user_preferences | user_id PK/FK; fuel_type, radius_km |

Relations: stations/fuel_types have many price records and station/fuel links;
users have sessions and one preference row. Numeric IDs use SQLAlchemy Identity
for Oracle compatibility. Account/session dates use consistently stored UTC
without tzinfo. Price values currently use Float, not a fixed-decimal money type.
Models are in `backend/app/models/`; they are the authoritative column definitions.

The verified core dataset has 25 stations, six fuel types, 88 station/fuel links
and 32,319 price records. Account counts change with normal use; test accounts
are cleaned after verification. Backend startup creates only missing account,
session and preference tables, in FK order. It does not seed core data or drop
existing tables. This is not a versioned Alembic migration system.

## Initialization and existing data

Normal development uses the populated local SQLite file or existing Oracle
volume. Do not regenerate them to fix a connection error. The seed job under
`backend/app/jobs/seed_database.py` is for deliberate disposable-demo setup;
inspect it and choose a new target before use. Back up existing data first.
Never run it automatically during deployment or tests against an existing DB.

Oracle treats empty strings as NULL. The user creation service populates
required email/name before its first INSERT and falls back to email when name
is absent. Regression tests reproduce this difference, and real local Oracle
account tests exercise it. Concurrent creation uses uniqueness constraints,
rollback and lookup of the existing record.

## Local security and maintenance

The disclosed local application password was rotated; authentication using the
historical password was rejected. Only ignored local profiles were updated;
cloud credentials and Git history were not changed. The historical value must
never be reused. `tools/harden_local_oracle.py` performs another explicit local
rotation and, if needed, a loopback port migration while preserving oradata.
It is not a normal startup command: each execution rotates the local password.

Local application privileges observed: CREATE SESSION/TABLE/SEQUENCE/VIEW/
PROCEDURE; no roles were granted. This is broader than minimum runtime-only
access. Application queries use parameterized ORM filters and predefined sort
choices; fixed health SQL is not built from user input. Public APIs expose no
arbitrary SQL/DDL endpoint. The app and frontend containers share a Docker
network; there is no separate backend-only DB network segment.

SQLAlchemy pool_pre_ping checks reused connections; Oracle connection setup
has a five-second timeout. Database status handles unavailable connections and
rolls back a failed price query. SQLite is an ordinary unencrypted file.
Application-level encryption at rest is not configured.

## Cloud Wallet and TLS

When configured, the backend passes config_dir/wallet_location and optional
wallet_password to python-oracledb. Compose mounts the external Wallet read-only
at /opt/oracle/wallet; local mode clears wallet settings. Wallet files and
credentials must stay outside Git and frontend assets. Grant UID 10001 narrow
read/traverse permissions for the cloud mount; SQLite Linux bind mounts need
write/traverse permission for the data directory and journals.

These parameters support the cloud Wallet path; they do not prove an active
mTLS handshake. Live cloud TLS/mTLS, certificate validity, database grants and
network access rules are pending server verification. Local TCPS/mTLS was not
configured by the application; actual Oracle channel encryption was not audited.

## Autonomous Database 19c transfer

The new ADB connection was verified as FUELFINDER_APP on Oracle 19.33 using the
new Wallet and the private `.env.adb.local` Compose profile. This is separate
from local Oracle/SQLite profiles. Bootstrap requires CREATE SESSION, CREATE
TABLE and CREATE SEQUENCE: Identity columns create an implicit sequence. The
initial CREATE TABLE attempt without CREATE SEQUENCE was rejected. After that
privilege was granted, all seven tables were created and verified. Do not grant
DBA, ANY privileges or broad roles.

`compose.adb.yml` is a separate application stack on localhost ports 18000 and
18080. Commands use `--env-file .env.adb.local -p fuelfinder-adb -f compose.adb.yml`.
Register the localhost:18000 callback in Google before testing a new login.

`tools/adb_data.py export-local` reads the local Oracle source in a read-only
transaction and writes ignored `.local-data/adb-demo.json`. It exports only
fuel_types, stations, station_fuel_types and price_records. Accounts, sessions,
preferences and credentials are excluded. The source snapshot has 6 fuel types,
25 stations, 88 links and 32,319 price rows. A fresh seed would produce 32,296
price rows, so reseeding is not an exact migration of the existing dataset.

Run the transfer tool explicitly in a one-off backend container, mounting the
tool and snapshot read-only. Its commands are init-schema, import-demo and
verify-demo. The cloud guard requires the explicit ADB test profile, username
FUELFINDER_APP and Oracle 19. Schema creation uses checkfirst without drops.
Import accepts an empty target or a fully matching prior transfer only; other
existing data stop the operation. Inserts preserve IDs/FKs in one transaction.
After committing, separate Oracle DDL advances Identity generators. That DDL
commits implicitly; a matching import can be rerun to repair generators.

Verification compares sorted rows using a canonical digest; floating-point
values are normalized to 12 significant digits to tolerate representation
differences. Primary/foreign/unique constraints, explicit indexes and Identity
columns are checked separately. Do not run seed as part of this transfer.

The completed transfer contains 25 stations, 6 fuel types, 88 station/fuel links
and 32,319 price records. The three account/session/preference tables are empty;
personal records were not transferred. All 52 constraints are enabled and
validated, all 14 indexes are valid, five Identity columns exist, and the four
core relationship checks found zero orphan rows. Identity generators for the
four imported tables were advanced after import. The target canonical digest
matched the local snapshot.

Run the SELECT-only checks in `tools/verify_adb.sql` in Database Actions as
ADMIN or FUELFINDER_APP. The script checks counts, constraints, indexes, Identity
columns, core relationships and a public station sample without reading tokens.

Validation against the ADB Docker backend image: 43 backend tests passed and
three guarded local-Oracle integration tests were skipped. Core API/search/
analytics checks used ADB; account tests use isolated SQLite and mocked Google,
so this does not verify a real Google login against ADB. Three transfer helper
tests passed, covering exact/resumable import, refusal to overwrite conflicting
data and rejection of a modified snapshot. The permanent ADB application stack,
public Tunnel and its new Google callback have not yet been validated.

## Verification

From repository root, Docker Desktop and the selected local DB must be running:

```powershell
.\backend\run-oracle-tests.ps1
.\backend\.venv\Scripts\python.exe tools\check_local_persistence.py --database oracle --restart-backend
```

For the SQLite persistence check, start SQLite Docker mode and use
`--database sqlite`. See backend README for switching and the full container
test command. Oracle tests are restricted to local profiles; most Google
identities are mocked, while SQL/transactions use actual local Oracle.

Latest security results: 46 tests passed against Oracle; SQLite container had
43 passed and three Oracle-only skipped. Synthetic account checks verified
preference/session persistence, expiration, logout/replay denial and isolation.
Fuel counts stayed unchanged. Password rotation and Oracle container migration
preserved all seven table counts. Local Oracle stop/start recovered the API
without restarting backend. ADB schema, demo transfer and backend API tests were
verified as described above; public deployment remains pending.
