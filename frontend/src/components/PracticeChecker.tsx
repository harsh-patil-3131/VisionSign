import { Camera, CheckCircle2, Flame, Play, RotateCcw, Square, Star, XCircle } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useLiveRecognition } from '../hooks/useLiveRecognition'
import { useSignSocket } from '../hooks/useSignSocket'
import { useWebcam } from '../hooks/useWebcam'
import type { PracticeResultEvent, PredictionEvent, ReadyEvent, ServerEvent, Sign } from '../lib/types'
import { CameraError, CameraView, ConfidenceMeter, ConnectionBadge, ProviderBanner, VoteDots } from './recognition'
import { ErrorBox, Spinner } from './ui'

type Phase = 'idle' | 'checking' | 'done'

/**
 * Webcam practice check (FR3) over /ws/practice. Used by lessons (mode "lesson") and sign tests (mode "test").
 * A check ends when the smoother accepts a sign (>= 3 of 5 frames, mean confidence >= 60%) or after max frames.
 */
export default function PracticeChecker({
  sign,
  mode,
  testId,
  onResult,
}: {
  sign: Sign
  mode: 'lesson' | 'test'
  testId?: number
  onResult?: (r: PracticeResultEvent) => void
}) {
  const cam = useWebcam()
  const [phase, setPhase] = useState<Phase>('idle')
  const [ready, setReady] = useState<ReadyEvent | null>(null)
  const [prediction, setPrediction] = useState<PredictionEvent | null>(null)
  const [result, setResult] = useState<PracticeResultEvent | null>(null)
  const [serverError, setServerError] = useState<string | null>(null)
  const [fps, setFps] = useState(3)
  const receivedRef = useRef<() => void>(() => undefined)

  const handle = useCallback(
    (e: ServerEvent) => {
      switch (e.type) {
        case 'ready':
          setReady(e as ReadyEvent)
          break
        case 'prediction':
          setPrediction(e as PredictionEvent)
          receivedRef.current()
          break
        case 'practice_result':
          setResult(e as PracticeResultEvent)
          setPhase('done')
          receivedRef.current()
          onResult?.(e as PracticeResultEvent)
          break
        case 'error':
          if (e.code !== 'unauthorized') setServerError(e.message)
          receivedRef.current()
          if (['lesson_locked', 'test_finished', 'sign_not_in_test', 'not_found', 'invalid_test'].includes(e.code)) setPhase('idle')
          break
      }
    },
    [onResult],
  )

  const socket = useSignSocket('/ws/practice', handle)
  const input = ready?.input ?? 'keypoints'
  const live = useLiveRecognition({ cam, socket, enabled: phase === 'checking', input, fps })
  const { tracking } = live
  useEffect(() => {
    receivedRef.current = live.received
  }, [live.received])

  // A new sign (e.g. next test item) resets the checker
  useEffect(() => {
    setPhase('idle')
    setPrediction(null)
    setResult(null)
    setServerError(null)
  }, [sign.id])

  useEffect(() => {
    return () => {
      cam.stop()
      socket.disconnect()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const begin = async () => {
    setServerError(null)
    setResult(null)
    setPrediction(null)
    if (!cam.active && !(await cam.start())) return
    if (!(await socket.connect())) return
    socket.send({ type: 'start', sign_id: sign.id, mode, ...(mode === 'test' ? { test_id: testId } : {}) })
    setPhase('checking')
  }

  const cancel = () => {
    socket.send({ type: 'cancel' })
    setPhase('idle')
  }

  const stopCamera = () => {
    cancel()
    cam.stop()
    socket.disconnect()
  }

  const frame = prediction?.frame ?? 0
  const maxFrames = prediction?.max_frames ?? 15
  const voteWindow = ready?.config?.window ?? 5
  const minVotes = ready?.config?.min_votes ?? 3
  const threshold = ready?.config?.min_confidence ?? 0.6

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="eyebrow text-brand-500">
          <Camera className="h-4 w-4" /> Practice check
        </h2>
        <ConnectionBadge status={socket.status} />
      </div>
      <ProviderBanner provider={ready?.provider ?? null} description={ready?.description} />

      <CameraView
        videoRef={cam.videoRef}
        canvasRef={tracking.canvasRef}
        tracking={tracking}
        active={cam.active}
        overlay={
          <>
            <Camera className="h-12 w-12 text-brand-400" />
            <p className="text-lg font-black">Sign "{sign.gloss}" in front of your camera</p>
            <p className="text-sm text-gray-300">Keep your hands and face in frame, in good lighting.</p>
          </>
        }
      >
        {phase === 'checking' && (
          <div className="absolute left-3 top-3 flex items-center gap-2 rounded-full bg-black/60 px-3 py-1 text-xs font-bold text-white">
            <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" />
            {input === 'keypoints' ? 'Checking live - hold the sign steady' : `Checking - frame ${frame}/${maxFrames}`}
          </div>
        )}
      </CameraView>

      {cam.error && <CameraError message={cam.error} />}
      {tracking.error && <ErrorBox message={tracking.error} />}
      {(serverError || socket.error) && <ErrorBox message={serverError || socket.error || ''} />}

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="card p-4 text-center">
          <p className="text-xs font-extrabold uppercase tracking-wider text-ink-500">Detected sign</p>
          <p className="mt-2 min-h-9 text-2xl font-black text-brand-500">{prediction?.leader ?? '-'}</p>
          <div className="mt-2 flex justify-center">
            <VoteDots votes={prediction?.votes ?? 0} needed={minVotes} window={voteWindow} />
          </div>
          {prediction?.raw.status === 'buffering' && <p className="mt-1 text-xs font-semibold text-ink-500">Collecting frames: {prediction.raw.detail}</p>}
          {prediction?.raw.detail === 'No hands detected' && <p className="mt-1 text-xs font-semibold text-ink-500">Show your hands to the camera</p>}
        </div>
        <div className="card p-4">
          <p className="mb-2 text-center text-xs font-extrabold uppercase tracking-wider text-ink-500">Confidence</p>
          <ConfidenceMeter value={prediction?.confidence ?? 0} threshold={threshold} />
        </div>
      </div>

      {result && (
        <div className={`rounded-3xl border-2 border-b-4 p-5 ${result.correct ? 'border-green-300 bg-green-50' : 'border-red-200 bg-red-50'}`} role="status">
          <div className="flex items-start gap-3">
            {result.correct ? <CheckCircle2 className="h-8 w-8 shrink-0 text-leaf-500" /> : <XCircle className="h-8 w-8 shrink-0 text-red-500" />}
            <div className="flex-1">
              <p className={`text-xl font-black ${result.correct ? 'text-leaf-600' : 'text-red-600'}`}>{result.correct ? 'Correct!' : 'Not quite'}</p>
              <p className="font-semibold text-ink-700">{result.feedback}</p>
              <p className="mt-1 text-sm font-semibold text-ink-500">
                Predicted: <b>{result.predicted ?? 'no confident sign'}</b>
                {result.predicted && ` - ${Math.round(result.confidence * 100)}% confidence, ${result.votes}/${voteWindow} votes`}
              </p>
              <div className="mt-3 flex flex-wrap gap-2 text-sm font-extrabold">
                {result.xp_awarded > 0 && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-sun-100 px-3 py-1 text-sun-600">
                    <Star className="h-4 w-4" /> +{result.xp_awarded} XP
                  </span>
                )}
                {result.streak_increased && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-flame-100 px-3 py-1 text-flame-500">
                    <Flame className="h-4 w-4" /> {result.streak}-day streak{result.streak_bonus ? ` (+${result.streak_bonus} bonus)` : ''}
                  </span>
                )}
                {result.level_up && <span className="rounded-full bg-brand-100 px-3 py-1 text-brand-700">Level up! Level {result.level}</span>}
                {result.lesson_completed && <span className="rounded-full bg-green-100 px-3 py-1 text-green-700">Lesson completed</span>}
                {result.quests_completed.map((q) => (
                  <span key={q} className="rounded-full bg-purple-100 px-3 py-1 text-purple-700">
                    Quest done: {q}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3">
        {phase === 'checking' ? (
          <button type="button" className="btn btn-ghost" onClick={cancel}>
            <Square className="h-4 w-4" /> Cancel check
          </button>
        ) : (
          <button type="button" className="btn btn-primary" onClick={begin} disabled={cam.starting || socket.status === 'connecting'}>
            {cam.starting || socket.status === 'connecting' ? <Spinner /> : phase === 'done' ? <RotateCcw className="h-4 w-4" /> : <Play className="h-4 w-4" />}
            {phase === 'done' ? 'Try again' : 'Check my sign'}
          </button>
        )}
        {cam.active && (
          <button type="button" className="btn btn-ghost" onClick={stopCamera}>
            Stop camera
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
  )
}
