import { useCallback, useEffect, useState } from 'react'
import { api, API_URL } from '../api'

function when(iso) {
  if (!iso) return 'never'
  const d = new Date(iso)
  return d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

function CopyBlock({ label, text }) {
  const [copied, setCopied] = useState(false)
  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      setCopied(false)
    }
  }
  return (
    <div className="copy">
      <div className="copy-head">
        <span>{label}</span>
        <button type="button" className="link" onClick={copy}>{copied ? 'Copied' : 'Copy'}</button>
      </div>
      <pre><code>{text}</code></pre>
    </div>
  )
}

export default function ConnectClaude() {
  const [tokens, setTokens] = useState([])
  const [name, setName] = useState('Claude Code')
  const [fresh, setFresh] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const mcpUrl = `${API_URL.replace(/\/$/, '')}/mcp`

  const load = useCallback(async () => {
    try {
      setTokens((await api.mcpTokens()).tokens)
    } catch (err) {
      setError(err.message)
    }
  }, [])

  useEffect(() => { load() }, [load])

  async function create(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      setFresh(await api.createMcpToken(name.trim() || 'Claude'))
      await load()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function revoke(t) {
    if (!window.confirm(`Revoke "${t.name}"? Anything using it will lose access.`)) return
    setError('')
    try {
      await api.revokeMcpToken(t.id)
      if (fresh?.id === t.id) setFresh(null)
      await load()
    } catch (err) {
      setError(err.message)
    }
  }

  const token = fresh?.token || 'lc_YOUR_TOKEN'

  return (
    <section className="connect" aria-labelledby="connect-title">
      <div className="section-head">
        <h2 id="connect-title">Connect Claude</h2>
      </div>
      <p className="muted">
        Let Claude read your check-ins from outside this app, for example in Claude Code. It uses MCP and
        can only read: it can't change or delete anything. Each connection gets its own token you can revoke.
      </p>

      {fresh && (
        <div className="fresh" role="status">
          <p><strong>Your new token.</strong> Copy it now: it won't be shown again.</p>
          <CopyBlock label="Token" text={fresh.token} />
        </div>
      )}

      <CopyBlock
        label="Claude Code: run in a terminal"
        text={`claude mcp add --transport http life-companion ${mcpUrl} \\\n  --header "Authorization: Bearer ${token}"`}
      />
      <CopyBlock
        label="Other MCP clients (Streamable HTTP)"
        text={JSON.stringify({ url: mcpUrl, headers: { Authorization: `Bearer ${token}` } }, null, 2)}
      />

      <form className="ask-form" onSubmit={create}>
        <label className="visually-hidden" htmlFor="token-name">Token name</label>
        <input id="token-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={60}
          placeholder="Name, e.g. Work laptop" />
        <button className="secondary" type="submit" disabled={busy}>Create token</button>
      </form>

      {error && <p className="error" role="alert">{error}</p>}

      {tokens.length > 0 && (
        <ul className="tokens">
          {tokens.map((t) => (
            <li key={t.id}>
              <div>
                <strong>{t.name}</strong> <span className="muted">…{t.hint}</span>
                <div className="fine">Created {when(t.created_at)} · last used {when(t.last_used_at)}</div>
              </div>
              <button type="button" className="link danger" onClick={() => revoke(t)}>Revoke</button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
