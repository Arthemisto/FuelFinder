import assert from 'node:assert/strict'
import test from 'node:test'

import { readRoute, routeUrl } from '../src/routing/routes.ts'

const request = {
  latitude: 56.9496, longitude: 24.1052, radiusKm: 20,
  fuelType: 'petrol95', location: 'Brīvības iela 1, Rīga & centrs',
}

test('all sections have routes; root is search and unknown routes remain unknown', () => {
  assert.equal(readRoute('/', '').page, 'search')
  for (const page of ['search', 'results', 'map', 'analytics', 'stations']) {
    assert.equal(readRoute(`/${page}`, '').page, page)
    assert.equal(readRoute(`/${page}/`, '').page, page)
  }
  assert.equal(readRoute('/does-not-exist', '').page, null)
})

test('search links restore coordinates, radius, fuel and Unicode address exactly', () => {
  const url = new URL(routeUrl('results', request), 'http://localhost')
  const parsed = readRoute(url.pathname, url.search)
  assert.deepEqual(parsed.searchRequest, request)
  assert.equal(parsed.invalidSearch, false)
})

test('zero coordinates and coordinate boundaries are valid', () => {
  for (const [lat, lon] of [[0, 0], [-90, -180], [90, 180]]) {
    const parsed = readRoute('/results', `?lat=${lat}&lon=${lon}&radius=5&fuel=diesel`)
    assert.equal(parsed.invalidSearch, false)
    assert.equal(parsed.searchRequest.latitude, lat)
    assert.equal(parsed.searchRequest.longitude, lon)
  }
})

test('malformed, incomplete and duplicated parameters do not silently become another search', () => {
  const valid = 'lat=56.95&lon=24.1&radius=10&fuel=diesel'
  for (const query of [
    'fuel=diesel', 'lat=56.95',
    valid.replace('56.95', 'NaN'), valid.replace('56.95', '91'),
    valid.replace('24.1', 'Infinity'), valid.replace('24.1', '181'),
    valid.replace('lat=56.95', 'lat='), valid.replace('radius=10', 'radius=-1'),
    valid.replace('radius=10', 'radius=999'), valid.replace('fuel=diesel', 'fuel=unknown'),
    `${valid}&lat=50`,
  ]) {
    const parsed = readRoute('/results', `?${query}`)
    assert.equal(parsed.invalidSearch, true, query)
    assert.equal(parsed.searchRequest, null, query)
  }
})

test('selected station survives a map link but is removed on other sections', () => {
  const url = new URL(routeUrl('map', request, 3), 'http://localhost')
  assert.equal(readRoute(url.pathname, url.search).selectedStationId, 3)
  assert.deepEqual(readRoute(url.pathname, url.search).searchRequest, request)
  assert.equal(readRoute('/results', url.search).selectedStationId, null)
  assert.equal(new URL(routeUrl('stations', request, 3), 'http://localhost').searchParams.has('station'), false)
})

test('invalid station identifiers are ignored', () => {
  for (const id of ['0', '-1', 'NaN', '1.5', 'Infinity', '9007199254740992']) {
    assert.equal(readRoute('/map', `?station=${id}`).selectedStationId, null)
  }
})

test('plain section links and OAuth error query do not trigger search validation', () => {
  assert.equal(routeUrl('analytics'), '/analytics')
  assert.equal(readRoute('/', '?auth_error=google').invalidSearch, false)
  assert.equal(readRoute('/results', '').searchRequest, null)
  assert.equal(readRoute('/map', '?station=3').selectedStationId, 3)
})
