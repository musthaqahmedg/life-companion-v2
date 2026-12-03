import { useEffect, useState } from 'react'
import { api, setSessionExpiredHandler } from './api'
import AuthScreen from './components/AuthScreen'
import Dashboard from './components/Dashboard'
import PrivacyPage from './components/PrivacyPage'

function App() {
  const [loggedIn, setLoggedIn] = useState(api.isLoggedIn())

  useEffect(() => {
    setSessionExpiredHandler(() => setLoggedIn(false))
  }, [])

  function logout() {
    api.logout()
    setLoggedIn(false)
  }

  if (window.location.pathname === '/privacy') return <PrivacyPage />

  return loggedIn
    ? <Dashboard onLogout={logout} />
    : <AuthScreen onAuthed={() => setLoggedIn(true)} />
}

export default App
