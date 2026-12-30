import { useEffect, useState } from 'react'
import { api } from '../api'
import { entriesToCsv } from '../exportCsv'

// The daily reminder job runs at 14:30 UTC (backend/vercel.json). Show that in the person's own time.
const REMINDER_TIME = new Date(Date.UTC(2026, 0, 1, 14, 30)).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
const browserTimezone = () => Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'

// Save a file from the browser, e.g. the data export.
function saveFile(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}


// Account details, today's AI usage, daily reminders, and permanent account deletion.
export default function AccountPanel({ onDeleted, name = '', onNameSaved = () => {} }) {
  const [nameDraft, setNameDraft] = useState(null) // null = not editing, shows the saved name
  const [nameMsg, setNameMsg] = useState('')
  const [usage, setUsage] = useState(null)
  const [reminders, setReminders] = useState(null)
  const [reminderMsg, setReminderMsg] = useState('')
  const [weekly, setWeekly] = useState(null)
  const [weeklyMsg, setWeeklyMsg] = useState('')
  const [open, setOpen] = useState(false)
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [exportMsg, setExportMsg] = useState('')

  useEffect(() => {
    api.me().then((me) => {
      setUsage(me.ai_usage)
      setReminders(me.reminders)
      setWeekly(Boolean(me.weekly_summary))
    }).catch(() => {})
  }, [])

  async function toggleReminders(e) {
    const enabled = e.target.checked
    setReminderMsg('')
    try {
      const res = await api.setReminders(enabled, browserTimezone())
      setReminders(res.reminders)
      setReminderMsg(enabled ? 'Reminders on.' : 'Reminders off.')
    } catch (err) {
      setReminderMsg(err.message)
    }
  }

  async function toggleWeekly(e) {
    const enabled = e.target.checked
    setWeeklyMsg('')
    try {
      const res = await api.setWeeklySummary(enabled)
      setWeekly(res.weekly_summary)
      setWeeklyMsg(enabled ? 'Weekly summary on. It arrives on Mondays.' : 'Weekly summary off.')
    } catch (err) {
      setWeeklyMsg(err.message)
    }
  }

  async function saveName(e) {
    e.preventDefault()
    setNameMsg('')
    try {
      const res = await api.setName(nameDraft ?? name)
      onNameSaved(res.name)
      setNameDraft(null)
      setNameMsg(res.name ? 'Saved.' : 'Name removed.')
    } catch (err) {
      setNameMsg(err.message)
    }
  }

  async function download(kind) {
    setExportMsg('')
    try {
      const data = await api.exportData()
      const day = new Date().toISOString().slice(0, 10)
      if (kind === 'csv') saveFile(`life-companion-checkins-${day}.csv`, entriesToCsv(data.entries), 'text/csv')
      else saveFile(`life-companion-data-${day}.json`, JSON.stringify(data, null, 2), 'application/json')
      setExportMsg(`Downloaded ${data.entry_count} check-in${data.entry_count === 1 ? '' : 's'}.`)
    } catch (err) {
      setExportMsg(err.message)
    }
  }

  async function remove(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.deleteAccount(password)
      onDeleted()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <section className="account" aria-labelledby="account-title">
      <h2 id="account-title">Account</h2>
      <dl className="account-facts">
        <div><dt>Signed in as</dt><dd>{api.email()}</dd></div>
        {usage && <div><dt>AI answers today</dt><dd>{usage.used} of {usage.limit}</dd></div>}
      </dl>

      <form className="name-form" onSubmit={saveName}>
        <label className="field">
          <span>What should we call you?</span>
          <input type="text" maxLength={40} autoComplete="given-name" placeholder="Your first name"
            value={nameDraft ?? name} onChange={(e) => setNameDraft(e.target.value)} />
        </label>
        <button type="submit" className="secondary small" disabled={nameDraft === null || nameDraft === name}>Save</button>
        {nameMsg && <p className="fine" role="status">{nameMsg}</p>}
      </form>

      {reminders && (
        <div className="reminder-row">
          <label className="switch">
            <input type="checkbox" checked={reminders.enabled} onChange={toggleReminders} />
            <span>Email me a reminder around {REMINDER_TIME} if I haven't checked in that day</span>
          </label>
          {reminderMsg && <p className="fine" role="status">{reminderMsg}</p>}
        </div>
      )}

      {weekly !== null && (
        <div className="reminder-row">
          <label className="switch">
            <input type="checkbox" checked={weekly} onChange={toggleWeekly} />
            <span>Email me a short summary of my week every Monday</span>
          </label>
          {weeklyMsg && <p className="fine" role="status">{weeklyMsg}</p>}
        </div>
      )}

      <div className="export-row">
        <p className="fine">Download a copy of everything you've written here.</p>
        <div className="row">
          <button type="button" className="secondary small" onClick={() => download('csv')}>Check-ins (spreadsheet)</button>
          <button type="button" className="secondary small" onClick={() => download('json')}>All my data (JSON)</button>
        </div>
        {exportMsg && <p className="fine" role="status">{exportMsg}</p>}
      </div>

      {!open ? (
        <button type="button" className="link danger" onClick={() => setOpen(true)}>Delete my account</button>
      ) : (
        <form className="danger-zone" onSubmit={remove}>
          <p>
            This permanently deletes your account, all your check-ins, reminder settings and any Claude connection tokens.
            It can't be undone.
          </p>
          <label className="field">
            <span>Type your password to confirm</span>
            <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          {error && <p className="error" role="alert">{error}</p>}
          <div className="row">
            <button type="submit" className="primary danger-btn" disabled={busy || !password}>
              {busy ? 'Deleting…' : 'Delete my account'}
            </button>
            <button type="button" className="link" onClick={() => { setOpen(false); setPassword(''); setError('') }}>Keep my account</button>
          </div>
        </form>
      )}
    </section>
  )
}
