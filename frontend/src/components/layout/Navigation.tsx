import {
  Fuel,
  List,
  MapPin,
  Search,
  TrendingUp,
  ChevronDown,
  ChevronUp,
  type LucideIcon,
} from 'lucide-react'

import type { PageName } from '../../types/page'

type NavigationProps = {
  activePage: PageName | null
  onPageChange: (page: PageName) => void
  pageHref: (page: PageName) => string
  collapsed: boolean
  onToggle: () => void
}

const navigationItems: { page: PageName; label: string; Icon: LucideIcon }[] = [
  { page: 'search', label: 'Search', Icon: Search },
  { page: 'results', label: 'Results', Icon: List },
  { page: 'map', label: 'Map', Icon: MapPin },
  { page: 'analytics', label: 'Analytics', Icon: TrendingUp },
  { page: 'stations', label: 'All Stations', Icon: Fuel },
]

export function Navigation({ activePage, onPageChange, pageHref, collapsed, onToggle }: NavigationProps) {
  const active = navigationItems.find((item) => item.page === activePage) ?? navigationItems[0]
  const ActiveIcon = active.Icon
  return (
    <nav className="navigation" aria-label="Main navigation" data-collapsed={collapsed}>
      <div className="mobile-active-nav">
        <span><ActiveIcon size={28} aria-hidden="true" />{active.label}</span>
        <button type="button" className="nav-toggle" aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'} aria-expanded={!collapsed} aria-controls="navigation-items" onClick={onToggle}>
          {collapsed ? <ChevronDown size={20} aria-hidden="true" /> : <ChevronUp size={20} aria-hidden="true" />}
        </button>
      </div>
      <div id="navigation-items" className="navigation-items">
      {navigationItems.map(({ page, label, Icon }) => (
        <a
          key={page}
          href={pageHref(page)}
          className={
            activePage === page ? 'nav-button nav-button-active' : 'nav-button'
          }
          onClick={(event) => {
            if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
            event.preventDefault()
            onPageChange(page)
          }}
          aria-current={activePage === page ? 'page' : undefined}
        >
          <Icon aria-hidden="true" size={24} strokeWidth={2.5} />
          <span>{label}</span>
        </a>
      ))}
      </div>
    </nav>
  )
}
