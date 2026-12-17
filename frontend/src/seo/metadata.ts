import type { PageName } from '../types/page'

export const defaultSiteUrl = 'https://fuelfinder.arthemisto.win'

export const pageContent: Record<PageName, { title: string; heading: string; description: string; details: string }> = {
  search: {
    title: 'Fuel stations in Latvia | FuelFinder demo',
    heading: 'Find fuel stations in Latvia',
    description: 'Explore demo fuel stations in Latvia and compare sample prices by fuel type and distance.',
    details: 'Search from Riga, find an address in Latvia, or choose your current location. Select a fuel type and radius to compare nearby stations. Prices are synthetic demonstration data, not live offers.',
  },
  results: {
    title: 'Compare nearby stations | FuelFinder demo',
    heading: 'Compare nearby fuel stations',
    description: 'Compare FuelFinder search results by sample fuel price, distance and best value, then open a station on the map.',
    details: 'Results depend on your chosen search center, fuel and radius. Fuel prices and station information belong to a demonstration dataset.',
  },
  map: {
    title: 'Fuel station map of Latvia | FuelFinder demo',
    heading: 'Fuel station map of Latvia',
    description: 'Explore the FuelFinder demo station map of Latvia and view sample prices, addresses and nearby search results.',
    details: 'The interactive OpenStreetMap view shows demonstration stations. Search for nearby stations first to apply a radius and highlight a selected result.',
  },
  analytics: {
    title: 'Demo fuel price trends | FuelFinder',
    heading: 'Demo fuel price trends',
    description: 'Explore synthetic fuel price history and a demonstration forecast for Latvia in FuelFinder. These are not live market prices.',
    details: 'History covers the demo period from June 2025 to June 2026. Filter by fuel and period to compare trends. The forecast is a simple extrapolation for educational use.',
  },
  stations: {
    title: 'Fuel station directory in Latvia | FuelFinder demo',
    heading: 'Fuel station directory in Latvia',
    description: 'Browse the FuelFinder demo directory of stations in Riga and other Latvian cities. Filter by brand and fuel type.',
    details: 'The directory includes demonstration stations for Neste, Circle K, Virsi, Viada and Kool. Prices, addresses and coordinates are sample data; check the operator before travelling.',
  },
}

export const indexedPages: PageName[] = ['search', 'map', 'analytics', 'stations']

export function normalizeSiteUrl(value: string): string {
  const parsed = new URL(value)
  if (!['http:', 'https:'].includes(parsed.protocol) || parsed.username || parsed.password
      || parsed.pathname !== '/' || parsed.search || parsed.hash) {
    throw new Error('VITE_SITE_URL must be an HTTP(S) origin without path, credentials or query.')
  }
  return parsed.origin
}

export function getMetadata(page: PageName | null, hasQuery = false, invalidSearch = false, siteUrl = defaultSiteUrl) {
  const origin = normalizeSiteUrl(siteUrl)
  const content = page ? pageContent[page] : {
    title: 'Page not found | FuelFinder', heading: 'Page not found',
    description: 'This FuelFinder page could not be found. Open search or the station directory.', details: '',
  }
  return {
    ...content,
    title: invalidSearch ? 'Invalid search link | FuelFinder' : content.title,
    canonical: page ? `${origin}/${page}` : null,
    robots: !page || page === 'results' || hasQuery || invalidSearch ? 'noindex, follow' : 'index, follow',
  }
}

export function websiteSchema(siteUrl = defaultSiteUrl) {
  const origin = normalizeSiteUrl(siteUrl)
  return {
    '@context': 'https://schema.org', '@type': 'WebSite',
    '@id': `${origin}/#website`, url: `${origin}/search`, name: 'FuelFinder',
    description: pageContent.search.description, inLanguage: 'en',
  }
}
