import { useCallback, useEffect, useRef } from 'react'
import type { KeypointFrame } from '../lib/handTracking'
import type { RecognitionInput } from '../lib/types'
import { useFrameLoop } from './useFrameLoop'
import { useHandTracking } from './useHandTracking'
import type { useSignSocket } from './useSignSocket'
import type { useWebcam } from './useWebcam'

/**
 * Connects the camera to a recognition WebSocket in the way the active recogniser needs:
 * - "keypoints" (LSTM / mock): MediaPipe runs in the browser and every tracked frame (~30 FPS) is sent as
 *   coordinates. This is the real-time path.
 * - "frames" (Ollama llava): JPEG frames at 2-5 FPS, one in flight at a time.
 * Hand tracking (and the skeleton overlay) runs whenever the camera is on, in both modes.
 */
export function useLiveRecognition(opts: {
  cam: ReturnType<typeof useWebcam>
  socket: ReturnType<typeof useSignSocket>
  enabled: boolean
  input: RecognitionInput
  fps: number
}) {
  const { cam, socket, enabled, input, fps } = opts
  const live = enabled && cam.active && socket.status === 'connected'
  const sendKeypoints = useRef(false)
  useEffect(() => {
    sendKeypoints.current = live && input === 'keypoints'
  }, [live, input])

  const { sendLive } = socket
  const onFrame = useCallback(
    (kp: KeypointFrame) => {
      if (sendKeypoints.current) sendLive({ type: 'keypoints', ...kp })
    },
    [sendLive],
  )
  const tracking = useHandTracking({ videoRef: cam.videoRef, active: cam.active, onFrame })
  const loop = useFrameLoop({ enabled: live && input === 'frames', fps, capture: cam.capture, send: socket.send })
  return { tracking, received: loop.received }
}
