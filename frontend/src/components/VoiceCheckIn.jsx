import { useRef, useState } from 'react'
import { parseCheckIn } from '../voiceParse'

// Speech-to-text built into the browser (Chrome, Edge, Safari). Free, no API key.
const Recognition = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition)

function summary(found) {
  const parts = []
  if (found.mood_score) parts.push(`mood ${found.mood_score}`)
  if (found.sleep_hours !== undefined) parts.push(`${found.sleep_hours} h sleep`)
  if (found.exercise_minutes !== undefined) parts.push(`${found.exercise_minutes} min exercise`)
  return parts.join(', ')
}

export default function VoiceCheckIn({ onResult }) {
  const [listening, setListening] = useState(false)
  const [status, setStatus] = useState('')
  const recRef = useRef(null)

  if (!Recognition) return null // browser can't do speech-to-text: hide the button

  function start() {
    const rec = new Recognition()
    rec.lang = navigator.language || 'en-US'
    rec.interimResults = false
    rec.maxAlternatives = 1
    rec.onresult = (e) => {
      const text = e.results[0][0].transcript
      const found = parseCheckIn(text)
      onResult(found, text)
      const got = summary(found)
      setStatus(got ? `Filled in ${got}. Check it, then save.` : 'Added what you said to the notes. Fill in the numbers above.')
    }
    rec.onerror = (e) => {
      setStatus(e.error === 'not-allowed' || e.error === 'service-not-allowed'
        ? 'Microphone access is blocked. Allow it in your browser settings to use voice.'
        : "Didn't catch that. Tap the mic and try again.")
    }
    rec.onend = () => setListening(false)
    recRef.current = rec
    setStatus('')
    setListening(true)
    rec.start()
  }

  function stop() {
    recRef.current?.stop()
  }

  return (
    <div className="voice">
      <button type="button" className={`secondary voice-btn${listening ? ' is-listening' : ''}`} onClick={listening ? stop : start} aria-pressed={listening}>
        <span aria-hidden="true">🎤</span> {listening ? 'Listening… tap to stop' : 'Say it instead'}
      </button>
      <p className="fine">
        {status || 'Try: "Slept 7 hours, walked 20 minutes, feeling good, maybe a 7."'}
      </p>
    </div>
  )
}
