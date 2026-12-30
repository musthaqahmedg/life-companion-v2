import { useEffect, useState } from 'react'
import { api, setSessionExpiredHandler } from './api'
import AuthScreen from './components/AuthScreen'
import BetaPage from './components/BetaPage'
import Dashboard from './components/Dashboard'
import PrivacyPage from './components/PrivacyPage'
import ResetPasswordPage from './components/ResetPasswordPage'
import TermsPage from './components/TermsPage'
import UpdateBanner from './components/UpdateBanner'
import VerifyEmailPage from './components/VerifyEmailPage'

function Screen() {
  const [loggedIn, setLoggedIn] = useState(api.isLoggedIn())

  useEffect(() => {
    setSessionExpiredHandler(() => setLoggedIn(false))
  }, [])

  function logout() {
    api.logout()
    setLoggedIn(false)
  }

  if (window.location.pathname === '/beta') return <BetaPage />
  if (window.location.pathname === '/privacy') return <PrivacyPage />
  if (window.location.pathname === '/reset-password') return <ResetPasswordPage />
  if (window.location.pathname === '/terms') return <TermsPage />
  if (window.location.pathname === '/verify-email') return <VerifyEmailPage />

  return loggedIn
    ? <Dashboard onLogout={logout} />
    : <AuthScreen onAuthed={() => setLoggedIn(true)} />
}

// The update banner sits above every page, logged in or not.
function App() {
  return (
    <>
      <UpdateBanner />
      <Screen />
    </>
  )
}

export default App
