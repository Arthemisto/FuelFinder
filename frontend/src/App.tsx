import { useEffect } from 'react'

import './App.css'
import { AppLayout } from './components/layout/AppLayout'
import { AnalyticsPage } from './pages/AnalyticsPage'
import { MapPage } from './pages/MapPage'
import { ResultsPage } from './pages/ResultsPage'
import { SearchPage } from './pages/SearchPage'
import { StationsPage } from './pages/StationsPage'
import type { PageName } from './types/page'
import type { SearchRequest } from './types/search'
import { routeUrl } from './routing/routes'
import { navigate, useAppRoute } from './routing/useAppRoute'

function App() {
  const route = useAppRoute()
  const { page: activePage, selectedStationId, searchRequest } = route

  useEffect(() => {
    const labels = { search: 'Find fuel', results: 'Search results', map: 'Station map', analytics: 'Price trends', stations: 'All stations' }
    document.title = `${activePage ? labels[activePage] : 'Page not found'} | FuelFinder`
  }, [activePage])

  const handleSearch = (request: SearchRequest) => {
    // Back from Results restores the submitted form, not its old defaults.
    navigate(routeUrl('search', request), true)
    navigate(routeUrl('results', request))
  }

  const handleShowStationOnMap = (stationId: number) => {
    navigate(routeUrl('map', searchRequest, stationId))
  }

  const handlePageChange = (page: PageName) => {
    navigate(routeUrl(page, searchRequest, page === 'map' ? selectedStationId : null))
  }

  const renderPage = () => {
    if (!activePage) {
      return <section className="page-content"><h1>Page not found</h1><p>Choose a section from the navigation.</p><a href="/search">Find fuel stations</a></section>
    }
    if (route.invalidSearch) {
      return <section className="page-content"><h1>Invalid search link</h1><p>The search coordinates, fuel or radius are missing or invalid.</p><a href="/search">Start a new search</a></section>
    }
    if (activePage === 'search') {
      return <SearchPage key={route.url} onSearch={handleSearch} initialSearch={searchRequest} />
    }

    if (activePage === 'results') {
      return (
        <ResultsPage
          searchRequest={searchRequest}
          onShowOnMap={handleShowStationOnMap}
        />
      )
    }

    if (activePage === 'map') {
      return (
        <MapPage
          selectedStationId={selectedStationId}
          searchRequest={searchRequest}
          onOpenList={() => handlePageChange('stations')}
        />
      )
    }

    if (activePage === 'analytics') {
      return <AnalyticsPage />
    }

    return <StationsPage onShowOnMap={handleShowStationOnMap} />
  }

  return (
    <AppLayout activePage={activePage} onPageChange={handlePageChange} pageHref={(page) => routeUrl(page, searchRequest, page === 'map' ? selectedStationId : null)}>
      {renderPage()}
    </AppLayout>
  )
}

export default App
