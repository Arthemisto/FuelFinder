import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { loadEnv } from 'vite'

import { defaultSiteUrl, getMetadata, indexedPages, normalizeSiteUrl, pageContent } from '../src/seo/metadata.ts'

const read = (file) => readFile(new URL(`../dist/${file}`, import.meta.url), 'utf8')
const environment = loadEnv('production', fileURLToPath(new URL('../', import.meta.url)), 'VITE_')
const siteUrl = normalizeSiteUrl(process.env.VITE_SITE_URL || environment.VITE_SITE_URL || defaultSiteUrl)

test('built sections expose metadata and meaningful HTML before JavaScript executes', async () => {
  for (const page of Object.keys(pageContent)) {
    const html = await read(`${page}/index.html`)
    assert.ok(html.includes(`<title>${getMetadata(page).title}</title>`))
    assert.match(html, /<meta name="description" content="[^"]+"/)
    assert.ok(html.includes(`<h1>${pageContent[page].heading}</h1>`))
    assert.match(html, /<nav aria-label="Public sections">/)
    assert.match(html, /property="og:title"/)
    assert.equal((html.match(/rel="canonical"/g) || []).length, 1)
    assert.match(html, /<script[^>]+src="\/assets\//)
  }
})

test('sitemap contains only public absolute canonical URLs and robots references it', async () => {
  const sitemap = await read('sitemap.xml')
  assert.equal((sitemap.match(/<loc>/g) || []).length, indexedPages.length)
  for (const page of indexedPages) assert.ok(sitemap.includes(`${siteUrl}/${page}`))
  assert.equal(sitemap.includes('/results'), false)
  assert.equal(/<loc>[^<]*\?/.test(sitemap), false)
  const robots = await read('robots.txt')
  assert.ok(robots.includes(`Sitemap: ${siteUrl}/sitemap.xml`))
  assert.ok(robots.includes('Disallow: /api/'))
  assert.equal(robots.includes('Disallow: /assets'), false)
})

test('fallback and result HTML are noindex and root has valid JSON-LD', async () => {
  assert.ok((await read('404.html')).includes('content="noindex, follow"'))
  assert.equal((await read('404.html')).includes('rel="canonical"'), false)
  assert.ok((await read('results/index.html')).includes('content="noindex, follow"'))
  const root = await read('index.html')
  const schema = JSON.parse(root.match(/<script type="application\/ld\+json" id="website-schema">([\s\S]*?)<\/script>/)[1])
  assert.equal(schema['@type'], 'WebSite')
  assert.ok(root.includes('demonstration data'))
})
