import { useEffect, useRef, useState } from 'react'
import { lastNDays, prettyDate } from '../mood'

// Three small charts that share one time axis: mood and sleep as lines, exercise as bars.
// Missing days leave a gap rather than drawing a line through them.

const H = 120
const PAD = { top: 12, right: 12, bottom: 22, left: 34 }

const METRICS = [
  { key: 'mood_score', label: 'Mood', unit: '/10', kind: 'line', color: 'var(--dusk)', max: () => 10, ticks: [1, 5, 10] },
  { key: 'sleep_hours', label: 'Sleep', unit: ' h', kind: 'line', color: 'var(--pine)', max: (vals) => Math.max(10, ...vals), ticks: (m) => [0, 4, 8].filter((t) => t <= m) },
  { key: 'exercise_minutes', label: 'Exercise', unit: ' min', kind: 'bar', color: 'var(--sunrise-deep)', max: (vals) => Math.max(60, Math.ceil(Math.max(0, ...vals) / 30) * 30), ticks: (m) => [0, 30, 60, 120].filter((t) => t <= m) },
]

function avg(vals) {
  return vals.length ? Math.round((vals.reduce((a, b) => a + b, 0) / vals.length) * 10) / 10 : null
}

function Chart({ metric, days, byDate, width: W }) {
  const values = days.map((d) => byDate[d]?.[metric.key] ?? null)
  const present = values.filter((v) => v !== null)
  const max = metric.max(present)
  const ticks = typeof metric.ticks === 'function' ? metric.ticks(max) : metric.ticks
  const min = metric.key === 'mood_score' ? 1 : 0

  const innerW = W - PAD.left - PAD.right
  const innerH = H - PAD.top - PAD.bottom
  const step = innerW / days.length
  const x = (i) => PAD.left + step * (i + 0.5)
  const y = (v) => PAD.top + innerH - ((v - min) / (max - min)) * innerH

  // Split the line wherever a day is missing.
  const segments = []
  let current = []
  values.forEach((v, i) => {
    if (v === null) {
      if (current.length) segments.push(current)
      current = []
    } else current.push([x(i), y(v)])
  })
  if (current.length) segments.push(current)

  const average = avg(present)
  const summary = present.length
    ? `${metric.label}: average ${average}${metric.unit} over ${present.length} logged days, lowest ${Math.min(...present)}, highest ${Math.max(...present)}.`
    : `${metric.label}: no data in this period.`

  const labelEvery = days.length > 45 ? (W < 480 ? 30 : 14) : (W < 480 ? 10 : 7)

  return (
    <figure className="chart">
      <figcaption>
        <span className="chart-label">{metric.label}</span>
        {average !== null && <span className="chart-avg">avg {average}{metric.unit}</span>}
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label={summary}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} className="grid" />
            <text x={PAD.left - 8} y={y(t)} className="tick" textAnchor="end" dominantBaseline="middle">{t}</text>
          </g>
        ))}

        {metric.kind === 'bar'
          ? values.map((v, i) => v ? (
              <rect key={days[i]} x={x(i) - step * 0.32} width={step * 0.64} y={y(v)} height={y(0) - y(v)} rx="1.5" fill={metric.color}>
                <title>{`${prettyDate(days[i])}: ${v}${metric.unit}`}</title>
              </rect>
            ) : null)
          : (
            <>
              {segments.map((pts, k) => (
                <polyline key={k} points={pts.map((p) => p.join(',')).join(' ')} fill="none" stroke={metric.color} strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
              ))}
              {values.map((v, i) => v !== null && (
                <circle key={days[i]} cx={x(i)} cy={y(v)} r={days.length > 45 ? 2 : 3} fill={metric.color}>
                  <title>{`${prettyDate(days[i])}: ${v}${metric.unit}`}</title>
                </circle>
              ))}
            </>
          )}

        {days.map((d, i) => (days.length - 1 - i) % labelEvery === 0 && (
          <text key={d} x={x(i)} y={H - 4} className="tick" textAnchor={i === days.length - 1 ? 'end' : 'middle'}>
            {prettyDate(d, { day: 'numeric', month: 'short' })}
          </text>
        ))}
      </svg>
    </figure>
  )
}

export default function Trends({ entries }) {
  const [range, setRange] = useState(30)
  const [width, setWidth] = useState(640)
  const boxRef = useRef(null)

  // Draw at the real pixel width so text and lines stay crisp on phones.
  useEffect(() => {
    const el = boxRef.current
    if (!el) return
    const ro = new ResizeObserver(([entry]) => setWidth(Math.max(260, Math.round(entry.contentRect.width))))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  const days = lastNDays(range)
  const byDate = Object.fromEntries(entries.map((e) => [e.date, e]))

  return (
    <section className="trends" aria-labelledby="trends-title">
      <div className="section-head">
        <h2 id="trends-title">Trends</h2>
        <div className="seg" role="group" aria-label="Time range">
          {[30, 90].map((n) => (
            <button key={n} type="button" aria-pressed={range === n} className={range === n ? 'is-active' : ''} onClick={() => setRange(n)}>
              {n} days
            </button>
          ))}
        </div>
      </div>
      <div className="charts" ref={boxRef}>
        {METRICS.map((m) => <Chart key={m.key} metric={m} days={days} byDate={byDate} width={width} />)}
      </div>
    </section>
  )
}
