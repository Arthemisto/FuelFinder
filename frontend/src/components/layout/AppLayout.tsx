import type { ReactNode } from 'react'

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
  return (
    <div className="app-shell">
      <div className="top-row">
        <Header />
        <CredentialsCard />
        <StatusPanel />
      </div>

      <Navigation activePage={activePage} onPageChange={onPageChange} pageHref={pageHref} />

      <PageContainer>{children}</PageContainer>
    </div>
  )
}
