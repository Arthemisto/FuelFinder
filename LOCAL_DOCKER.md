# Local Docker

Run commands from the repository root with Docker Desktop running. These files
are separate from the existing cloud-oriented `docker-compose.yml`.

## Prepare once

Keep the populated `oraxe` container and its `oradata` volume. Configure
`backend/.env.oracle.local` using its example, and the Google/Geoapify settings
in `backend/.env`. Generate the ignored Docker profile:

```powershell
.\backend\.venv\Scripts\python.exe tools\prepare_docker_local.py
```

The helper copies credentials locally without displaying them and refuses to
overwrite an existing profile. Alternatively fill `.env.docker.local` from
`.env.docker.local.example`. Never commit this file.

## Start Oracle mode

Stop a host Python backend using port 8000, then:

```powershell
.\run-docker-local.ps1 -Database oracle -Build
```

The script starts the existing Oracle container if necessary, connects it to
the app network, waits for the database, and starts backend and frontend.
It does not seed or replace the database. Oracle is external to this Compose
project; its existing volume and port settings are preserved.

Open http://127.0.0.1:8080/search. Backend is at http://127.0.0.1:8000.
Use the same `127.0.0.1` hostname throughout Google sign-in. The registered
callback remains `http://127.0.0.1:8000/api/auth/google/callback`.

## Switch to SQLite

```powershell
.\run-docker-local.ps1 -Database sqlite
```

This mounts the existing `backend/data` directory; the populated
`fuelfinder.db` file must exist. Oracle and SQLite store their accounts,
sessions and preferences separately. Switching does not migrate data.
Switch back with `-Database oracle`. Use `-Build` after source changes.

## Stop

```powershell
.\run-docker-local.ps1 -Database oracle -Stop
```

Use the active mode for `-Database`. This stops/removes the app containers,
leaving the external Oracle container, volume and SQLite file intact.

## Verify persistence

With the selected Docker mode running:

```powershell
.\backend\.venv\Scripts\python.exe tools\check_local_persistence.py --database oracle --restart-backend
```

Use `--database sqlite` for SQLite. The optional restart flag briefly restarts
the backend. The check creates a synthetic account, saves preferences through
the API, verifies session/preferences persistence and logout, then removes only
that account. It checks existing fuel-table row counts without reseeding data.
It does not test the actual Google authorization screens.

For the final manual check, sign out and back in through Google, confirm the
browser returns directly to `/search`, change fuel/radius, reload, and confirm
the choices are restored. If a network request stalls for 15 seconds, the app
now shows an error instead of waiting indefinitely; the profile has a retry.

Local hosting is independent of the cloud server. Google sign-in, address
lookup and map tiles still require an internet connection. First builds also
download Docker images and dependencies. Both app ports bind to localhost.
