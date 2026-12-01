import { useEffect, useRef, useState, type RefObject } from 'react'
import { detect, drawTracking, loadTracker, type KeypointFrame, type TrackingResult } from '../lib/handTracking'

/** Same cap for live recognition and for recording training data, so the LSTM sees the same frame rate. */
export const TRACKING_MAX_FPS = 30

export type TrackingStatus = 'idle' | 'loading' | 'ready' | 'error'

export interface TrackingStats {
  status: TrackingStatus
  error: string | null
  fps: number
  hands: number
  delegate: 'GPU' | 'CPU' | null
  modelSource: 'local' | 'remote' | null
}

/**
 * Runs MediaPipe hand + pose tracking on every new video frame (up to 30 FPS) while the camera is active,
 * draws the hand skeleton on `canvasRef`, and calls `onFrame` with the keypoints of each processed frame.
 */
export function useHandTracking(opts: {
  videoRef: RefObject<HTMLVideoElement>
  active: boolean
  onFrame?: (keypoints: KeypointFrame, result: TrackingResult) => void
}) {
  const { videoRef, active, onFrame } = opts
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const onFrameRef = useRef(onFrame)
  const [stats, setStats] = useState<TrackingStats>({ status: 'idle', error: null, fps: 0, hands: 0, delegate: null, modelSource: null })

  useEffect(() => {
    onFrameRef.current = onFrame
  }, [onFrame])

  useEffect(() => {
    if (!active) {
      const c = canvasRef.current
      c?.getContext('2d')?.clearRect(0, 0, c.width, c.height)
      setStats((s) => ({ ...s, fps: 0, hands: 0 }))
      return
    }
    let cancelled = false
    let raf = 0
    let lastRun = 0
    let lastVideoTime = -1
    let frames = 0
    let windowStart = performance.now()
    let hands = 0

    setStats((s) => ({ ...s, status: s.status === 'ready' ? 'ready' : 'loading', error: null }))
    loadTracker()
      .then((tracker) => {
        if (cancelled) return
        setStats((s) => ({ ...s, status: 'ready', delegate: tracker.delegate, modelSource: tracker.modelSource }))
        const tick = () => {
          if (cancelled) return
          raf = requestAnimationFrame(tick)
          const video = videoRef.current
          const canvas = canvasRef.current
          if (!video || video.readyState < 2 || video.videoWidth === 0) return
          const now = performance.now()
          if (now - lastRun < 1000 / TRACKING_MAX_FPS - 2 || video.currentTime === lastVideoTime) return
          lastRun = now
          lastVideoTime = video.currentTime
          let result: TrackingResult
          try {
            result = detect(tracker, video, now)
          } catch {
            return // a dropped frame (e.g. while the camera restarts)
          }
          if (canvas) {
            if (canvas.width !== video.videoWidth || canvas.height !== video.videoHeight) {
              canvas.width = video.videoWidth
              canvas.height = video.videoHeight
            }
            const ctx = canvas.getContext('2d')
            if (ctx) drawTracking(ctx, result, canvas.width, canvas.height)
          }
          hands = result.hands.length
          onFrameRef.current?.(result.keypoints, result)
          frames += 1
          if (now - windowStart >= 500) {
            const fps = Math.round((frames * 1000) / (now - windowStart))
            frames = 0
            windowStart = now
            setStats((s) => (s.fps === fps && s.hands === hands ? s : { ...s, fps, hands }))
          }
        }
        raf = requestAnimationFrame(tick)
      })
      .catch(() => {
        if (!cancelled)
          setStats((s) => ({
            ...s,
            status: 'error',
            error: 'Hand tracking could not start (the MediaPipe models could not be loaded). Check the internet connection, or run "npm run fetch-models" once for offline use.',
          }))
      })
    return () => {
      cancelled = true
      cancelAnimationFrame(raf)
    }
  }, [active, videoRef])

  return { canvasRef, ...stats }
}
