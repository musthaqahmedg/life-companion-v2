import { useEffect, useRef, useState } from 'react'
import { api } from '../api'

const SUGGESTIONS = [
  'Does sleep affect my mood?',
  'How was this week compared to last week?',
  'What do my best days have in common?',
  'Does exercise help me the next day?',
]

const TOOL_LABELS = {
  get_checkins: 'read check-ins',
  summarize_period: 'summarised a period',
  compare_by_threshold: 'compared days',
  correlate: 'checked a correlation',
  search_notes: 'searched notes',
}

function stepsLabel(steps) {
  const names = [...new Set(steps.map((s) => TOOL_LABELS[s.tool] || s.tool))]
  return names.join(', ')
}

export default function AskPanel({ entryCount }) {
  const [turns, setTurns] = useState([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const logRef = useRef(null)

  useEffect(() => {
    const el = logRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [turns, busy])

  async function ask(text) {
    const q = text.trim()
    if (q.length < 2 || busy) return
    setBusy(true)
    setError('')
    setQuestion('')
    const history = turns.slice(-10).map(({ role, content }) => ({ role, content }))
    setTurns((t) => [...t, { role: 'user', content: q }])
    try {
      const res = await api.ask(q, history)
      setTurns((t) => [...t, { role: 'assistant', content: res.answer, steps: res.steps, source: res.source, note: res.note }])
    } catch (err) {
      setTurns((t) => t.slice(0, -1))
      setQuestion(q)
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function submit(e) {
    e.preventDefault()
    ask(question)
  }

  return (
    <section className="ask" aria-labelledby="ask-title">
      <div className="section-head">
        <h2 id="ask-title">Ask about your check-ins</h2>
        {turns.length > 0 && (
          <button type="button" className="link" onClick={() => { setTurns([]); setError('') }} disabled={busy}>
            New conversation
          </button>
        )}
      </div>

      {turns.length === 0 && (
        <div className="ask-intro">
          <p className="muted">
            {entryCount >= 7
              ? 'Ask a question in your own words. The AI looks through your check-ins to answer.'
              : 'Ask a question in your own words. Answers get more reliable after a week or so of check-ins.'}
          </p>
          <div className="chips">
            {SUGGESTIONS.map((s) => (
              <button key={s} type="button" className="chip" onClick={() => ask(s)} disabled={busy}>{s}</button>
            ))}
          </div>
        </div>
      )}

      {turns.length > 0 && (
        <ol className="ask-log" ref={logRef} aria-live="polite">
          {turns.map((t, i) => (
            <li key={i} className={`turn turn-${t.role}`}>
              <span className="visually-hidden">{t.role === 'user' ? 'You asked:' : 'Answer:'}</span>
              <p>{t.content}</p>
              {t.role === 'assistant' && (
                <p className="fine">
                  {t.source === 'claude' || t.source === 'groq'
                    ? (t.steps?.length ? `AI ${stepsLabel(t.steps)}.` : 'Answered by AI.')
                    : t.note || 'Built-in answer.'}
                </p>
              )}
            </li>
          ))}
          {busy && <li className="turn turn-assistant"><p className="thinking">Looking through your check-ins…</p></li>}
        </ol>
      )}

      <form className="ask-form" onSubmit={submit}>
        <label className="visually-hidden" htmlFor="ask-input">Your question</label>
        <input
          id="ask-input"
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. When did I last feel really good?"
          maxLength={500}
          autoComplete="off"
          disabled={busy}
        />
        <button className="primary" type="submit" disabled={busy || question.trim().length < 2}>Ask</button>
      </form>

      {error && <p className="error" role="alert">{error}</p>}
      <p className="fine">Answers come from your own data only. Not medical advice.</p>
    </section>
  )
}
