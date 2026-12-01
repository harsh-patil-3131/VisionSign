import { useCallback, useEffect, useRef } from 'react'

/**
 * Sends webcam frames at up to `fps` (2-5 FPS, report §4.2) but keeps at most one frame "in flight":
 * the next frame is only sent after the server answered the previous one. With a slow model
 * (Ollama on CPU: 3-10 s/frame) this avoids building a backlog.
 */
export function useFrameLoop(opts: {
  enabled: boolean
  fps: number
  capture: () => string | null
  send: (payload: Record<string, unknown>) => boolean
  timeoutMs?: number
}) {
  const { enabled, fps, capture, send, timeoutMs = 30_000 } = opts
  const inFlight = useRef(false)
  const sentAt = useRef(0)
  const sentCount = useRef(0)

  const received = useCallback(() => {
    inFlight.current = false
  }, [])

  useEffect(() => {
    if (!enabled) {
      inFlight.current = false
      return
    }
    const id = window.setInterval(() => {
      const now = Date.now()
      if (inFlight.current && now - sentAt.current < timeoutMs) return
      const frame = capture()
      if (!frame) return
      if (send({ type: 'frame', data: frame })) {
        inFlight.current = true
        sentAt.current = now
        sentCount.current += 1
      }
    }, Math.round(1000 / Math.min(5, Math.max(1, fps))))
    return () => window.clearInterval(id)
  }, [enabled, fps, capture, send, timeoutMs])

  return { received, sentCount }
}
