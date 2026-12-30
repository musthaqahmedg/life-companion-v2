import assert from 'node:assert/strict'
import { test } from 'node:test'
import { entriesToCsv } from './exportCsv.js'

test('one header row and one row per check-in', () => {
  const csv = entriesToCsv([{ date: '2026-12-01', mood_score: 7, sleep_hours: 7.5, exercise_minutes: 20, notes: 'ok' }])
  assert.equal(csv, 'date,mood_score,sleep_hours,exercise_minutes,notes\r\n"2026-12-01","7","7.5","20","ok"\r\n')
})

test('commas, quotes and line breaks in notes stay in one cell', () => {
  const csv = entriesToCsv([{ date: '2026-12-01', mood_score: 5, sleep_hours: 6, notes: 'tired, "meh"\nlate night' }])
  assert.ok(csv.includes('"tired, ""meh""\nlate night"'))
  assert.ok(csv.includes('""')) // missing exercise_minutes becomes an empty cell
})

test('notes that look like formulas are made safe', () => {
  const csv = entriesToCsv([{ date: '2026-12-01', mood_score: 5, sleep_hours: 6, notes: '=HYPERLINK("x")' }])
  assert.ok(csv.includes(`"'=HYPERLINK(""x"")"`))
})
