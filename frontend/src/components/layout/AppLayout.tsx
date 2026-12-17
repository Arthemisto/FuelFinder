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
    return { status: compact, account: compact, navigation: compact }
  })
  const compact = collapsed.status && collapsed.account && collapsed.navigation
  useEffect(() => {
    const shortScreen = window.matchMedia('(max-width: 1100px) and (max-height: 700px)')
    const handleResize = () => {
      if (shortScreen.matches) setCollapsed({ status: true, account: true, navigation: true })
    }
    shortScreen.addEventListener('change', handleResize)
    return () => shortScreen.removeEventListener('change', handleResize)
  }, [])
  const togglePanel = (panel: keyof typeof collapsed) => {
    setCollapsed((current) => ({ ...current, [panel]: !current[panel] }))
  }
  return (
    <div className="app-shell" data-compact={compact}>
      <div className="top-row">
        <Header compact={compact} onToggleCompact={() => {
          setCollapsed({ status: !compact, account: !compact, navigation: !compact })
        }} />
        <CredentialsCard collapsed={collapsed.account} onToggle={() => togglePanel('account')} />
        <StatusPanel collapsed={collapsed.status} onToggle={() => togglePanel('status')} />
      </div>

      <Navigation activePage={activePage} onPageChange={onPageChange} pageHref={pageHref} collapsed={collapsed.navigation} onToggle={() => togglePanel('navigation')} />

      <PageContainer key={activePage ?? 'not-found'}>{children}</PageContainer>
    </div>
  )
}
