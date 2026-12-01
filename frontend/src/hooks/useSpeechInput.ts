import { useCallback, useEffect, useRef, useState } from 'react'

// Minimal typing for the Web Speech API (not in TypeScript's DOM lib).
interface SpeechRecognitionLike {
  lang: string
  interimResults: boolean
  continuous: boolean
  start(): void
  stop(): void
  abort(): void
  onresult: ((e: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
}

type Ctor = new () => SpeechRecognitionLike

function getCtor(): Ctor | null {
  const w = window as unknown as { SpeechRecognition?: Ctor; webkitSpeechRecognition?: Ctor }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null
}

const ERRORS: Record<string, string> = {
  'not-allowed': 'Microphone permission was denied. Allow the microphone in the browser and try again.',
  'service-not-allowed': 'Speech recognition is blocked in this browser.',
  'no-speech': 'No speech was detected. Try again and speak clearly.',
  'audio-capture': 'No microphone was found.',
  network: 'Speech recognition needs an internet connection in this browser.',
}

/**
 * Voice input with the browser's Web Speech API (Chrome / Edge). Note: in Chrome the audio is sent to
 * Google's speech service, so the UI tells the user before they start.
 */
export function useSpeechInput(onFinal: (text: string) => void) {
  const supported = getCtor() !== null
  const recRef = useRef<SpeechRecognitionLike | null>(null)
  const finalRef = useRef(onFinal)
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    finalRef.current = onFinal
  }, [onFinal])

  const stop = useCallback(() => {
    recRef.current?.stop()
  }, [])

  const start = useCallback(() => {
    const C = getCtor()
    if (!C) {
      setError('Voice input is not supported in this browser. Use Chrome or Edge.')
      return
    }
    setError(null)
    setInterim('')
    const rec = new C()
    rec.lang = 'en-US'
    rec.interimResults = true
    rec.continuous = false
    rec.onresult = (e) => {
      let text = ''
      let final = ''
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i]
        if (r.isFinal) final += r[0].transcript
        else text += r[0].transcript
      }
      setInterim(text)
      if (final.trim()) finalRef.current(final.trim())
    }
    rec.onerror = (e) => setError(ERRORS[e.error] ?? `Voice input error: ${e.error}`)
    rec.onend = () => {
      setListening(false)
      setInterim('')
    }
    recRef.current = rec
    try {
      rec.start()
      setListening(true)
    } catch {
      setError('Could not start voice input.')
    }
  }, [])

  useEffect(() => () => recRef.current?.abort(), [])

  return { supported, listening, interim, error, start, stop }
}
