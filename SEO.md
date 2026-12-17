# FuelFinder SEO preparation

## Implemented

- Unique page titles and descriptions, English language and viewport metadata.
- Absolute canonical URLs using `VITE_SITE_URL`; no coordinates, addresses or
  other query values are included in canonical or Open Graph URLs.
- Open Graph and Twitter summary metadata, updated during SPA navigation.
- Minimal, truthful `WebSite` JSON-LD on Search; no invented reviews or offers.
- A visible Search heading and demo-price explanation; one semantic main landmark.
- Build-generated public HTML overviews and crawlable section links for all
  routes before JavaScript loads. React replaces the overview on startup.
- Sitemap with `/search`, `/map`, `/analytics`, `/stations`; Results excluded.
- Robots allows public pages/assets and disallows API/documentation paths.
- Results, query-bearing URLs and error screens use `noindex, follow`.
- Nginx adds X-Robots-Tag for query URLs, redirects `/` to `/search`, serves
  generated route HTML and returns a real 404 for unknown paths.

## Domain and deployment

Default: `https://fuelfinder.arthemisto.win`, matching `deploy/Caddyfile`.
`VITE_SITE_URL` is a public build setting and must be an HTTP(S) origin with no
path, query or credentials. Set it in the build environment or
`frontend/.env.local` and rebuild. Docker accepts it as a build argument.
No live server, DNS or Google Search Console settings were changed.

The sitemap and robots files are generated into `frontend/dist`; they are not
served by the Vite development server. Test a production build or deployment.
After deploying, check `/search`, `/stations`, `/robots.txt`, `/sitemap.xml`,
an unknown URL (HTTP 404), and a query-bearing URL's X-Robots-Tag.
Then submit the public sitemap in the site's verified Search Console property.

## Rendering and limits

This is static public overview HTML plus client-side React rendering. It does
not server-render the station list, prices, charts, maps or account content and
does not hydrate a server-rendered React tree. Crawlers that do not execute JS
receive the public introduction and links, not the live application data.
The demo data is explicitly labelled in public descriptions. Open Graph has
text metadata, but a social preview image has not been added.

Search links can contain a user's chosen address/coordinates; they are marked
noindex and excluded from sitemap, but noindex is not an access-control feature.
Google indexing and search ranking can only be evaluated after public deployment.
The site remains offline publicly during this local implementation step.

## Verification

From frontend: `npm.cmd test`, `npm.cmd run build`,
`npm.cmd run test:seo`, `npm.cmd run lint`. See [TESTING.md](TESTING.md).
Docker engine was unavailable, so Nginx runtime/header/redirect checks were not
executed locally. Vite dev/preview behavior is not a substitute for those checks.

References:
- [Google JavaScript SEO](https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics)
- [Sitemap requirements](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap)
- [Robots meta tags](https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag)
