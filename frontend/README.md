# FuelFinder Frontend

FuelFinder frontend is a React + TypeScript + Vite application.

It provides the user interface for:
- nearby fuel station search;
- ranked search results;
- interactive map view;
- fuel price history and forecast analytics;
- all stations list with filters.

## Address search

Set `GEOAPIFY_API_KEY` in `backend/.env` (or `.env.compose` for Docker)
and restart the backend. The key stays on the server.
Enter an address in Latvia, click **Find address**, select a match, then
click **Find stations**. Editing the address clears its previous coordinates.
Enter searches addresses until a location is selected, then searches stations.
The interface includes Geoapify and OpenStreetMap attribution and handles empty
results, provider errors, and location timeouts. Requests are sent only after
an explicit action, not on each keystroke.

## URL navigation

Sections use `/search`, `/results`, `/map`, `/analytics` and `/stations`.
The root `/` also opens Search. Navigation uses real links plus the browser
History API; Back/Forward, direct links and opening a section in a new tab work.
Each section updates the document title.

A submitted search is encoded as `lat`, `lon`, `radius`, `fuel`, `location` query
parameters. Map selection also uses `station`. Reloading results/map repeats
the corresponding API query. Back from Results restores the submitted Search
form. Explicit URL choices take precedence over account defaults; loading a
link does not overwrite saved preferences. Changing a choice still autosaves
for signed-in users.

Coordinates and the address label are visible in search links; copy/share them
only when intended. They are not stored in localStorage. Invalid search values
show an error; unknown paths show a client-side not-found screen. This SPA
fallback in Vite development does not return an HTTP 404. Production generates
HTML for all five sections, and Nginx serves those files, returning a real HTTP
404 with `404.html` for unknown paths.

Run URL validation tests with `npm.cmd test` (Node 24, no extra test packages).

## SEO build

`npm.cmd run build` generates each route's static public overview and metadata,
plus `robots.txt`, `sitemap.xml` and `404.html`. React replaces the overview with
the interactive app when JavaScript loads; this is static HTML plus CSR, not
full server-side rendering of station data. See [SEO.md](../SEO.md).

Set public `VITE_SITE_URL` in the build environment or `frontend/.env.local`
when changing the deployment domain. The default matches `deploy/Caddyfile`.
Docker also accepts a `VITE_SITE_URL` build argument. Rebuild after changing it.
Run `npm.cmd run test:seo` after building to inspect generated HTML artifacts.

## Responsive layout — first redesign

At widths up to 1100 px the app keeps a viewport-height shell. Database and
account panels sit side by side under the header and collapse independently.
The header and active section banner have no expand/collapse actions. The other
sections always use a compact segmented bar on small screens. Short screens
start with the account/status panels collapsed; switching to a short screen
collapses those two panels automatically.

Only the work panel scrolls. Mobile Search has an action toolbar, radius/fuel
selectors and a collapsible address panel. Account choices still autosave.
Phone station tables use labelled cards; tablet results use two columns.
On small screens Analytics has sticky History / Forecast buttons and shows
only the selected panel, preserving history filters when switching. Desktop
still shows both panels side by side. Opening Find address clears the input,
old matches and coordinates, focuses the field and shows `Enter street`.
Landscape phones use side-by-side selectors.
Use current location closes the address panel immediately. Mobile analytics
uses smaller controls, a compact chart/legend and a denser history card. The
phone station directory is a continuous list with name/price, address/Map and
update date instead of repeated field labels in tall cards.
This is the first design iteration based on the owner's mockups; further visual
refinements are pending.

## Local Development

Signed-in users' fuel type and radius load from the backend when Search opens
and save automatically on change. Controls briefly disable while saving to
avoid overlapping writes. Failed saves show a retry action; guest search still
works without storing account preferences. Logout clears account UI state;
preferences in the DB are restored on the next login.

Install dependencies:

```powershell
npm install
```

Run Vite dev server:

```powershell
npm run dev
```

Default local URL:

```text
http://localhost:5173
```

In dev mode the frontend uses Vite and reads API configuration from frontend
environment variables when needed.

## Production Build

Build static frontend files:

```powershell
npm run build
```

Build output:

```text
frontend/dist/
```

## Docker Image

The frontend Docker image builds the Vite app and serves `dist/` with Nginx.

Build image:

```powershell
docker build -t fuelfinder-frontend ./frontend
```

Run image manually against a backend running on the host machine:

```powershell
docker run --rm --name fuelfinder-frontend-local -p 8080:80 `
  -e BACKEND_UPSTREAM="host.docker.internal:8000" `
  fuelfinder-frontend
```

Open:

```text
http://127.0.0.1:8080
```

## API Proxy

Production frontend uses relative API calls:

```text
/api/...
```

Nginx proxies these requests to the backend through:

```text
BACKEND_UPSTREAM
```

This keeps the browser on one origin and avoids hardcoding backend URLs into the
compiled frontend bundle.

## Docker Compose

From the project root, Docker Compose starts:
- frontend container;
- backend container;
- Oracle Docker or Oracle Autonomous Database through backend configuration.

Run:

```powershell
docker compose --env-file .env.compose up --build
```

Open:

```text
http://127.0.0.1:8080
```

Quick API smoke check through Nginx:

```powershell
Invoke-RestMethod http://127.0.0.1:8080/api/status
```

## HTTPS Deployment

The verified public deployment uses:

```text
https://fuelfinder.duckdns.org
```

Deployment flow:

```text
Browser
  -> Caddy HTTPS proxy on OCI VM
  -> frontend Nginx container on host port 8080
  -> /api proxy to backend container
  -> Oracle Autonomous Database
```

The Caddy config is stored in:

```text
deploy/Caddyfile
```

Browser geolocation requires HTTPS on public deployments. The HTTPS deployment
therefore supports `Use current location`, while plain `http://<public-ip>` does
not.

## Current UI Notes

- Search starts from the locked default center `Riga, Latvia`.
- `Use current location` can replace the default coordinates when browser
  geolocation is allowed over HTTPS.
- Results and station lists display backend `recorded_at` price timestamps.
- Analytics history filtering is handled on the frontend.
- Forecast data is marked as demo algorithm output, not a real market promise.
