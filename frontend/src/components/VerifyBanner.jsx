import { useEffect, useState } from 'react'
import { api } from '../api'

// Shown on the dashboard until the account's email is confirmed (new accounts only).
export default function VerifyBanner() {
  const [unverified, setUnverified] = useState(false)
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.me().then((me) => setUnverified(me.email_verified === false)).catch(() => {})
  }, [])

  if (!unverified) return null

  async function resend() {
    setBusy(true)
    setMsg('')
    try {
      const res = await api.resendVerification()
      setMsg(res.message)
    } catch (err) {
      setMsg(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="verify-banner" aria-label="Confirm your email">
      <p>
        <strong>Please confirm your email.</strong> We sent a link to {api.email()}. Until then, we can't send you reminders.
      </p>
      <div className="row">
        <button type="button" className="secondary small" onClick={resend} disabled={busy}>
          {busy ? 'Sending…' : 'Resend email'}
        </button>
        {msg && <span className="fine" role="status">{msg}</span>}
      </div>
    </section>
  )
}
