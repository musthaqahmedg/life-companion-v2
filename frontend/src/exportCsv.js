// One row per check-in, for spreadsheets. Quotes every cell so commas and line breaks in notes are safe.
export function entriesToCsv(entries) {
  const cols = ['date', 'mood_score', 'sleep_hours', 'exercise_minutes', 'notes']
  const cell = (v) => {
    let t = String(v ?? '')
    if (/^[=+\-@]/.test(t)) t = `'${t}` // stop spreadsheets treating notes as formulas
    return `"${t.replaceAll('"', '""')}"`
  }
  return [cols.join(','), ...entries.map((e) => cols.map((c) => cell(e[c])).join(','))].join('\r\n') + '\r\n'
}
