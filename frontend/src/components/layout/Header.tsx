import { Fuel, Maximize2, Minimize2 } from 'lucide-react'

export function Header({ compact, onToggleCompact }: { compact: boolean; onToggleCompact: () => void }) {
  return (
    <header className="header-card">
      <div className="header-icon">
        <Fuel aria-hidden="true" size={34} strokeWidth={2.4} />
      </div>

      <div>
        <strong>Fuel Finder</strong>
        <p>Find the best fuel prices near you</p>
      </div>
      <button type="button" className="layout-toggle" onClick={onToggleCompact} aria-label={compact ? 'Expand layout' : 'Collapse layout'} title={compact ? 'Expand layout' : 'Collapse layout'}>
        {compact ? <Maximize2 size={18} aria-hidden="true" /> : <Minimize2 size={18} aria-hidden="true" />}
      </button>
    </header>
  )
}
