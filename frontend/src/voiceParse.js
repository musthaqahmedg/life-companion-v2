// Turns a spoken check-in into form values, e.g.
//   "Slept six and a half hours, walked 20 minutes, feeling good, maybe a 7"
//   → { sleep_hours: 6.5, exercise_minutes: 20, mood_score: 7 }
// Anything it can't find is left out, so the person fills it in by hand.

const NUMBER_WORDS = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
  eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17,
  eighteen: 18, nineteen: 19, twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, ninety: 90,
}

const MOOD_WORDS = [
  [/\b(best day|amazing|fantastic|incredible)\b/, 9],
  [/\b(great|excellent|really good)\b/, 8],
  [/\b(good|happy|nice)\b/, 7],
  [/\b(fine|alright|all right|not bad)\b/, 6],
  [/\b(okay|ok|average|so so|meh)\b/, 5],
  [/\b(tired|stressed|low energy)\b/, 4],
  [/\b(bad|sad|down|low)\b/, 3],
  [/\b(terrible|awful|horrible|worst)\b/, 1],
]

const EXERCISE = '(?:walk(?:ed|ing)?|run|ran|running|jog(?:ged|ging)?|exercis(?:e|ed|ing)|work(?:ed)? ?out|gym|yoga|cycl(?:e|ed|ing)|swim(?:ming)?|swam|play(?:ed)?|train(?:ed|ing)?|cricket|football)'

function normalise(text) {
  let s = ` ${text.toLowerCase().replace(/[,.!?;:]/g, ' ')} `
  // "twenty five" → "25"
  s = s.replace(/\b(twenty|thirty|forty|fifty|sixty|ninety)[ -](one|two|three|four|five|six|seven|eight|nine)\b/g,
    (_, tens, ones) => String(NUMBER_WORDS[tens] + NUMBER_WORDS[ones]))
  s = s.replace(/\b[a-z]+\b/g, (w) => (w in NUMBER_WORDS ? String(NUMBER_WORDS[w]) : w))
  s = s.replace(/\bhalf an hour\b/g, '30 minutes')
  s = s.replace(/\ban hour and a half\b/g, '90 minutes')
  s = s.replace(/\b(an|one) hour\b/g, '1 hours')
  s = s.replace(/\b(\d+) and a half\b/g, (_, n) => `${n}.5`)
  return s.replace(/\s+/g, ' ')
}

function clamp(n, lo, hi) {
  return Math.min(hi, Math.max(lo, n))
}

export function parseCheckIn(text) {
  const s = normalise(text)
  const out = {}

  // Sleep: "slept 7 hours", "7 hours of sleep", "sleep was 6.5 hours"
  const sleep =
    s.match(/\b(?:slept|sleep|sleeping|slept for)\b[^\d]{0,20}?(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b/) ||
    s.match(/\b(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)\s*(?:of\s+)?sleep/)
  if (sleep) out.sleep_hours = clamp(Number(sleep[1]), 0, 24)

  // Exercise: "walked 20 minutes", "30 minutes of yoga", "1 hours at the gym"
  const exMinutes =
    s.match(new RegExp(`\\b${EXERCISE}\\b[^\\d]{0,25}?(\\d+)\\s*(?:minutes?|mins?)\\b`)) ||
    s.match(new RegExp(`\\b(\\d+)\\s*(?:minutes?|mins?)\\s*(?:of\\s+|at\\s+the\\s+)?${EXERCISE}`))
  const exHours =
    s.match(new RegExp(`\\b${EXERCISE}\\b[^\\d]{0,25}?(\\d+(?:\\.\\d+)?)\\s*(?:hours?|hrs?)\\b`)) ||
    s.match(new RegExp(`\\b(\\d+(?:\\.\\d+)?)\\s*(?:hours?|hrs?)\\s*(?:of\\s+|at\\s+the\\s+)?${EXERCISE}`))
  if (exMinutes) out.exercise_minutes = clamp(Number(exMinutes[1]), 0, 1440)
  else if (exHours) out.exercise_minutes = clamp(Math.round(Number(exHours[1]) * 60), 0, 1440)
  else if (/\b(no exercise|didn'?t exercise|did not exercise|no workout|rest day)\b/.test(s)) out.exercise_minutes = 0

  // Mood: "mood 7", "7 out of 10", "a 7", "feeling great"
  const mood =
    s.match(/\bmood\b[^\d]{0,15}?(\d{1,2})\b/) ||
    s.match(/\b(\d{1,2})\s*(?:out of|\/)\s*10\b/) ||
    s.match(/\b(?:maybe|about|around|probably|like)\s+(?:a\s+)?(\d{1,2})\b(?!\s*(?:hours?|hrs?|minutes?|mins?))/) ||
    s.match(/\b(?:feel(?:ing)?|felt|i'?m|i am)\s+(?:a\s+)?(\d{1,2})\b(?!\s*(?:hours?|hrs?|minutes?|mins?))/)
  if (mood && Number(mood[1]) >= 1 && Number(mood[1]) <= 10) {
    out.mood_score = Number(mood[1])
  } else {
    const hit = MOOD_WORDS.find(([re]) => re.test(s))
    if (hit) out.mood_score = hit[1]
  }

  return out
}
