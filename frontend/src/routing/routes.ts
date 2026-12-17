import type { PageName } from '../types/page'
import type { SearchRequest } from '../types/search'
import type { FuelType } from '../types/station'

const pages: PageName[] = ['search', 'results', 'map', 'analytics', 'stations']
const fuels: FuelType[] = ['diesel', 'diesel_plus', 'petrol95', 'petrol98', 'lpg', 'electric']
const searchKeys = ['lat', 'lon', 'radius', 'fuel', 'location']

export type AppRoute = {
  page: PageName | null
  searchRequest: SearchRequest | null
  selectedStationId: number | null
  invalidSearch: boolean
}

function finiteNumber(value: string | null): number | null {
  if (value === null || value.trim() === '') return null
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

export function readRoute(pathname: string, search: string): AppRoute {
  const path = pathname.replace(/\/+$/, '') || '/'
  const name = path === '/' ? 'search' : path.slice(1)
  const page = pages.includes(name as PageName) ? name as PageName : null
  const params = new URLSearchParams(search)
  const hasSearch = searchKeys.some((key) => params.has(key))
  const latitude = finiteNumber(params.get('lat'))
  const longitude = finiteNumber(params.get('lon'))
  const radiusKm = finiteNumber(params.get('radius'))
  const fuelType = params.get('fuel') as FuelType
  const valid = hasSearch && latitude !== null && Math.abs(latitude) <= 90
    && longitude !== null && Math.abs(longitude) <= 180
    && radiusKm !== null && [5, 10, 20, 50, 100].includes(radiusKm)
    && fuels.includes(fuelType)
    && searchKeys.every((key) => params.getAll(key).length <= 1)
  const station = finiteNumber(params.get('station'))

  return {
    page,
    searchRequest: valid ? {
      latitude, longitude, radiusKm, fuelType,
      location: (params.get('location') || `${latitude}, ${longitude}`).slice(0, 200),
    } : null,
    selectedStationId: page === 'map' && station !== null && Number.isSafeInteger(station) && station > 0 ? station : null,
    invalidSearch: hasSearch && !valid,
  }
}

export function routeUrl(page: PageName, request: SearchRequest | null = null, stationId: number | null = null): string {
  const params = new URLSearchParams()
  if (request?.latitude !== undefined && request.longitude !== undefined) {
    params.set('lat', String(request.latitude))
    params.set('lon', String(request.longitude))
    params.set('radius', String(request.radiusKm))
    params.set('fuel', request.fuelType)
    params.set('location', request.location)
  }
  if (page === 'map' && stationId !== null) params.set('station', String(stationId))
  const query = params.toString()
  return `/${page}${query ? `?${query}` : ''}`
}
