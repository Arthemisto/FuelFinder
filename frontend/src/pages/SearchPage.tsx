import { useEffect, useRef, useState, type FormEvent } from 'react'

import { getFuelTypes, getPreferences, savePreferences, searchAddresses, type GeocodingResult } from '../api/fuelFinderApi'
import type { SearchRequest } from '../types/search'
import type { FuelType } from '../types/station'

type SearchPageProps = {
  onSearch: (request: SearchRequest) => void
  initialSearch?: SearchRequest | null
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

export function SearchPage({ onSearch, initialSearch }: SearchPageProps) {
  const [location, setLocation] = useState(initialSearch?.location ?? defaultLocationLabel)
  const [radiusKm, setRadiusKm] = useState(initialSearch?.radiusKm ?? 5)
  const [fuelType, setFuelType] = useState<FuelType>(initialSearch?.fuelType ?? 'diesel')
  const [fuelTypeOptions, setFuelTypeOptions] = useState(
    fallbackFuelTypeOptions,
  )
  const [coordinates, setCoordinates] = useState<typeof defaultCoordinates | null>(
    initialSearch?.latitude !== undefined && initialSearch.longitude !== undefined
      ? { latitude: initialSearch.latitude, longitude: initialSearch.longitude } : defaultCoordinates,
  )
  const [locationStatus, setLocationStatus] = useState(initialSearch ? 'Search center restored from this link.' : defaultLocationStatus)
  const [addressResults, setAddressResults] = useState<GeocodingResult[]>([])
  const [isLocating, setIsLocating] = useState(false)
  const [locationError, setLocationError] = useState<string | null>(null)
  const [preferencesLoading, setPreferencesLoading] = useState(true)
  const [isSavingPreferences, setIsSavingPreferences] = useState(false)
  const [canSavePreferences, setCanSavePreferences] = useState(false)
  const [preferencesStatus, setPreferencesStatus] = useState('Loading account preferences...')
  const [preferencesError, setPreferencesError] = useState<string | null>(null)
  const [addressOpen, setAddressOpen] = useState(false)
  const addressInput = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (addressOpen) addressInput.current?.focus({ preventScroll: true })
  }, [addressOpen])

  useEffect(() => {
    let active = true
    getPreferences()
      .then((preferences) => {
        if (!active) return
        if (preferences) {
          if (!initialSearch) {
            setFuelType(preferences.fuel_type)
            setRadiusKm(preferences.radius_km)
          }
          setCanSavePreferences(true)
          setPreferencesStatus(initialSearch
            ? 'Choices restored from this link. Changes will be saved to your account.'
            : 'Fuel and radius are saved automatically to your account.')
        } else {
          setPreferencesStatus('Sign in to remember your fuel and radius across visits.')
        }
      })
      .catch(() => {
        if (active) setPreferencesStatus('Account preferences are unavailable. You can still search.')
      })
      .finally(() => { if (active) setPreferencesLoading(false) })
    return () => { active = false }
  }, [initialSearch])

  const saveChoices = async (fuel: FuelType, radius: number) => {
    if (!canSavePreferences || isSavingPreferences) return
    setIsSavingPreferences(true)
    setPreferencesError(null)
    setPreferencesStatus('Saving preferences...')
    try {
      await savePreferences({ fuel_type: fuel, radius_km: radius })
      setPreferencesStatus('Preferences saved to your account.')
    } catch (reason) {
      setPreferencesStatus('Your current choices can still be used for this search.')
      setPreferencesError(reason instanceof Error ? reason.message : 'Preferences were not saved.')
    } finally {
      setIsSavingPreferences(false)
    }
  }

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
    if (!coordinates || isLocating || preferencesLoading || isSavingPreferences) return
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

  const handleToggleAddress = () => {
    if (isLocating) return
    if (!addressOpen) {
      setLocation('')
      setCoordinates(null)
      setAddressResults([])
      setLocationError(null)
      setLocationStatus('Enter a street and select an address before searching for stations.')
    }
    setAddressOpen((open) => !open)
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
    setAddressOpen(false)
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
      <h1>Find fuel stations in Latvia</h1>
      <p className="search-description">Compare nearby stations using sample prices. FuelFinder is a demo; prices are not live offers.</p>

      <form className="search-form" onSubmit={handleSubmit}>
        <div className="search-toolbar search-form-wide">
          <button type="button" className="secondary-action mobile-address-toggle" aria-expanded={addressOpen} aria-controls="address-panel" disabled={isLocating} onClick={handleToggleAddress}>Find address</button>
          <button type="button" className="secondary-action" onClick={handleUseCurrentLocation} disabled={isLocating}>Use current location</button>
          <button type="submit" className="primary-action" disabled={!coordinates || isLocating || preferencesLoading || isSavingPreferences}>Find stations</button>
        </div>
        <p className="mobile-search-center search-form-wide" title={location}>Search center: {coordinates ? location : 'Select an address'}</p>
        <div id="address-panel" className="address-panel" data-open={addressOpen}>
        <label className="search-form-wide">
          Location
          <input
            ref={addressInput}
            type="text"
            value={location}
            maxLength={200}
            disabled={isLocating}
            placeholder="Enter street"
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
            {isLocating ? 'Locating...' : 'Search address'}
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
        </div>

        <label className="radius-field">
          Radius
          <select
            value={radiusKm}
            disabled={preferencesLoading || isSavingPreferences}
            onChange={(event) => {
              const radius = Number(event.target.value)
              setRadiusKm(radius)
              void saveChoices(fuelType, radius)
            }}
          >
            <option value="5">5 km</option>
            <option value="10">10 km</option>
            <option value="20">20 km</option>
            <option value="50">50 km</option>
            <option value="100">100 km</option>
          </select>
        </label>

        <label className="fuel-field">
          Fuel type
          <select
            value={fuelType}
            disabled={preferencesLoading || isSavingPreferences}
            onChange={(event) => {
              const fuel = event.target.value as FuelType
              setFuelType(fuel)
              void saveChoices(fuel, radiusKm)
            }}
          >
            {fuelTypeOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <div className="preferences-status search-form-wide">
          <p className="preferences-message" role="status">{preferencesStatus}</p>
          <p className="mobile-preferences-message" aria-hidden="true">{preferencesError ? 'Not saved — retry below.' : preferencesLoading ? 'Loading preferences...' : isSavingPreferences ? 'Saving...' : canSavePreferences ? 'Preferences saved to your account.' : 'Guest mode. Sign in to save choices.'}</p>
          {preferencesError && (
            <>
              <p className="location-error" role="alert">{preferencesError}</p>
              <button type="button" className="secondary-action" disabled={isSavingPreferences} onClick={() => void saveChoices(fuelType, radiusKm)}>Retry saving</button>
            </>
          )}
        </div>
        <p id="location-status" className="location-status" data-visible={isLocating || locationStatus.includes('unavailable') || locationStatus.includes('not supported')} role="status">{locationStatus}</p>
        {locationError && <p className="location-error search-form-wide" role="alert">{locationError}</p>}

        <p className="mobile-demo-note search-form-wide">Demo prices · not live offers</p>
      </form>
    </section>
  )
}
