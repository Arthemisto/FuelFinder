import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { loadEnv } from 'vite'

import { defaultSiteUrl, getMetadata, indexedPages, normalizeSiteUrl, pageContent, websiteSchema } from '../src/seo/metadata.ts'

const dist = new URL('../dist/', import.meta.url)
const template = await readFile(new URL('index.html', dist), 'utf8')
const environment = loadEnv('production', fileURLToPath(new URL('../', import.meta.url)), 'VITE_')
const siteUrl = normalizeSiteUrl(process.env.VITE_SITE_URL || environment.VITE_SITE_URL || defaultSiteUrl)
const escape = (value) => String(value).replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char])

function render(page) {
  const metadata = getMetadata(page, false, false, siteUrl)
  const meta = (attribute, key, value) => `<meta ${attribute}="${key}" content="${escape(value)}" />`
  const head = [
    `<title>${escape(metadata.title)}</title>`,
    meta('name', 'description', metadata.description),
    meta('name', 'robots', metadata.robots),
    meta('property', 'og:title', metadata.title),
    meta('property', 'og:description', metadata.description),
    meta('property', 'og:type', 'website'),
    meta('property', 'og:site_name', 'FuelFinder'),
    meta('name', 'twitter:card', 'summary'),
    meta('name', 'twitter:title', metadata.title),
    meta('name', 'twitter:description', metadata.description),
  ]
  if (metadata.canonical) {
    head.push(`<link rel="canonical" href="${escape(metadata.canonical)}" />`)
    head.push(meta('property', 'og:url', metadata.canonical))
  }
  if (page === 'search') head.push(`<script type="application/ld+json" id="website-schema">${JSON.stringify(websiteSchema(siteUrl)).replace(/</g, '\\u003c')}</script>`)
  const links = indexedPages.map((name) => `<a href="/${name}">${escape(pageContent[name].heading)}</a>`).join(' · ')
  // Public static overview, replaced by React on startup (not React hydration).
  const overview = `<main class="static-overview"><h1>${escape(metadata.heading)}</h1><p>${escape(metadata.description)}</p><p>${escape(metadata.details)}</p><nav aria-label="Public sections">${links}</nav><p>Interactive search, maps and account sign-in require JavaScript.</p></main>`
  if (!template.includes('<!-- seo:start -->') || !template.includes('<div id="root"></div>')) throw new Error('SEO build markers are missing.')
  return template.replace(/<!-- seo:start -->[\s\S]*?<!-- seo:end -->/, head.join('\n    '))
    .replace('<div id="root"></div>', `<div id="root">${overview}</div>`)
}

for (const page of Object.keys(pageContent)) {
  const directory = new URL(`${page}/`, dist)
  await mkdir(directory, { recursive: true })
  await writeFile(new URL('index.html', directory), render(page))
}
await writeFile(new URL('index.html', dist), render('search'))
await writeFile(new URL('404.html', dist), render(null))
await writeFile(new URL('robots.txt', dist), `User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /docs\nDisallow: /openapi.json\nSitemap: ${siteUrl}/sitemap.xml\n`)
const locations = indexedPages.map((page) => `  <url><loc>${escape(`${siteUrl}/${page}`)}</loc></url>`).join('\n')
await writeFile(new URL('sitemap.xml', dist), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${locations}\n</urlset>\n`)
console.log(`SEO HTML, robots.txt and sitemap generated in ${fileURLToPath(dist)} for ${siteUrl}`)
