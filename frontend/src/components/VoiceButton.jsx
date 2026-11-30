import { useRef, useState } from 'react'
import { api } from '../api.js'
import { useI18n } from '../i18n/index.jsx'
import { blobToWav16kBase64 } from '../lib/wav.js'

// Voice input with graceful fallbacks:
//   1. Bhashini ASR (if the server has credentials) - records audio, server transcribes
//   2. Browser Web Speech API (Chrome/Edge/Android)
//   3. Nothing: the text box is always there. Voice failing never breaks the form.
const SpeechRecognition = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition)
const BROWSER_LANG = { or: 'or-IN', hi: 'hi-IN', en: 'en-IN' }

export default function VoiceButton({ bhashini, onText }) {
  const { t, lang } = useI18n()
  const [state, setState] = useState('idle') // idle | listening | working
  const [error, setError] = useState(null)
  const recorder = useRef(null)
  const chunks = useRef([])

  const canRecord = bhashini && navigator.mediaDevices?.getUserMedia && window.MediaRecorder
  if (!canRecord && !SpeechRecognition) return null

  const fail = () => {
    setState('idle')
    setError(t('voice.failed'))
  }

  const browserListen = () => {
    try {
      const rec = new SpeechRecognition()
      rec.lang = BROWSER_LANG[lang] || 'en-IN'
      rec.interimResults = false
      rec.onresult = (e) => onText(e.results[0][0].transcript)
      rec.onerror = fail
      rec.onend = () => setState((s) => (s === 'listening' ? 'idle' : s))
      setError(null)
      setState('listening')
      rec.start()
    } catch {
      fail()
    }
  }

  const startBhashini = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mr = new MediaRecorder(stream)
      chunks.current = []
      mr.ondataavailable = (e) => chunks.current.push(e.data)
      mr.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop())
        setState('working')
        try {
          const audio = await blobToWav16kBase64(new Blob(chunks.current, { type: mr.mimeType }))
          const res = await api('/voice/asr', { method: 'POST', body: { audio_base64: audio, language: lang === 'en' ? 'en' : lang } })
          onText(res.text)
          setState('idle')
        } catch {
          SpeechRecognition ? browserListen() : fail() // fall back to the browser engine
        }
      }
      recorder.current = mr
      setError(null)
      setState('listening')
      mr.start()
    } catch {
      SpeechRecognition ? browserListen() : fail()
    }
  }

  const click = () => {
    if (state === 'listening' && recorder.current) {
      recorder.current.stop()
      recorder.current = null
      return
    }
    if (state !== 'idle') return
    canRecord ? startBhashini() : browserListen()
  }

  const label =
    state === 'listening' ? (recorder.current ? `⏹ ${t('voice.stop')}` : t('voice.listening')) : state === 'working' ? t('voice.working') : `🎤 ${t('voice.speak')}`

  return (
    <div className="voice">
      <button type="button" className={`btn ${state === 'listening' ? 'danger' : ''}`} onClick={click} disabled={state === 'working'}>
        {label}
      </button>
      {error && <span className="muted small">{error}</span>}
    </div>
  )
}
