import { useEffect, useState, type FormEvent } from 'react'

import { getFuelTypes, searchAddresses, type GeocodingResult } from '../api/fuelFinderApi'
import type { SearchRequest } from '../types/search'
import type { FuelType } from '../types/station'

type SearchPageProps = {
  onSearch: (request: SearchRequest) => void
}

const defaultLocationLabel = 'Riga, Latvia'
const defaultLocationStatus = 'Default search center: Riga, Latvia.'
const defaultCoordinates = {
  latitude: 56.9496,
  longitude: 24.1052,
}

const fallbackFuelTypeOptions: { value: FuelType; label: string }[] = [
  { value: 'diesel', label: 'Diesel' },
  { value: 'petrol95', label: 'Petrol 95' },
  { value: 'petrol98', label: 'Petrol 98' },
  { value: 'lpg', label: 'LPG' },
  { value: 'diesel_plus', label: 'Diesel Plus' },
  { value: 'electric', label: 'Electric' },
]

export function SearchPage({ onSearch }: SearchPageProps) {
  const [location, setLocation] = useState(defaultLocationLabel)
  const [radiusKm, setRadiusKm] = useState(5)
  const [fuelType, setFuelType] = useState<FuelType>('diesel')
  const [fuelTypeOptions, setFuelTypeOptions] = useState(
    fallbackFuelTypeOptions,
  )
  const [coordinates, setCoordinates] = useState<typeof defaultCoordinates | null>(defaultCoordinates)
  const [locationStatus, setLocationStatus] = useState(defaultLocationStatus)
  const [addressResults, setAddressResults] = useState<GeocodingResult[]>([])
  const [isLocating, setIsLocating] = useState(false)
  const [locationError, setLocationError] = useState<string | null>(null)

  useEffect(() => {
    const loadFuelTypes = async () => {
      try {
        const apiFuelTypes = await getFuelTypes()

        setFuelTypeOptions(
          apiFuelTypes.map((apiFuelType) => ({
            value: apiFuelType.code as FuelType,
            label: apiFuelType.label,
          })),
        )
      } catch {
        setFuelTypeOptions(fallbackFuelTypeOptions)
      }
    }

    void loadFuelTypes()
  }, [])

  const handleSearch = () => {
    if (!coordinates || isLocating) return
    onSearch({
      location,
      radiusKm,
      fuelType,
      latitude: coordinates.latitude,
      longitude: coordinates.longitude,
    })
  }

  const handleAddressSearch = async () => {
    if (isLocating) return
    const query = location.trim()
    setLocationError(null)
    setAddressResults([])

    if (query.length < 3) {
      setLocationError('Enter at least 3 characters to search for an address.')
      return
    }

    setIsLocating(true)
    setLocationStatus('Searching for addresses in Latvia...')
    try {
      const results = await searchAddresses(query)
      setAddressResults(results)
      setLocationStatus(results.length
        ? 'Select an address below to use it as your search center.'
        : 'No addresses found. Try adding a street number and city.')
    } catch (error) {
      setLocationError(error instanceof Error ? error.message : 'Address search failed. Please try again.')
      setLocationStatus('Try another address or use your current location.')
    } finally {
      setIsLocating(false)
    }
  }

  const handleSelectAddress = (address: GeocodingResult) => {
    setLocation(address.label)
    setCoordinates({ latitude: address.latitude, longitude: address.longitude })
    setAddressResults([])
    setLocationError(null)
    setLocationStatus('Address selected. You can now find stations.')
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (coordinates) handleSearch()
    else void handleAddressSearch()
  }

  const handleUseCurrentLocation = () => {
    if (isLocating) return
    setAddressResults([])
    setLocationError(null)
    if (!navigator.geolocation) {
      setCoordinates(defaultCoordinates)
      setLocation(defaultLocationLabel)
      setLocationStatus(
        'Geolocation is not supported. Default Riga center selected.',
      )
      return
    }

    setIsLocating(true)
    setLocationStatus('Requesting current location...')

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const latitude = Number(position.coords.latitude.toFixed(5))
        const longitude = Number(position.coords.longitude.toFixed(5))

        setCoordinates({ latitude, longitude })
        setLocation(`Current location: ${latitude}, ${longitude}`)
        setLocationStatus('Current location selected.')
        setIsLocating(false)
      },
      () => {
        setCoordinates(defaultCoordinates)
        setLocation(defaultLocationLabel)
        setLocationStatus(
          'Current location unavailable. Default Riga center selected.',
        )
        setIsLocating(false)
      },
      { timeout: 10000 },
    )
  }

  return (
    <section className="page-content search-page">
      <h1 className="sr-only">Find nearby fuel stations</h1>

      <form className="search-form" onSubmit={handleSubmit}>
        <label className="search-form-wide">
          Location
          <input
            type="text"
            value={location}
            maxLength={200}
            disabled={isLocating}
            placeholder="Street, house number, city in Latvia"
            aria-describedby="location-status"
            onChange={(event) => {
              setLocation(event.target.value)
              setCoordinates(null)
              setAddressResults([])
              setLocationError(null)
              setLocationStatus('Find and select an address before searching for stations.')
            }}
          />
        </label>

        <div className="address-search-controls search-form-wide">
          <button type="button" className="secondary-action" disabled={isLocating || location.trim().length < 3} onClick={() => void handleAddressSearch()}>
            {isLocating ? 'Locating...' : 'Find address'}
          </button>
          <p className="geocoding-attribution">
            Address search powered by <a href="https://www.geoapify.com/">Geoapify</a>. Data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>.
          </p>
        </div>

        {addressResults.length > 0 && (
          <ul className="address-results search-form-wide" aria-label="Matching addresses">
            {addressResults.map((address, index) => (
              <li key={`${address.latitude}-${address.longitude}-${index}`}>
                <button type="button" onClick={() => handleSelectAddress(address)}>{address.label}</button>
              </li>
            ))}
          </ul>
        )}

        <label>
          Radius
          <select
            value={radiusKm}
            onChange={(event) => setRadiusKm(Number(event.target.value))}
          >
            <option value="5">5 km</option>
            <option value="10">10 km</option>
            <option value="20">20 km</option>
            <option value="50">50 km</option>
            <option value="100">100 km</option>
          </select>
        </label>

        <label>
          Fuel type
          <select
            value={fuelType}
            onChange={(event) => setFuelType(event.target.value as FuelType)}
          >
            {fuelTypeOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <p id="location-status" className="location-status" role="status">{locationStatus}</p>
        {locationError && <p className="location-error search-form-wide" role="alert">{locationError}</p>}

        <div className="search-actions">
          <button type="submit" className="primary-action" disabled={!coordinates || isLocating}>
            Find stations
          </button>

          <button
            type="button"
            className="secondary-action"
            onClick={handleUseCurrentLocation}
            disabled={isLocating}
          >
            Use current location
          </button>
        </div>
      </form>
    </section>
  )
}
