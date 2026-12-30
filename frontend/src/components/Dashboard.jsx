import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { localISODate } from '../mood'
import AccountPanel from './AccountPanel'
import AskPanel from './AskPanel'
import CheckInForm from './CheckInForm'
import ConnectClaude from './ConnectClaude'
import History from './History'
import InsightPanel from './InsightPanel'
import MoodRibbon from './MoodRibbon'
import Trends from './Trends'
import VerifyBanner from './VerifyBanner'
import WelcomeCard from './WelcomeCard'
import { useInstallPrompt } from '../useInstallPrompt'

function greeting() {
  const h = new Date().getHours()
  if (h < 5) return 'Still up'
  if (h < 12) return 'Good morning'
  if (h < 17) return 'Good afternoon'
  return 'Good evening'
}

export default function Dashboard({ onLogout }) {
  const { canInstall, install } = useInstallPrompt()
  const [entries, setEntries] = useState([])
  const [stats, setStats] = useState({ count: 0 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [date, setDate] = useState(localISODate())
  const [devOpen, setDevOpen] = useState(false)

  // The name the person chose in Account; otherwise their email's first part, without any "+tag".
  const [chosenName, setChosenName] = useState('')
  const name = chosenName || (api.email() || '').split('@')[0].split('+')[0]

  useEffect(() => {
    api.me().then((me) => setChosenName(me.name || '')).catch(() => {})
  }, [])

  const load = useCallback(async () => {
    try {
      const data = await api.entries()
      setError('')
      setEntries(data.entries)
      setStats(data.stats)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  async function save(entry) {
    await api.saveEntry(entry)
    await load()
  }

  async function remove(d) {
    await api.deleteEntry(d)
    await load()
  }

  function edit(d) {
    setDate(d)
    document.getElementById('checkin')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const existing = entries.find((e) => e.date === date)

  return (
    <div className="app">
      <header className="topbar">
        <p className="brand">Life Companion</p>
        <div className="topbar-actions">
          {canInstall && <button type="button" className="secondary small" onClick={install}>Install app</button>}
          <button type="button" className="link" onClick={onLogout}>Log out</button>
        </div>
      </header>

      <main className="dash">
        <h1 className="hello">{greeting()}{name ? `, ${name}` : ''}.</h1>

        <VerifyBanner />

        {!loading && !error && !stats.count && <WelcomeCard email={api.email()} />}

        {error && <p className="error" role="alert">{error} <button className="link" onClick={load}>Try again</button></p>}

        <div className="dash-top">
          <section id="checkin" aria-label="Daily check-in">
            {loading
              ? <div className="checkin"><p className="muted">Loading your check-ins…</p></div>
              : <CheckInForm key={date} date={date} setDate={setDate} existing={existing} onSave={save} />}
          </section>
          <InsightPanel entryCount={stats.count || 0} />
        </div>

        <section className="trend" aria-labelledby="trend-title">
          <div className="section-head">
            <h2 id="trend-title">Last four weeks</h2>
            <p className="muted">Tap a day to open it.</p>
          </div>
          {loading ? <p className="muted">Loading…</p> : <MoodRibbon entries={entries} onPick={edit} selected={date} />}

          {stats.count > 0 && (
            <dl className="figures">
              <div><dt>Average mood</dt><dd>{stats.avg_mood}<small>/10</small></dd></div>
              <div><dt>Average sleep</dt><dd>{stats.avg_sleep}<small> h</small></dd></div>
              <div><dt>Exercise logged</dt><dd>{stats.total_exercise}<small> min</small></dd></div>
              <div><dt>Check-ins</dt><dd>{stats.count}</dd></div>
            </dl>
          )}
        </section>

        {!loading && stats.count > 0 && <Trends entries={entries} />}

        <AskPanel entryCount={stats.count || 0} />

        <section className="past" aria-labelledby="past-title">
          <h2 id="past-title">Past check-ins</h2>
          {!loading && <History entries={entries} onEdit={edit} onDelete={remove} />}
        </section>

        <AccountPanel onDeleted={onLogout} name={chosenName} onNameSaved={setChosenName} />

        {/* Connecting Claude needs a personal token, so it only suits technical users for now.
            Kept out of the way, and only loaded when opened. */}
        <details className="dev-tools" onToggle={(e) => setDevOpen(e.currentTarget.open)}>
          <summary>Developer tools: connect Claude to your journal</summary>
          {devOpen && <ConnectClaude />}
        </details>

        <footer className="site-foot">
          <a href="/privacy">Privacy policy</a>
          <a href="/terms">Terms of use</a>
          <a href="/beta">Android beta</a>
          <span className="muted">Life Companion by MAG Infosystems</span>
          <p className="muted crisis-line">
            Not medical advice. If you're struggling, in India call Tele-MANAS on 14416 (free, 24/7), or your local emergency number.
          </p>
        </footer>
      </main>
    </div>
  )
}
