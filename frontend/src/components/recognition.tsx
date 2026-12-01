import { Camera, CameraOff, FlaskConical, Hand, Info, Wifi, WifiOff, Zap } from 'lucide-react'
import type { ReactNode, RefObject } from 'react'
import type { TrackingStats } from '../hooks/useHandTracking'
import type { SocketStatus } from '../hooks/useSignSocket'
import { Spinner } from './ui'

export function ConnectionBadge({ status }: { status: SocketStatus }) {
  const map = {
    connected: { cls: 'border-green-200 bg-green-50 text-green-600', icon: <Wifi className="h-4 w-4" />, text: 'Connected' },
    connecting: { cls: 'border-brand-200 bg-brand-50 text-brand-600', icon: <Spinner className="h-4 w-4" />, text: 'Connecting' },
    disconnected: { cls: 'border-red-200 bg-red-50 text-red-500', icon: <WifiOff className="h-4 w-4" />, text: 'Disconnected' },
    error: { cls: 'border-red-200 bg-red-50 text-red-500', icon: <WifiOff className="h-4 w-4" />, text: 'Connection error' },
  }[status]
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border-2 px-3 py-1 text-xs font-extrabold uppercase tracking-wider ${map.cls}`} role="status">
      {map.icon} {map.text}
    </span>
  )
}

/** Tells the learner which recognition provider is active (report: honesty about the MVP). */
export function ProviderBanner({ provider, description }: { provider: string | null; description?: string }) {
  if (!provider) return null
  if (provider === 'mock') {
    return (
      <div className="flex items-start gap-2 rounded-2xl border-2 border-amber-200 bg-amber-50 px-4 py-2.5 text-sm font-semibold text-amber-800">
        <FlaskConical className="mt-0.5 h-4 w-4 shrink-0" />
        <span>
          <b>Mock Mode</b> - the hand tracking is real, but the sign labels are simulated (shown while a hand is visible) for development and
          demonstration. No real sign recognition is performed.
        </span>
      </div>
    )
  }
  if (provider === 'ollama') {
    return (
      <div className="flex items-start gap-2 rounded-2xl border-2 border-brand-200 bg-brand-50 px-4 py-2.5 text-sm font-semibold text-brand-700">
        <Zap className="mt-0.5 h-4 w-4 shrink-0 text-flame-500" />
        <span>
          <b>Ollama Vision Mode</b> - frames are sampled and analysed by your local Ollama vision model (llava). It is not trained on ASL;
          recognition depends on the model and lighting, and confidence is not a calibrated probability.
        </span>
      </div>
    )
  }
  if (provider === 'lstm') {
    return (
      <div className="flex items-start gap-2 rounded-2xl border-2 border-green-200 bg-green-50 px-4 py-2.5 text-sm font-semibold text-green-800">
        <Hand className="mt-0.5 h-4 w-4 shrink-0" />
        <span>
          <b>Live keypoint mode</b> - your hands are tracked in the browser (MediaPipe) and a trained LSTM recognises the sign from the
          last 30 frames. It only knows the signs it was trained on.
        </span>
      </div>
    )
  }
  return (
    <div className="flex items-start gap-2 rounded-2xl border-2 border-brand-200 bg-brand-50 px-4 py-2.5 text-sm font-semibold text-brand-700">
      <Info className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{description || provider}</span>
    </div>
  )
}

/** Small status chip for the in-browser hand tracker (bottom-left of the camera view). */
export function TrackingBadge({ tracking }: { tracking: TrackingStats }) {
  if (tracking.status === 'idle') return null
  const text =
    tracking.status === 'loading'
      ? 'Loading hand tracking...'
      : tracking.status === 'error'
        ? 'Hand tracking unavailable'
        : `Hand tracking - ${tracking.fps} FPS - ${tracking.hands === 0 ? 'no hands' : tracking.hands === 1 ? '1 hand' : '2 hands'}`
  return (
    <div className="absolute bottom-3 left-3 flex items-center gap-1.5 rounded-full bg-black/60 px-3 py-1 text-xs font-bold text-white" aria-live="polite">
      {tracking.status === 'loading' ? <Spinner className="h-3 w-3" /> : <Hand className={`h-3.5 w-3.5 ${tracking.hands ? 'text-leaf-500' : 'text-gray-300'}`} />}
      {text}
    </div>
  )
}

export function CameraView({
  videoRef,
  active,
  overlay,
  children,
  canvasRef,
  tracking,
}: {
  videoRef: RefObject<HTMLVideoElement>
  active: boolean
  overlay?: ReactNode
  children?: ReactNode
  /** Hand-skeleton overlay drawn by useHandTracking (mirrored like the video). */
  canvasRef?: RefObject<HTMLCanvasElement>
  tracking?: TrackingStats
}) {
  return (
    <div className="relative aspect-[4/3] w-full overflow-hidden rounded-3xl border-4 border-line bg-black">
      <video ref={videoRef} className={`h-full w-full -scale-x-100 object-cover ${active ? '' : 'hidden'}`} muted playsInline aria-label="Webcam preview" />
      {canvasRef && (
        <canvas ref={canvasRef} className={`pointer-events-none absolute inset-0 h-full w-full -scale-x-100 object-cover ${active ? '' : 'hidden'}`} aria-hidden="true" />
      )}
      {active && tracking && <TrackingBadge tracking={tracking} />}
      {!active && (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 overflow-y-auto p-4 text-center text-white sm:gap-3 sm:p-6 [&>svg]:shrink-0">
          {overlay ?? (
            <>
              <Camera className="h-12 w-12 text-brand-400" />
              <p className="text-lg font-black">Live Camera Ready</p>
            </>
          )}
        </div>
      )}
      {children}
    </div>
  )
}

export function CameraError({ message }: { message: string }) {
  return (
    <div className="flex items-start gap-2 rounded-2xl border-2 border-red-200 bg-red-50 px-4 py-3 text-sm font-bold text-red-700" role="alert">
      <CameraOff className="h-4 w-4 shrink-0" /> {message}
    </div>
  )
}

export function ConfidenceMeter({ value, threshold = 0.6 }: { value: number; threshold?: number }) {
  const pctValue = Math.round(Math.max(0, Math.min(1, value)) * 100)
  const color = value >= threshold ? 'bg-leaf-500' : value >= threshold / 2 ? 'bg-sun-500' : 'bg-red-400'
  return (
    <div>
      <div className="relative h-4 w-full overflow-hidden rounded-full bg-gray-200" role="meter" aria-valuenow={pctValue} aria-valuemin={0} aria-valuemax={100} aria-label="Confidence">
        <div className={`h-full rounded-full transition-all duration-300 ${color}`} style={{ width: `${pctValue}%` }} />
        <div className="absolute inset-y-0 w-0.5 bg-ink-700/60" style={{ left: `${threshold * 100}%` }} title={`Acceptance threshold ${Math.round(threshold * 100)}%`} />
      </div>
      <p className="mt-2 text-center text-2xl font-black">{pctValue}%</p>
    </div>
  )
}

export function VoteDots({ votes, needed = 3, window = 5 }: { votes: number; needed?: number; window?: number }) {
  return (
    <div className="flex items-center gap-1.5" aria-label={`${votes} of ${window} recent frames agree`}>
      {Array.from({ length: window }).map((_, i) => (
        <span key={i} className={`h-3 w-3 rounded-full ${i < votes ? (votes >= needed ? 'bg-leaf-500' : 'bg-sun-500') : 'bg-gray-200'}`} />
      ))}
    </div>
  )
}
