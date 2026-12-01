import { ArrowLeft, Camera, Languages, Play, RotateCcw, Square, X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { CameraError, CameraView, ConfidenceMeter, ConnectionBadge, ProviderBanner, VoteDots } from '../components/recognition'
import { ErrorBox, Spinner } from '../components/ui'
import { useLiveRecognition } from '../hooks/useLiveRecognition'
import { useSignSocket } from '../hooks/useSignSocket'
import { useWebcam } from '../hooks/useWebcam'
import type { PredictionEvent, ReadyEvent, ServerEvent, TranslationEvent } from '../lib/types'

/**
 * Real-time sign-to-text (FR4, Table 4.3): camera feed with the live hand skeleton, connection status, current
 * sign, confidence bar, sign sequence and English text. Translation runs on demand or automatically every 4 signs.
 */
export default function TranslatePage() {
  const cam = useWebcam()
  const [running, setRunning] = useState(false)
  const [ready, setReady] = useState<ReadyEvent | null>(null)
  const [prediction, setPrediction] = useState<PredictionEvent | null>(null)
  const [sequence, setSequence] = useState<string[]>([])
  const [translations, setTranslations] = useState<TranslationEvent[]>([])
  const [translating, setTranslating] = useState(false)
  const [autoTranslate, setAutoTranslate] = useState(true)
  const [serverError, setServerError] = useState<string | null>(null)
  const [fps, setFps] = useState(3)
  const receivedRef = useRef<() => void>(() => undefined)

  const handle = useCallback((e: ServerEvent) => {
    switch (e.type) {
      case 'ready':
        // a new connection is a new server-side session: start with an empty sequence
        setReady(e as ReadyEvent)
        setSequence([])
        setPrediction(null)
        break
      case 'prediction':
        setPrediction(e as PredictionEvent)
        setServerError(null)
        receivedRef.current()
        break
      case 'sequence_updated':
        setSequence(e.sequence)
        break
      case 'translating':
        setTranslating(true)
        break
      case 'translation':
        setTranslating(false)
        setTranslations((t) => [e as TranslationEvent, ...t].slice(0, 10))
        break
      case 'error':
        if (e.code === 'empty_sequence') setTranslating(false)
        if (e.code !== 'unauthorized') setServerError(e.message)
        receivedRef.current()
        break
    }
  }, [])

  const socket = useSignSocket('/ws/asl', handle)
  const input = ready?.input ?? 'keypoints'
  const live = useLiveRecognition({ cam, socket, enabled: running, input, fps })
  const { tracking } = live
  useEffect(() => {
    receivedRef.current = live.received
  }, [live.received])

  const { send } = socket
  useEffect(() => {
    if (socket.status === 'connected') send({ type: 'config', auto_translate: autoTranslate })
  }, [autoTranslate, socket.status, send])

  useEffect(() => {
    if (socket.status === 'error' || socket.status === 'disconnected') setRunning(false)
  }, [socket.status])

  useEffect(() => {
    return () => {
      cam.stop()
      socket.disconnect()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const start = async () => {
    setServerError(null)
    if (!cam.active && !(await cam.start())) return
    if (!(await socket.connect())) return
    setRunning(true)
  }

  const stop = () => {
    setRunning(false)
    cam.stop()
    socket.disconnect()
    setPrediction(null)
  }

  const reset = () => {
    socket.send({ type: 'reset' })
    setTranslations([])
    setPrediction(null)
  }

  const translateNow = () => {
    if (socket.send({ type: 'translate' })) setTranslating(true)
  }

  const latest = translations[0]
  const autoLen = ready?.config?.auto_translate_length ?? 4
  const threshold = ready?.config?.min_confidence ?? 0.6
  const minVotes = ready?.config?.min_votes ?? 3
  const voteWindow = ready?.config?.window ?? 5
  const noHands = prediction?.raw.status === 'no_sign' && prediction.raw.detail === 'No hands detected'

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/" className="flex items-center gap-1 font-extrabold text-ink-500 hover:text-ink-900">
          <ArrowLeft className="h-5 w-5" /> Back
        </Link>
        <h1 className="order-last w-full text-center text-2xl font-black sm:order-none sm:w-auto">VisionSign Translate</h1>
        <ConnectionBadge status={socket.status} />
      </div>

      <ProviderBanner provider={ready?.provider ?? null} description={ready?.description} />

      <div className="card space-y-5 p-4 sm:p-6">
        <CameraView
          videoRef={cam.videoRef}
          canvasRef={tracking.canvasRef}
          tracking={tracking}
          active={cam.active}
          overlay={
            <>
              <Camera className="h-12 w-12 text-brand-400" />
              <p className="text-xl font-black">Live Camera Ready</p>
              <p className="text-sm text-gray-300">Start translation to begin real-time ASL detection</p>
              <button type="button" className="btn btn-primary mt-2" onClick={start} disabled={cam.starting || socket.status === 'connecting'}>
                {cam.starting || socket.status === 'connecting' ? <Spinner /> : <Play className="h-4 w-4" />} Start translation
              </button>
            </>
          }
        >
          {running && (
            <div className="absolute left-3 top-3 flex items-center gap-2 rounded-full bg-black/60 px-3 py-1 text-xs font-bold text-white">
              <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" />
              {input === 'keypoints' ? (
                <>Live - real time</>
              ) : (
                <>
                  Live - {fps} FPS{prediction?.frames_dropped ? ` - ${prediction.frames_dropped} frames skipped (model busy)` : ''}
                </>
              )}
            </div>
          )}
        </CameraView>

        {cam.error && <CameraError message={cam.error} />}
        {tracking.error && <ErrorBox message={tracking.error} />}
        {(serverError || socket.error) && <ErrorBox message={serverError || socket.error || ''} />}

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="card p-4 text-center">
            <p className="text-xs font-extrabold uppercase tracking-wider text-ink-500">Current sign</p>
            <p className="mt-2 min-h-9 text-3xl font-black text-brand-500">{prediction?.sign ?? prediction?.leader ?? '-'}</p>
            <div className="mt-2 flex justify-center">
              <VoteDots votes={prediction?.votes ?? 0} needed={minVotes} window={voteWindow} />
            </div>
            <p className="mt-1 text-xs font-semibold text-ink-500">
              {prediction?.sign
                ? 'Accepted (majority vote)'
                : noHands
                  ? 'Show your hands to the camera'
                  : prediction?.raw.status === 'buffering'
                    ? `Collecting frames: ${prediction.raw.detail}`
                    : `Needs ${minVotes} of the last ${voteWindow} predictions`}
            </p>
          </div>
          <div className="card p-4">
            <p className="mb-2 text-center text-xs font-extrabold uppercase tracking-wider text-ink-500">Confidence</p>
            <ConfidenceMeter value={prediction?.confidence ?? 0} threshold={threshold} />
          </div>
        </div>

        <div className="card p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-extrabold uppercase tracking-wider text-ink-500">
              Sign sequence ({sequence.length}) {autoTranslate && `- auto-translates every ${autoLen} signs`}
            </p>
            <label className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-ink-500">
              <input type="checkbox" className="h-4 w-4 accent-brand-500" checked={autoTranslate} onChange={(e) => setAutoTranslate(e.target.checked)} />
              Auto-translate
            </label>
          </div>
          <div className="flex min-h-12 flex-wrap gap-2">
            {sequence.length === 0 ? (
              <p className="font-semibold text-ink-300">Recognised signs will appear here.</p>
            ) : (
              sequence.map((s, i) => (
                <span key={`${s}-${i}`} className="rounded-xl border-2 border-b-4 border-brand-200 bg-brand-50 px-3 py-1 font-black text-brand-700">
                  {s}
                </span>
              ))
            )}
          </div>
        </div>

        <div className="card p-4">
          <p className="mb-2 flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-ink-500">
            <Languages className="h-4 w-4" /> English text
          </p>
          {translating && (
            <p className="flex items-center gap-2 font-bold text-brand-600">
              <Spinner className="h-4 w-4" /> Translating...
            </p>
          )}
          {latest ? (
            <div>
              <p className="text-2xl font-black text-ink-900">{latest.text}</p>
              <p className="mt-1 text-xs font-semibold text-ink-500">
                From: {latest.signs.join(' ')} - {latest.fallback ? 'basic rule-based fallback (text model unavailable)' : `model ${latest.model}`} - {latest.trigger}
              </p>
            </div>
          ) : (
            !translating && <p className="font-semibold text-ink-300">The translated sentence will appear here.</p>
          )}
          {translations.length > 1 && (
            <ul className="mt-3 space-y-1 border-t-2 border-line pt-3 text-sm font-semibold text-ink-500">
              {translations.slice(1).map((t, i) => (
                <li key={i}>{t.text}</li>
              ))}
            </ul>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {running ? (
            <button type="button" className="btn btn-ghost" onClick={stop}>
              <Square className="h-4 w-4" /> Stop
            </button>
          ) : (
            <button type="button" className="btn btn-primary" onClick={start} disabled={cam.starting || socket.status === 'connecting'}>
              <Play className="h-4 w-4" /> Start translation
            </button>
          )}
          <button type="button" className="btn btn-sun" onClick={translateNow} disabled={socket.status !== 'connected' || sequence.length === 0 || translating}>
            <Languages className="h-4 w-4" /> Translate now
          </button>
          <button type="button" className="btn btn-ghost" onClick={reset} disabled={socket.status !== 'connected'}>
            <RotateCcw className="h-4 w-4" /> Reset
          </button>
          {translations.length > 0 && (
            <button type="button" className="btn btn-ghost" onClick={() => setTranslations([])}>
              <X className="h-4 w-4" /> Clear text
            </button>
          )}
          {input === 'frames' && (
            <label className="ml-auto flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-ink-500">
              Frame rate
              <select className="rounded-xl border-2 border-line bg-white px-2 py-1 text-sm" value={fps} onChange={(e) => setFps(Number(e.target.value))}>
                {[2, 3, 4, 5].map((n) => (
                  <option key={n} value={n}>
                    {n} FPS
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      </div>
    </div>
  )
}
