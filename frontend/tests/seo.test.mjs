import assert from 'node:assert/strict'
import test from 'node:test'

import { defaultSiteUrl, getMetadata, indexedPages, normalizeSiteUrl, pageContent, websiteSchema } from '../src/seo/metadata.ts'

test('public sections have unique titles, descriptions and absolute query-free canonical URLs', () => {
  assert.equal(new Set(indexedPages.map((page) => pageContent[page].title)).size, indexedPages.length)
  for (const page of indexedPages) {
    const metadata = getMetadata(page)
    assert.ok(metadata.description.length > 50)
    assert.equal(metadata.canonical, `${defaultSiteUrl}/${page}`)
    assert.equal(metadata.robots, 'index, follow')
  }
})

test('personal searches, errors and results are excluded from indexing', () => {
  for (const page of Object.keys(pageContent)) {
    assert.equal(getMetadata(page, true).robots, 'noindex, follow')
    assert.equal(getMetadata(page, false, true).robots, 'noindex, follow')
  }
  assert.equal(getMetadata('results').robots, 'noindex, follow')
  assert.equal(indexedPages.includes('results'), false)
  assert.equal(getMetadata(null).canonical, null)
  assert.equal(getMetadata(null).robots, 'noindex, follow')
})

test('canonical origin can change without retaining old domain', () => {
  assert.equal(getMetadata('stations', false, false, 'https://fuel.example/').canonical, 'https://fuel.example/stations')
  assert.equal(websiteSchema('https://fuel.example')['@id'], 'https://fuel.example/#website')
})

test('site URL rejects unsafe schemes, credentials, paths and queries', () => {
  for (const value of ['javascript:alert(1)', 'https://user:password@example.com', 'https://example.com/path', 'https://example.com?token=secret', 'https://example.com/#fragment']) {
    assert.throws(() => normalizeSiteUrl(value))
  }
})

test('structured data describes a demo website without invented ratings or prices', () => {
  const schema = websiteSchema()
  assert.equal(schema['@type'], 'WebSite')
  assert.match(schema.description, /demo/)
  assert.equal('aggregateRating' in schema, false)
  assert.equal('offers' in schema, false)
})
