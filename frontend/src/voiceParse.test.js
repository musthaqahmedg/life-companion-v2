// Run with: npm test   (uses Node's built-in test runner, no extra packages)
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { parseCheckIn } from './voiceParse.js'

const cases = [
  ['Slept six and a half hours, walked 20 minutes, feeling good, maybe a 7', { sleep_hours: 6.5, exercise_minutes: 20, mood_score: 7 }],
  ['I slept 8 hours and did 30 minutes of yoga. Mood 9', { sleep_hours: 8, exercise_minutes: 30, mood_score: 9 }],
  ['5 hours of sleep, no exercise, feeling tired', { sleep_hours: 5, exercise_minutes: 0, mood_score: 4 }],
  ['went to the gym for an hour, slept seven hours, 8 out of 10', { sleep_hours: 7, exercise_minutes: 60, mood_score: 8 }],
  ['Ran for half an hour. Slept 7. Great day', { exercise_minutes: 30, mood_score: 8 }],
  ['played cricket for an hour and a half, slept around six hours, felt okay', { sleep_hours: 6, exercise_minutes: 90, mood_score: 5 }],
  ['Pretty awful day honestly', { mood_score: 1 }],
  ['slept twenty five hours', { sleep_hours: 24 }],
  ['nothing useful here', {}],
]

for (const [spoken, expected] of cases) {
  test(spoken, () => {
    assert.deepEqual(parseCheckIn(spoken), expected)
  })
}

test('the mood number is not confused with hours or minutes', () => {
  assert.equal(parseCheckIn('feeling 6 hours of sleep').mood_score, undefined)
})
