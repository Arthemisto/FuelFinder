# FuelFinder Frontend

React 19, TypeScript, Vite, Leaflet/react-leaflet and Lucide. Prices and forecasts
are demo data. For server/Docker setup see [Backend](../backend/README.md);
for storage see [Database](../DATABASE.md).

## Development

Node 24 is used by the Docker builder. From `frontend/`:

```powershell
npm ci
npm run dev -- --host 127.0.0.1
```

Open `http://127.0.0.1:5173/search`. By default the development API is
`http://127.0.0.1:8000`. `VITE_API_BASE_URL` overrides it; an empty value uses
same-origin `/api/` requests. Vite settings are public: never put credentials
in a `VITE_*` variable. Use 127.0.0.1 consistently during local Google login.

## Features and navigation

- `/search`: default Riga center, browser location or explicit address lookup;
  choose a Geoapify match before searching. Editing an address clears its old
  coordinates. Geoapify is called by the backend, not with a browser API key.
- `/results`: Cheapest / Nearest / Best value, station Map and Directions.
- `/map`: Leaflet markers/popups and OpenStreetMap tiles/attribution.
- `/analytics`: price history and demo forecasts.
- `/stations`: station directory with filters.
- Google account: saved fuel/radius, loading/saving/error feedback and logout.
  Guest search works without storing account preferences.

Real links and the History API support Back/Forward, reload and deep links.
Search URLs encode `lat`, `lon`, `radius`, `fuel`, `location`; map selection
also uses `station`. URL choices take priority over account defaults and do
not overwrite saved preferences merely by opening a link. Address/coordinates
are visible in shared URLs; noindex does not make them private.

## Responsive layout and accessibility

CSS Grid, Flexbox and media queries at 1100, 600 and 360 px adapt the layout;
short landscape screens have additional rules. A dynamic-viewport shell keeps
long content inside the working panel. Account/database panels collapse
independently; header and section title are not layout toggles.

Mobile uses compact navigation, station/result cards and History / Forecast
switching. Find address opens an empty focused input with `Enter street`;
Use current location closes that panel. Standard buttons/links/labels,
visible focus styles and ARIA state/labels provide basic accessibility.
Full WCAG contrast and keyboard-only audits have not been completed.

## Rendering and SEO

`npm run build` runs TypeScript, Vite and `scripts/build-seo.mjs`. It generates
route HTML, `404.html`, `robots.txt` and `sitemap.xml` under `dist/`.
Public introduction HTML exists before JavaScript; React replaces it with CSR.
This is not server-rendered station/account data or React hydration.

`VITE_SITE_URL` is a public build-time HTTP(S) origin without path/query or
credentials. Default: `https://fuelfinder.arthemisto.win`, matching Caddy.
Rebuild after changing it. Docker local builds use `http://127.0.0.1:8080`.

Each section has title/description, canonical and social metadata. Search has
WebSite JSON-LD. Sitemap includes Search, Map, Analytics and Stations; Results,
query URLs and errors use noindex. Canonical/social URLs omit search values.
Nginx redirects `/` to `/search`, serves route HTML and returns real HTTP 404
for unknown routes. Vite's development fallback is different. Robots/sitemap
are generated build artifacts, not Vite development endpoints. Social preview
artwork and actual public indexing/ranking have not been verified.

## Production browser security

The Docker image builds static assets with Node and serves them using Nginx.
`BACKEND_UPSTREAM=backend:8000` controls its API proxy. Nginx sets CSP, nosniff,
DENY framing, Referrer-Policy and Permissions-Policy on success/error/API
responses. CSP permits same-origin scripts/API and OSM tile images; inline
styles remain necessary for Leaflet/charts. Google login is a top-level
redirect, not a Google iframe/SDK. HSTS is configured at the HTTPS Caddy edge.
API requests time out after 15 seconds, including body reading.

## Tests and validation

From `frontend/`, build before inspecting SEO artifacts:

```powershell
npm test
npm run build
npm run test:seo
npm run lint
```

Latest verified security version: 13 Node tests passed, three SEO artifact
checks passed; production build and ESLint passed. Tests cover routing,
search/URL validation, timeout/recovery, metadata, canonical URLs and JSON-LD.

Manual checks previously covered 320x568, 390x844, 768x1024, 1366x900 and
landscape layouts: compact lists, address behavior, internal scrolling,
History/Forecast and navigation. The full viewport matrix was not repeated
after security hardening. With CSP enabled, the existing account/preferences,
25 markers and OSM tiles loaded without observed console errors/warnings.
These checks do not constitute exhaustive device/browser testing.
