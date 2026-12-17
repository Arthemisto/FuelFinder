import { useEffect, useState } from 'react'
import { ChevronDown, ChevronUp, Database } from 'lucide-react'

import { getStatus, type StatusResponse } from '../../api/fuelFinderApi'

function formatStatusTimestamp(timestamp: string | null): string {
  if (!timestamp) {
    return 'Not available'
  }

  return new Intl.DateTimeFormat('en-GB', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(timestamp))
}

export function StatusPanel({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const [status, setStatus] = useState<StatusResponse | null>(null)
  const [isOnline, setIsOnline] = useState(false)

  useEffect(() => {
    const loadStatus = async () => {
      try {
        const apiStatus = await getStatus()

        setStatus(apiStatus)
        setIsOnline(
          apiStatus.backendStatus === 'online' &&
            apiStatus.databaseStatus === 'connected',
        )
      } catch {
        setStatus(null)
        setIsOnline(false)
      }
    }

    void loadStatus()
  }, [])

  return (
    <aside className="status-panel" data-collapsed={collapsed}>
      <button type="button" className="panel-summary" aria-label={isOnline ? 'Expand database status: online' : 'Expand database status: offline'} aria-expanded={!collapsed} aria-controls="database-details" onClick={onToggle}>
        <Database size={24} aria-hidden="true" />
        <span className={isOnline ? 'status-dot status-dot-online' : 'status-dot'} />
        <ChevronDown size={18} aria-hidden="true" />
      </button>
      <button type="button" className="panel-toggle" aria-label="Collapse database status" aria-expanded={!collapsed} aria-controls="database-details" onClick={onToggle}><ChevronUp size={18} aria-hidden="true" /></button>
      <dl id="database-details" className="panel-details">
        <div>
          <dt>Version</dt>
          <dd>{status?.version ?? 'unknown'}</dd>
        </div>

        <div>
          <dt>Database</dt>
          <dd>
            <span
              className={
                isOnline ? 'status-dot status-dot-online' : 'status-dot'
              }
              aria-label={isOnline ? 'Database is online' : 'Database is offline'}
            />
          </dd>
        </div>

        <div>
          <dt>Updated</dt>
          <dd>{formatStatusTimestamp(status?.lastPriceUpdate ?? null)}</dd>
        </div>
      </dl>
    </aside>
  )
}
