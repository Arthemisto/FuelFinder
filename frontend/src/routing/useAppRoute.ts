import { useMemo, useSyncExternalStore } from 'react'

import { readRoute } from './routes'

const navigationEvent = 'fuelfinder:navigate'

function subscribe(callback: () => void) {
  window.addEventListener('popstate', callback)
  window.addEventListener(navigationEvent, callback)
  return () => {
    window.removeEventListener('popstate', callback)
    window.removeEventListener(navigationEvent, callback)
  }
}

function getSnapshot() {
  return window.location.pathname + window.location.search
}

export function navigate(url: string, replace = false) {
  if (getSnapshot() === url) return
  if (replace) window.history.replaceState(null, '', url)
  else window.history.pushState(null, '', url)
  window.dispatchEvent(new Event(navigationEvent))
}

export function useAppRoute() {
  const url = useSyncExternalStore(subscribe, getSnapshot)
  return useMemo(() => {
    const parsed = new URL(url, window.location.origin)
    return { ...readRoute(parsed.pathname, parsed.search), url }
  }, [url])
}
