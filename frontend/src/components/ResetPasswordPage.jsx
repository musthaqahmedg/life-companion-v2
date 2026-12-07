import { useState } from 'react'
import { api } from '../api'

// Opened from the link in the reset email: /reset-password?token=...
export default function ResetPasswordPage() {
  const token = new URLSearchParams(window.location.search).get('token') || ''
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    if (password !== confirm) {
      setError("The two passwords don't match.")
      return
    }
    setBusy(true)
    setError('')
    try {
      await api.resetPassword(token, password)
      api.logout() // drop any old session on this device
      setDone(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="/">Life Companion</a>
      </header>
      <main className="reset">
        <section className="auth-panel" aria-labelledby="reset-title">
          <h2 id="reset-title">Choose a new password</h2>
          {done ? (
            <div className="stack">
              <p className="ok" role="status">Password changed. You can log in now.</p>
              <a className="primary as-button" href="/">Go to log in</a>
            </div>
          ) : !token ? (
            <p className="error">This link is missing its code. Open the link from the email again, or ask for a new one.</p>
          ) : (
            <form onSubmit={submit} className="stack">
              <label className="field">
                <span>New password</span>
                <input type="password" autoComplete="new-password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
                <small>At least 8 characters.</small>
              </label>
              <label className="field">
                <span>Type it again</span>
                <input type="password" autoComplete="new-password" required minLength={8} value={confirm} onChange={(e) => setConfirm(e.target.value)} />
              </label>
              {error && <p className="error" role="alert">{error}</p>}
              <button className="primary" type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save new password'}</button>
            </form>
          )}
        </section>
      </main>
    </div>
  )
}
