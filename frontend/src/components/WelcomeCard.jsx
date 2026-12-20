import { useState } from 'react'

// Shown on the dashboard only until the first check-in is saved (or the person hides it).
// Remembered per browser and per account; storage can be unavailable, so every access is guarded.
const keyFor = (email) => `lc-welcome-hidden:${email || 'anon'}`

function isHidden(email) {
  try { return localStorage.getItem(keyFor(email)) === '1' } catch { return false }
}

export default function WelcomeCard({ email }) {
  const [hidden, setHidden] = useState(() => isHidden(email))
  if (hidden) return null

  function hide() {
    try { localStorage.setItem(keyFor(email), '1') } catch { /* fine: hidden for this visit only */ }
    setHidden(true)
  }

  function start() {
    const target = document.getElementById('checkin')
    target?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    target?.querySelector('button, input, textarea')?.focus({ preventScroll: true })
  }

  return (
    <section className="welcome" aria-labelledby="welcome-title">
      <div className="welcome-head">
        <h2 id="welcome-title">Welcome to Life Companion</h2>
        <p className="muted">A one-minute daily check-in that helps you see what shapes your days.</p>
      </div>

      <ol className="welcome-steps">
        <li>
          <strong>Check in once a day.</strong>
          <span>Pick your mood, add your sleep and movement. In most browsers you can just say it instead of typing.</span>
        </li>
        <li>
          <strong>Watch the patterns appear.</strong>
          <span>After a few days, your four-week ribbon and charts show how sleep and exercise line up with mood.</span>
        </li>
        <li>
          <strong>Get a gentle reflection.</strong>
          <span>The AI reads only your own check-ins and suggests one small thing to try. You can ask it questions too.</span>
        </li>
      </ol>

      <p className="welcome-private">🔒 Your journal is private. Only you can see it, and you can delete everything anytime.</p>

      <div className="row">
        <button type="button" className="primary" onClick={start}>Start today's check-in</button>
        <button type="button" className="link" onClick={hide}>Hide this</button>
      </div>
    </section>
  )
}
