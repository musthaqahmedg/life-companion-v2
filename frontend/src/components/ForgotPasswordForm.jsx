import { useState } from 'react'
import { api } from '../api'

export default function ForgotPasswordForm({ initialEmail = '', onBack }) {
  const [email, setEmail] = useState(initialEmail)
  const [sent, setSent] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const res = await api.forgotPassword(email)
      setSent(res.message)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="stack">
      <h2 id="forgot-title">Reset your password</h2>
      {sent ? (
        <>
          <p className="ok" role="status">{sent}</p>
          <p className="muted">The link works once, for 30 minutes. Check your spam folder if you don't see it.</p>
        </>
      ) : (
        <form onSubmit={submit} className="stack">
          <p className="muted">Enter your account's email and we'll send you a link to choose a new password.</p>
          <label className="field">
            <span>Email</span>
            <input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          {error && <p className="error" role="alert">{error}</p>}
          <button className="primary" type="submit" disabled={busy}>{busy ? 'Sending…' : 'Send reset link'}</button>
        </form>
      )}
      <button type="button" className="link back-link" onClick={onBack}>Back to log in</button>
    </div>
  )
}
