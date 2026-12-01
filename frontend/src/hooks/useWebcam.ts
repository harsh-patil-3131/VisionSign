import { useCallback, useEffect, useRef, useState } from 'react'

/** Webcam access + JPEG frame capture (report §3.2.3 step 1: frames encoded as JPEG / base64). */
export function useWebcam() {
  const videoRef = useRef<HTMLVideoElement>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [active, setActive] = useState(false)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const stop = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    if (videoRef.current) videoRef.current.srcObject = null
    setActive(false)
  }, [])

  const start = useCallback(async () => {
    setError(null)
    if (!navigator.mediaDevices?.getUserMedia) {
      setError('This browser does not support camera access. Use a recent Chrome, Edge or Firefox over http://localhost or https.')
      return false
    }
    setStarting(true)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
        audio: false,
      })
      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        await videoRef.current.play().catch(() => undefined)
      }
      setActive(true)
      return true
    } catch (e) {
      const name = (e as DOMException).name
      setError(
        name === 'NotAllowedError'
          ? 'Camera permission was denied. Allow camera access in your browser and try again.'
          : name === 'NotFoundError'
            ? 'No camera was found on this device.'
            : 'Could not start the camera. It may be in use by another application.',
      )
      return false
    } finally {
      setStarting(false)
    }
  }, [])

  /** Capture the current frame as base64 JPEG (without the data: prefix). */
  const capture = useCallback((maxWidth = 480, quality = 0.7): string | null => {
    const video = videoRef.current
    if (!video || !active || video.videoWidth === 0) return null
    const scale = Math.min(1, maxWidth / video.videoWidth)
    const w = Math.round(video.videoWidth * scale)
    const h = Math.round(video.videoHeight * scale)
    if (!canvasRef.current) canvasRef.current = document.createElement('canvas')
    const canvas = canvasRef.current
    canvas.width = w
    canvas.height = h
    const ctx = canvas.getContext('2d')
    if (!ctx) return null
    ctx.drawImage(video, 0, 0, w, h)
    return canvas.toDataURL('image/jpeg', quality).split(',')[1] ?? null
  }, [active])

  useEffect(() => stop, [stop])

  return { videoRef, active, starting, error, start, stop, capture }
}
