import { useEffect, useState, type ReactNode } from 'react'

import type { PageName } from '../../types/page'
import { CredentialsCard } from './CredentialsCard'
import { Header } from './Header'
import { Navigation } from './Navigation'
import { PageContainer } from './PageContainer'
import { StatusPanel } from './StatusPanel'

type AppLayoutProps = {
  activePage: PageName | null
  onPageChange: (page: PageName) => void
  pageHref: (page: PageName) => string
  children: ReactNode
}

export function AppLayout({
  activePage,
  onPageChange,
  pageHref,
  children,
}: AppLayoutProps) {
  const [collapsed, setCollapsed] = useState(() => {
    const compact = window.matchMedia('(max-width: 1100px) and (max-height: 700px)').matches
    return { status: compact, account: compact }
  })
  useEffect(() => {
    const shortScreen = window.matchMedia('(max-width: 1100px) and (max-height: 700px)')
    const handleResize = () => {
      if (shortScreen.matches) setCollapsed({ status: true, account: true })
    }
    shortScreen.addEventListener('change', handleResize)
    return () => shortScreen.removeEventListener('change', handleResize)
  }, [])
  const togglePanel = (panel: keyof typeof collapsed) => {
    setCollapsed((current) => ({ ...current, [panel]: !current[panel] }))
  }
  return (
    <div className="app-shell">
      <div className="top-row">
        <Header />
        <CredentialsCard collapsed={collapsed.account} onToggle={() => togglePanel('account')} />
        <StatusPanel collapsed={collapsed.status} onToggle={() => togglePanel('status')} />
      </div>

      <Navigation activePage={activePage} onPageChange={onPageChange} pageHref={pageHref} />

      <PageContainer key={activePage ?? 'not-found'}>{children}</PageContainer>
    </div>
  )
}
