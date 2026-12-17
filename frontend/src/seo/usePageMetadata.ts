import { useEffect } from 'react'

import type { PageName } from '../types/page'
import { defaultSiteUrl, getMetadata, websiteSchema } from './metadata'

function setMeta(attribute: 'name' | 'property', key: string, value: string) {
  let element = document.head.querySelector<HTMLMetaElement>(`meta[${attribute}="${key}"]`)
  if (!element) {
    element = document.createElement('meta')
    element.setAttribute(attribute, key)
    document.head.append(element)
  }
  element.content = value
}

export function usePageMetadata(page: PageName | null, url: string, invalidSearch: boolean) {
  useEffect(() => {
    const siteUrl = import.meta.env.VITE_SITE_URL || defaultSiteUrl
    const metadata = getMetadata(page, new URL(url, window.location.origin).search !== '', invalidSearch, siteUrl)
    document.title = metadata.title
    setMeta('name', 'description', metadata.description)
    setMeta('name', 'robots', metadata.robots)
    setMeta('property', 'og:title', metadata.title)
    setMeta('property', 'og:description', metadata.description)
    setMeta('property', 'og:type', 'website')
    setMeta('property', 'og:site_name', 'FuelFinder')
    setMeta('name', 'twitter:card', 'summary')
    setMeta('name', 'twitter:title', metadata.title)
    setMeta('name', 'twitter:description', metadata.description)

    let canonical = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')
    if (metadata.canonical) {
      if (!canonical) {
        canonical = document.createElement('link')
        canonical.rel = 'canonical'
        document.head.append(canonical)
      }
      canonical.href = metadata.canonical
      setMeta('property', 'og:url', metadata.canonical)
    } else {
      canonical?.remove()
      document.head.querySelector('meta[property="og:url"]')?.remove()
    }

    let schema = document.head.querySelector<HTMLScriptElement>('#website-schema')
    if (page === 'search' && !invalidSearch) {
      if (!schema) {
        schema = document.createElement('script')
        schema.id = 'website-schema'
        schema.type = 'application/ld+json'
        document.head.append(schema)
      }
      schema.textContent = JSON.stringify(websiteSchema(siteUrl))
    } else schema?.remove()
  }, [page, url, invalidSearch])
}
