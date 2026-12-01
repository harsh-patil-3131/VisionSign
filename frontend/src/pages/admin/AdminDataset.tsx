import { Circle, Database, Square, Trash2, Video } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { CameraError, CameraView } from '../../components/recognition'
import { ErrorBox, Notice, PageLoader, ProgressBar, Spinner } from '../../components/ui'
import { useApi } from '../../hooks/useApi'
import { useHandTracking } from '../../hooks/useHandTracking'
import { useWebcam } from '../../hooks/useWebcam'
import { ApiError, api, qs } from '../../lib/api'
import type { KeypointFrame } from '../../lib/handTracking'

interface DatasetSummary {
  directory: string
  sequence_length: number
  feature_size: number
  labels: { label: string; train: number; test: number }[]
  total: number
}

interface SavedSequence {
  file: string
  label: string
  split: string
  hand_frames: number
  count: number
}

type Phase = 'idle' | 'countdown' | 'recording' | 'saving'

const COUNTDOWN_MS = 2000
const TARGET = { train: 30, test: 10 }

/**
 * Records training sequences for the live LSTM with the SAME in-browser MediaPipe tracking and frame rate that
 * live recognition uses, so the model is trained on exactly the features it will see. Each take is 30 frames
 * (about 1 second); the server stores it as ml/data/<split>/<SIGN>/<signer>_<n>.npy for ml/train_lstm.py.
 */
export default function AdminDataset() {
  const summary = useApi<DatasetSummary>('/api/admin/dataset')
  const cam = useWebcam()
  const [chosenLabel, setLabel] = useState('')
  const [split, setSplit] = useState<'train' | 'test'>('train')
  const [signer, setSigner] = useState('1')
  const [takes, setTakes] = useState(10)
  const [phase, setPhase] = useState<Phase>('idle')
  const [done, setDone] = useState(0)
  const [frameCount, setFrameCount] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [lastSaved, setLastSaved] = useState<SavedSequence | null>(null)

  const phaseRef = useRef<Phase>('idle')
  const framesRef = useRef<KeypointFrame[]>([])
  const runRef = useRef(0) // incremented on stop, so pending timers / uploads of an old run are ignored
  const planRef = useRef({ label: '', split: 'train', signer: '1', takes: 1, done: 0 })
  const [plan, setPlan] = useState({ label: '', takes: 1 }) // render copy of the running plan
  const seqLen = summary.data?.sequence_length ?? 30
  const label = chosenLabel || summary.data?.labels[0]?.label || ''

  const setPhaseBoth = (p: Phase) => {
    phaseRef.current = p
    setPhase(p)
  }

  const beginTake = useCallback((run: number) => {
    framesRef.current = []
    setFrameCount(0)
    setPhaseBoth('countdown')
    window.setTimeout(() => {
      if (runRef.current === run) setPhaseBoth('recording')
    }, COUNTDOWN_MS)
  }, [])

  const save = useCallback(
    async (run: number, frames: KeypointFrame[]) => {
      const plan = planRef.current
      try {
        const saved = await api.post<SavedSequence>('/api/admin/dataset/sequences', { label: plan.label, split: plan.split, signer: plan.signer, frames })
        if (runRef.current !== run) return
        plan.done += 1
        setDone(plan.done)
        setLastSaved(saved)
        summary.reload()
        if (plan.done < plan.takes) beginTake(run)
        else setPhaseBoth('idle')
      } catch (e) {
        if (runRef.current !== run) return
        setError(e instanceof ApiError ? e.message : 'Could not save the sequence')
        setPhaseBoth('idle')
      }
    },
    [beginTake, summary],
  )

  const onFrame = useCallback(
    (kp: KeypointFrame) => {
      if (phaseRef.current !== 'recording') return
      framesRef.current.push(kp)
      setFrameCount(framesRef.current.length)
      if (framesRef.current.length >= seqLen) {
        setPhaseBoth('saving')
        save(runRef.current, framesRef.current.slice(0, seqLen))
      }
    },
    [save, seqLen],
  )
  const tracking = useHandTracking({ videoRef: cam.videoRef, active: cam.active, onFrame })

  useEffect(() => () => cam.stop(), []) // eslint-disable-line react-hooks/exhaustive-deps

  const start = async () => {
    setError(null)
    if (!label) return
    if (!cam.active && !(await cam.start())) return
    planRef.current = { label, split, signer: signer.trim() || '1', takes, done: 0 }
    setPlan({ ...planRef.current })
    setDone(0)
    beginTake(runRef.current)
  }

  const stop = () => {
    runRef.current += 1
    setPhaseBoth('idle')
  }

  const deleteLast = async () => {
    setError(null)
    try {
      await api.del<SavedSequence>(`/api/admin/dataset/last${qs({ label, split })}`)
      setLastSaved(null)
      summary.reload()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not delete the sequence')
    }
  }

  if (summary.loading && !summary.data) return <PageLoader />
  if (summary.error) return <ErrorBox message={summary.error.message} onRetry={summary.reload} />
  const data = summary.data
  const busy = phase !== 'idle'
  const current = data?.labels.find((l) => l.label === label)

  return (
    <div className="space-y-6">
      <div className="card space-y-3 p-5">
        <h2 className="eyebrow text-brand-500">
          <Database className="h-4 w-4" /> Training data for live recognition
        </h2>
        <p className="font-semibold text-ink-700">
          Record each sign about {TARGET.train} times for training and {TARGET.test} times for testing (ideally by a different person). Every take
          is {seqLen} frames, about one second. Start from a neutral position, sign once, and keep your hands in view.
        </p>
        <Notice>
          After recording, train and export the model with <code className="break-all">python ml/train_lstm.py --data ml/data</code>, set{' '}
          <code>VISION_PROVIDER=lstm</code> in <code>backend/.env</code> and restart the backend. Files are saved in{' '}
          <code className="break-all">{data?.directory}</code>.
        </Notice>
      </div>

      <div className="grid gap-6 lg:grid-cols-[3fr_2fr] [&>*]:min-w-0">
        <div className="card space-y-4 p-4 sm:p-5">
          <CameraView
            videoRef={cam.videoRef}
            canvasRef={tracking.canvasRef}
            tracking={tracking}
            active={cam.active}
            overlay={
              <>
                <Video className="h-12 w-12 text-brand-400" />
                <p className="text-lg font-black">Camera off</p>
                <button type="button" className="btn btn-primary" onClick={() => cam.start()} disabled={cam.starting}>
                  {cam.starting ? <Spinner /> : null} Start camera
                </button>
              </>
            }
          >
            {busy && (
              <div className="pointer-events-none absolute inset-x-0 top-0 flex justify-center p-3">
                <div
                  className={`rounded-2xl px-4 py-2 text-center text-lg font-black text-white shadow-lg ${phase === 'recording' ? 'bg-red-600/90' : phase === 'countdown' ? 'bg-sun-500/90' : 'bg-ink-900/80'}`}
                >
                  {phase === 'countdown' && `Get ready: ${plan.label} (${done + 1}/${plan.takes})`}
                  {phase === 'recording' && (
                    <span className="flex items-center gap-2">
                      <Circle className="h-4 w-4 animate-pulse fill-white" /> Recording {plan.label} - {frameCount}/{seqLen}
                    </span>
                  )}
                  {phase === 'saving' && 'Saving...'}
                </div>
              </div>
            )}
          </CameraView>
          {cam.error && <CameraError message={cam.error} />}
          {tracking.error && <ErrorBox message={tracking.error} />}
          {error && <ErrorBox message={error} />}
          {lastSaved && !error && (
            <p className="text-sm font-semibold text-ink-500">
              Saved <code className="break-all">{lastSaved.file}</code> (hands visible in {lastSaved.hand_frames}/{seqLen} frames).
            </p>
          )}

          <div className="grid gap-3 sm:grid-cols-4 [&>*]:min-w-0">
            <label className="text-xs font-extrabold uppercase tracking-wider text-ink-500 sm:col-span-2">
              Sign
              <select className="mt-1 w-full rounded-xl border-2 border-line bg-white px-2 py-2 text-sm" value={label} onChange={(e) => setLabel(e.target.value)} disabled={busy}>
                {data?.labels.map((l) => (
                  <option key={l.label} value={l.label}>
                    {l.label} ({l.train} train / {l.test} test)
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs font-extrabold uppercase tracking-wider text-ink-500">
              Split
              <select className="mt-1 w-full rounded-xl border-2 border-line bg-white px-2 py-2 text-sm" value={split} onChange={(e) => setSplit(e.target.value as 'train' | 'test')} disabled={busy}>
                <option value="train">train</option>
                <option value="test">test</option>
              </select>
            </label>
            <label className="text-xs font-extrabold uppercase tracking-wider text-ink-500">
              Takes
              <input type="number" min={1} max={50} className="mt-1 w-full rounded-xl border-2 border-line bg-white px-2 py-2 text-sm" value={takes} onChange={(e) => setTakes(Math.max(1, Math.min(50, Number(e.target.value) || 1)))} disabled={busy} />
            </label>
            <label className="text-xs font-extrabold uppercase tracking-wider text-ink-500 sm:col-span-2">
              Signer id
              <input className="mt-1 w-full rounded-xl border-2 border-line bg-white px-2 py-2 text-sm" value={signer} maxLength={20} onChange={(e) => setSigner(e.target.value.replace(/[^A-Za-z0-9_-]/g, ''))} disabled={busy} />
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {busy ? (
              <button type="button" className="btn btn-ghost" onClick={stop}>
                <Square className="h-4 w-4" /> Stop
              </button>
            ) : (
              <button type="button" className="btn btn-primary" onClick={start} disabled={!label || cam.starting || tracking.status === 'error'}>
                <Circle className="h-4 w-4 fill-current" /> Record {takes} take{takes === 1 ? '' : 's'}
              </button>
            )}
            <button type="button" className="btn btn-ghost" onClick={deleteLast} disabled={busy || !current || current[split] === 0}>
              <Trash2 className="h-4 w-4" /> Delete last take
            </button>
            {busy && (
              <span className="text-sm font-bold text-ink-500">
                {done}/{plan.takes} saved
              </span>
            )}
          </div>
        </div>

        <div className="card p-4 sm:p-5">
          <p className="mb-3 text-xs font-extrabold uppercase tracking-wider text-ink-500">
            Recorded sequences ({data?.total ?? 0})
          </p>
          <ul className="space-y-3">
            {data?.labels.map((l) => (
              <li key={l.label}>
                <div className="flex items-center justify-between text-sm font-extrabold">
                  <span className={l.label === label ? 'text-brand-600' : ''}>{l.label}</span>
                  <span className="text-ink-500">
                    {l.train}/{TARGET.train} train - {l.test}/{TARGET.test} test
                  </span>
                </div>
                <ProgressBar value={Math.min(1, l.train / TARGET.train) * 100} color={l.train >= TARGET.train ? 'bg-leaf-500' : 'bg-brand-500'} />
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  )
}
