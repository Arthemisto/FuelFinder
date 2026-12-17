# FuelFinder automated checks

## Security hardening (2026-12-18)

- Local Oracle application password rotated; authentication with the disclosed
  historical password was rejected. Existing oradata and seven table counts
  were preserved; Oracle ports 1521/5500 now bind to 127.0.0.1 only.
- Backend: 46 tests passed on local Oracle, including new quota, forwarding
  spoof resistance, bounded limiter memory, query-free logs and production
  configuration tests. SQLite container: 43 passed, 3 Oracle-only skipped.
- Frontend: 13 tests, production build, three SEO checks and ESLint passed.
- Secret guard: two regression tests passed, including index-vs-working-tree
  scanning and output redaction. Working-tree and staged scans passed. The
  local pre-commit hook is enabled; CI workflow was added separately.
- Docker backend ran as UID 10001. SQLite writes and preference/session
  persistence across a restart were checked under that UID. Oracle account
  persistence and logout were also verified using the isolated smoke account.
- Real HTTP checks verified security headers on success/error/API responses,
  HTTP 429 after the geocoding budget, and no query probe in either container's
  new logs. The quota check used invalid whitespace to avoid provider credits.
- Browser check with CSP: existing account/preferences loaded, 25 Leaflet
  markers and 10 OSM tiles loaded, no console errors/warnings were observed.
- No live cloud deployment or Wallet contents were accessed. Actual cloud
  HTTPS/OAuth, Wallet file access for UID 10001 and mTLS require deployment
  verification. See SECURITY.md for limiter/proxy/scanner limitations.

## Latest verified scope

Latest database check: **39 passed** with local Oracle XE 21c selected via
`backend/run-oracle-tests.ps1`; **36 passed, 3 skipped** with SQLite via
`python -m pytest -q`. The Oracle run includes 21 existing API tests against
Oracle, three opt-in Oracle account/API scenarios, ten isolated SQLite auth /
preference regressions, and five algorithm tests. Google responses in account
tests are mocked; a real browser Google login against Oracle was not performed.

The Oracle account tests create only missing auth tables and uniquely named
synthetic accounts; those accounts, sessions and preferences are cleaned up.
Core row counts were unchanged: 25 stations, 6 fuel types, 88 station/fuel links,
32,319 price records. A DB trigger in the isolated regression test rejects empty
required user fields to reproduce Oracle's empty-string/NULL behavior; this is
not a replacement for the opt-in tests against the real Oracle.

The following paragraphs record earlier frontend and feature verification.

The account preferences change was verified with 12 passing tests: seven auth
and preference tests, two distance tests, and three forecast tests. Frontend
production build and ESLint also passed. This is not a full-suite result.

The URL navigation change additionally passed seven frontend routing tests,
production build and ESLint. Backend code was unchanged in that step, so the
12-test backend result above refers to the previous account-preferences check.

The SEO change passed all 12 frontend unit tests (seven routing + five SEO),
three generated-artifact tests, production build and ESLint. Browser checks
confirmed that navigation updates title, description, canonical, Open Graph,
robots and JSON-LD without duplicating tags. Backend tests were not rerun for
this frontend-only change. Docker/Nginx runtime validation remains pending
because Docker Desktop's engine was not running.

From `backend/` (install requirements and configure local .env first):

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_auth_sessions.py tests/test_distance_algorithm.py tests/test_forecast_algorithm.py -q
```

Auth tests use isolated in-memory SQLite and mocked Google responses. They do
not call Google or modify the application database. OAuth callback tests require
SESSION_SECRET to be configured before starting pytest; otherwise they skip.
They verify application behavior; real Google token validation is delegated to
Authlib and requires a separate real-login smoke check.

| Area | Automated checks |
| --- | --- |
| Sessions | Login creates a hashed server-side token; account is accessible only with a valid session; another client remains a guest |
| Logout | Hostile Origin rejected; valid logout invalidates the session even if its old cookie is replayed |
| Expiry | Expired and fabricated session cookies do not authenticate |
| OAuth | Callback with missing/forged state creates no account; unverified Google identity rejected |
| Preferences | Defaults returned for a new user; fuel and radius persist across clients and new sessions; logout preserves choices |
| Isolation | One account cannot read another account's choices |
| Validation | Invalid fuel/radius and an injected user_id rejected; requests without a session or trusted Origin rejected |
| Distance | Same-point distance is zero; Riga–Jelgava distance checked |
| Forecast | Empty history, one-point history, and extrapolation checked |

## Frontend checks

From `frontend/`:

```powershell
npm.cmd test
npm.cmd run build
npm.cmd run test:seo
npm.cmd run lint
```

`npm.cmd test` uses Node 24's built-in test runner. Seven tests cover section
paths, Unicode query round-trips, zero/boundary coordinates, invalid/incomplete/
duplicate search parameters, map selection, invalid station IDs, and OAuth error
queries. These test URL serialization/validation; history navigation is checked
separately in the browser.

Five SEO unit tests cover unique public metadata, query/result/error noindex,
canonical domain changes, rejecting unsafe site origins, and truthful WebSite
structured data. Three post-build checks inspect all generated section HTML,
absolute canonical URLs in sitemap, robots, 404/results noindex and JSON-LD.
They inspect files before JavaScript executes; they do not prove Google indexing.

Build checks TypeScript and creates the production bundle. Lint checks code
rules. Neither command replaces browser interaction tests.

## Existing API suite

`backend/tests/test_api_endpoints.py` contains 21 additional integration tests
for health, status, fuel types, station lists/details/filters, search and analytics.
These use the configured application database and expect seeded demo data.
They now pass in both full SQLite and local Oracle runs. The installed Starlette
and Authlib accept the project's `httpx` through a deprecated compatibility
fallback; they recommend migrating to `httpx2`. The current full runs emit
deprecation warnings, not errors. That dependency migration is separate work.

## Local Oracle checks

Start the existing `oraxe` container, prepare untracked
`backend/.env.oracle.local` from its example, then from backend:

```powershell
powershell -ExecutionPolicy Bypass -File .\run-oracle-tests.ps1
```

The script refuses cloud hosts, selects Oracle only for its child process,
disables cloud wallet settings, uses a test-only cookie signing key, and runs
the full backend suite. Normal `pytest` skips the three Oracle integration
scenarios unless FUELFINDER_ORACLE_TEST_URL is explicitly configured. Existing
fuel tables must already contain the expected demo dataset; no seed is run.

## Local Docker verification

Both application images built successfully. Backend tests inside the Python
3.11 image passed against Oracle and SQLite: 36 passed, 3 skipped in each mode.
The three opt-in Oracle scenarios remain covered by `run-oracle-tests.ps1`;
they are intentionally not enabled by these container test commands.

Verified both containers healthy, Oracle-to-SQLite switching, the existing
SQLite bind mount, and switching back to Oracle. Through Nginx, all five page
routes, status, stations and station search returned HTTP 200. Root redirect,
unknown-route 404, query noindex header, local sitemap origin and `nginx -t`
passed. Google login generated the expected Google authorization redirect and
the existing localhost callback. Actual Google sign-in/session persistence
through the new Docker frontend still requires a manual browser check.

Follow-up: npm dependencies were updated within the existing version ranges.
Both host audit and Docker `npm ci` now report zero npm vulnerabilities
(previously 19). This is an npm audit result, not a full security audit.
See `LOCAL_DOCKER.md` for setup and commands.

## Local reliability follow-up

- Frontend: 13 tests passed, including a real localhost HTTP response that
  stalls after its headers. The timeout aborts body reading and a subsequent
  request succeeds. Production build, three SEO checks and ESLint passed.
- Backend: 41 tests passed on local Oracle; SQLite container suite passed
  38 tests with three opt-in Oracle scenarios skipped. One host SQLite test
  run stalled in the restricted environment and was interrupted; the complete
  SQLite verification was performed inside Docker instead.
- `tools/check_local_persistence.py` verified sessions and preferences across
  an actual backend restart in both database modes, then logout/replay denial.
  Each run removed only its unique synthetic account; fuel-data counts stayed
  unchanged. Existing browser profile and LPG / 100 km preferences also
  restored after reload; browser station search and nearest sorting worked.
- OAuth now returns directly to `/search`; callback tests cover success and
  invalid-state redirects. Provider HTTP requests have a 15-second timeout.
  A fresh manual Google login after this update remains the final browser
  check; an existing authenticated session was checked successfully.
- Browser API requests have a 15-second timeout, including reading response
  bodies. Profile failures offer a retry. Database status handles unavailable
  connections without querying prices, and a failed price query rolls back.
  SQLAlchemy checks pooled connections before reuse; Oracle connection setup
  has a five-second timeout.
- Actual Oracle stop/start: `/api/status` returned HTTP 200 with
  `databaseStatus=disconnected` during the outage, then returned `connected`
  after Oracle recovered without restarting the backend.

## Manual browser checks

Results density follow-up: at 390x844 with collapsed account/status, the summary,
sorting and three 131 px result cards fit in the work panel without overflow.
At 320x568 there was no horizontal overflow and Map/Directions remained side
by side. Nearest sorting and the selected station's map URL were checked.
Production build and ESLint passed.

Density follow-up: at 390x844, analytics view buttons measured 32 px, period
buttons 28 px, and the complete history card about 355 px; the work panel had
no vertical overflow. Phone station entries measured about 102 px. Both screens
were also checked at 320x568 without horizontal overflow. Opening Find address
and pressing Use current location immediately collapsed the panel and updated
aria-expanded to false. Production build and ESLint passed.

Analytics/address follow-up at 390x844: Forecast shows only the forecast panel
with the work panel at scrollTop 0; switching back to History preserves the 1M
filter. Find address opens an empty, focused input with Enter street and disables
station search until coordinates are selected. Typing, closing and reopening
clears the draft again. Production build and ESLint passed.

Responsive follow-up: header and active section banner no longer contain layout
toggles; mobile navigation stays in its compact segmented bar. At 390x844,
clicking the header and Search banner did not change panel state. Database and
account still collapse independently; document dimensions remained 390x844.
Production build and ESLint passed for this follow-up.

Responsive redesign (first iteration): visually checked expanded and compact
Search at 390x844, short-screen compact mode at 320x568, independent account /
database / navigation toggles, opening the address panel and landscape Search
at 844x390. All five sections were checked at 320x568, 768x1024 and 1366x900.
Long content scrolls inside the work panel. These are manual browser checks,
not automated viewport tests or a claim that every device has been tested.
The latest redesign also passed the 12 existing frontend unit tests, production
build, three SEO artifact checks and ESLint; no new CSS-only tests were added.

- Address search: enter an address, choose a match, find stations; verify empty
  results and clearing stale coordinates after editing.
- Google: sign in, reload and verify the session, sign out, reload and verify guest mode.
- Preferences: sign in, change fuel/radius, wait for the saved message, reload;
  sign out and back in, then verify the same choices. Guest search still works.
- Navigation (verified): submit search, reload Results, open station map and
  reload, use Back twice to restore Search, then Forward to Results. Direct
  Analytics/Stations routes and invalid-search error screen were also checked.

Pytest runs assertions automatically when invoked. There is currently no GitHub
Actions workflow: tests do not automatically run on push. Browser smoke checks
are manual and should be reported separately from automated tests.
