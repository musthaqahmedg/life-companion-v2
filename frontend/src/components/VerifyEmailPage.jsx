import { useEffect, useRef, useState } from 'react'
import { api } from '../api'

// Opened from the link in the welcome email: /verify-email?token=...
// Confirms right away; using the link twice is harmless.
export default function VerifyEmailPage() {
  const token = new URLSearchParams(window.location.search).get('token') || ''
  const [state, setState] = useState(token ? 'working' : 'missing')
  const [error, setError] = useState('')
  const started = useRef(false)

  useEffect(() => {
    if (!token || started.current) return
    started.current = true
    api.verifyEmail(token)
      .then(() => setState('done'))
      .catch((err) => { setError(err.message); setState('failed') })
  }, [token])

  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="/">Life Companion</a>
      </header>
      <main className="reset">
        <section className="auth-panel" aria-labelledby="verify-title">
          <h2 id="verify-title">Confirm your email</h2>
          <div className="stack" role="status">
            {state === 'working' && <p className="muted">Confirming…</p>}
            {state === 'done' && <p className="ok">Email confirmed. Thank you!</p>}
            {state === 'failed' && <p className="error">{error}</p>}
            {state === 'missing' && <p className="error">This link is missing its code. Open the link from the email again.</p>}
            {state !== 'working' && <a className="primary as-button" href="/">Go to Life Companion</a>}
          </div>
        </section>
      </main>
    </div>
  )
}
