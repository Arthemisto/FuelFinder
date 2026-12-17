import { useEffect, useState } from 'react'
import { ChevronDown, ChevronUp, User } from 'lucide-react'

import { getCurrentUser, googleLoginUrl, logout, type AuthUser } from '../../api/fuelFinderApi'

export function CredentialsCard({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [loading, setLoading] = useState(true)
  const [accountCheck, setAccountCheck] = useState(0)
  const [error, setError] = useState<string | null>(() =>
    new URLSearchParams(window.location.search).has('auth_error')
      ? 'Google sign-in failed or was cancelled. Please try again.' : null,
  )

  useEffect(() => {
    let active = true
    getCurrentUser()
      .then((current) => { if (active) setUser(current) })
      .catch((reason) => { if (active) setError(reason instanceof Error ? reason.message : 'Sign-in is unavailable. You can still search stations.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [accountCheck])

  const retryAccount = () => {
    setError(null)
    setLoading(true)
    setAccountCheck((value) => value + 1)
  }

  const handleLogout = async () => {
    setLoading(true)
    setError(null)
    try {
      await logout()
      window.location.replace(window.location.pathname)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to sign out.')
      setLoading(false)
    }
  }

  return (
    <section className="credentials-card" aria-label="Account" data-collapsed={collapsed}>
      <button type="button" className="panel-summary" aria-expanded={!collapsed} aria-controls="account-details" onClick={onToggle}>
        <User size={23} aria-hidden="true" />
        <span>{user?.name ?? 'Guest'}</span>
        <ChevronDown size={18} aria-hidden="true" />
      </button>
      <button type="button" className="panel-toggle" aria-label="Collapse account" aria-expanded={!collapsed} aria-controls="account-details" onClick={onToggle}><ChevronUp size={18} aria-hidden="true" /></button>
      <div id="account-details" className="account-details">
      <div className="credentials-icon">
        <User aria-hidden="true" size={28} strokeWidth={2.4} />
      </div>

      <div className="credentials-text account-text">
        <span>{user ? 'Signed in' : 'Guest'}</span>
        {user && <strong>{user.name}</strong>}
        {user && <span>{user.email}</span>}
        {loading ? <span role="status">Checking account...</span> : user ? (
          <button type="button" className="account-action" onClick={() => void handleLogout()}>Sign out</button>
        ) : (
          <a className="account-action" href={googleLoginUrl}>Sign in with Google</a>
        )}
        {error && <span role="alert">{error}</span>}
        {error && !loading && !user && <button type="button" className="account-action" onClick={retryAccount}>Retry account check</button>}
        <span>Developed by Arthemisto · st89273</span>
      </div>
      </div>
    </section>
  )
}
