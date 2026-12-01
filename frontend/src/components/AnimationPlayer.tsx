import { Pause, Play, RotateCcw } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import type { AnimHand, Animation } from '../lib/types'
import { Spinner } from './ui'

/**
 * Canvas player for "visionsign-anim/1" skeleton animations (100x100 space, signer facing the viewer:
 * the signer's right/dominant hand is drawn in blue on the viewer's left, the left hand in yellow).
 * Animations are small JSON files, fetched once and cached in memory.
 */

const cache = new Map<string, Promise<Animation>>()

export function loadAnimation(url: string): Promise<Animation> {
  let p = cache.get(url)
  if (!p) {
    p = fetch(url).then((r) => {
      if (!r.ok) throw new Error(`Animation not found (${r.status})`)
      return r.json() as Promise<Animation>
    })
    p.catch(() => cache.delete(url))
    cache.set(url, p)
  }
  return p
}

const SHOULDER_R = { x: 36, y: 42 }
const SHOULDER_L = { x: 64, y: 42 }
const UPPER = 21
const LOWER = 22
const COLORS = { right: '#1cb0f6', left: '#e5a800', body: '#e6f4fd', outline: '#1179b0' }

function lerp(a: number, b: number, u: number) {
  return a + (b - a) * u
}

function handAt(frames: Animation['keyframes'], t: number, side: 'right' | 'left'): AnimHand | null {
  if (t <= frames[0].t) return frames[0][side]
  for (let i = 1; i < frames.length; i++) {
    const a = frames[i - 1]
    const b = frames[i]
    if (t <= b.t) {
      const ha = a[side]
      const hb = b[side]
      const u = (t - a.t) / (b.t - a.t)
      if (!ha || !hb) return u < 0.5 ? ha : hb
      return {
        x: lerp(ha.x, hb.x, u),
        y: lerp(ha.y, hb.y, u),
        rot: lerp(ha.rot ?? 0, hb.rot ?? 0, u),
        shape: u < 0.5 ? ha.shape : hb.shape,
      }
    }
  }
  return frames[frames.length - 1][side]
}

/** Two-bone inverse kinematics: elbow position for a given shoulder and wrist. */
function elbow(sh: { x: number; y: number }, w: { x: number; y: number }, outward: number) {
  const dx = w.x - sh.x
  const dy = w.y - sh.y
  const d = Math.min(Math.hypot(dx, dy), UPPER + LOWER - 0.01)
  const a = Math.atan2(dy, dx)
  const cos = (UPPER * UPPER + d * d - LOWER * LOWER) / (2 * UPPER * d || 1)
  const off = Math.acos(Math.max(-1, Math.min(1, cos)))
  const ang = a + off * outward
  return { x: sh.x + UPPER * Math.cos(ang), y: sh.y + UPPER * Math.sin(ang) }
}

function drawHand(ctx: CanvasRenderingContext2D, h: AnimHand, color: string) {
  ctx.save()
  ctx.translate(h.x, h.y)
  ctx.rotate(((h.rot ?? 0) * Math.PI) / 180)
  ctx.fillStyle = color
  ctx.strokeStyle = color
  ctx.lineWidth = 1.6
  ctx.lineCap = 'round'
  const fist = (r = 4) => {
    ctx.beginPath()
    ctx.arc(0, 0, r, 0, Math.PI * 2)
    ctx.fill()
  }
  const line = (x1: number, y1: number, x2: number, y2: number) => {
    ctx.beginPath()
    ctx.moveTo(x1, y1)
    ctx.lineTo(x2, y2)
    ctx.stroke()
  }
  switch (h.shape) {
    case 'flat':
      ctx.beginPath()
      ctx.roundRect(-3, -9, 6, 12, 2.5)
      ctx.fill()
      break
    case 'fist':
      fist(4.2)
      break
    case 'a':
      fist(4)
      line(-3.5, 0, -3.5, -6)
      break
    case 'thumb':
      fist(4)
      line(0, -3, 0, -9)
      break
    case 'point':
      fist(3.4)
      line(0, -2, 0, -10)
      break
    case 'o':
      ctx.beginPath()
      ctx.arc(0, -2, 4, 0, Math.PI * 2)
      ctx.stroke()
      break
    case 'c':
      ctx.beginPath()
      ctx.arc(0, -2, 4.5, Math.PI * 0.25, Math.PI * 1.75)
      ctx.stroke()
      break
    case 'v':
      fist(3)
      line(0, -1, -3.5, -10)
      line(0, -1, 3.5, -10)
      break
    case 'w':
      fist(3)
      line(0, -1, -4, -9)
      line(0, -1, 0, -10)
      line(0, -1, 4, -9)
      break
    case 'y':
      fist(3)
      line(0, 0, -7, -5)
      line(0, 0, 7, -5)
      break
    case 'x':
      fist(3)
      ctx.beginPath()
      ctx.arc(0, -6, 3, Math.PI, Math.PI * 2.2)
      ctx.stroke()
      break
    case 'bent':
      ctx.beginPath()
      ctx.roundRect(-3, -5, 6, 8, 2)
      ctx.fill()
      line(-2, -5, 5, -7)
      line(2, -5, 7, -5)
      break
    case 'five':
      fist(3)
      for (const a of [-60, -30, 0, 30, 60]) {
        const r = (a * Math.PI) / 180
        line(0, 0, 9 * Math.sin(r), -9 * Math.cos(r))
      }
      break
    default:
      fist(3)
  }
  ctx.restore()
}

function drawFrame(ctx: CanvasRenderingContext2D, anim: Animation, t: number, scale: number) {
  ctx.setTransform(scale, 0, 0, scale, 0, 0)
  ctx.clearRect(0, 0, 100, 100)
  ctx.fillStyle = '#f7f8fc'
  ctx.fillRect(0, 0, 100, 100)
  // body
  ctx.fillStyle = COLORS.body
  ctx.strokeStyle = COLORS.outline
  ctx.lineWidth = 0.8
  ctx.beginPath()
  ctx.moveTo(33, 44)
  ctx.quadraticCurveTo(50, 36, 67, 44)
  ctx.lineTo(62, 100)
  ctx.lineTo(38, 100)
  ctx.closePath()
  ctx.fill()
  ctx.stroke()
  ctx.beginPath()
  ctx.arc(50, 22, 10, 0, Math.PI * 2)
  ctx.fill()
  ctx.stroke()
  // simple face so orientation is clear
  ctx.fillStyle = COLORS.outline
  ctx.beginPath()
  ctx.arc(46.5, 20, 0.9, 0, Math.PI * 2)
  ctx.arc(53.5, 20, 0.9, 0, Math.PI * 2)
  ctx.fill()
  ctx.beginPath()
  ctx.arc(50, 25, 3, 0.15 * Math.PI, 0.85 * Math.PI)
  ctx.stroke()

  for (const side of ['left', 'right'] as const) {
    const h = handAt(anim.keyframes, t, side)
    if (!h) continue
    const sh = side === 'right' ? SHOULDER_R : SHOULDER_L
    const el = elbow(sh, h, side === 'right' ? 1 : -1)
    ctx.strokeStyle = side === 'right' ? COLORS.right : COLORS.left
    ctx.globalAlpha = 0.85
    ctx.lineWidth = 3.2
    ctx.lineCap = 'round'
    ctx.lineJoin = 'round'
    ctx.beginPath()
    ctx.moveTo(sh.x, sh.y)
    ctx.lineTo(el.x, el.y)
    ctx.lineTo(h.x, h.y)
    ctx.stroke()
    ctx.globalAlpha = 1
    drawHand(ctx, h, side === 'right' ? COLORS.right : COLORS.left)
  }
}

export default function AnimationPlayer({
  url,
  autoPlay = true,
  loop = false,
  onEnd,
  size = 280,
}: {
  url: string
  autoPlay?: boolean
  loop?: boolean
  onEnd?: () => void
  size?: number
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [anim, setAnim] = useState<Animation | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [playing, setPlaying] = useState(autoPlay)
  const [speed, setSpeed] = useState(1)
  const [progress, setProgress] = useState(0)
  const timeRef = useRef(0)
  const endRef = useRef(onEnd)

  useEffect(() => {
    endRef.current = onEnd
  }, [onEnd])

  useEffect(() => {
    let alive = true
    setAnim(null)
    setError(null)
    timeRef.current = 0
    loadAnimation(url)
      .then((a) => alive && setAnim(a))
      .catch((e: Error) => alive && setError(e.message))
    return () => {
      alive = false
    }
  }, [url])

  useEffect(() => {
    setPlaying(autoPlay)
  }, [url, autoPlay])

  const render = useCallback(() => {
    const canvas = canvasRef.current
    if (!canvas || !anim) return
    const dpr = window.devicePixelRatio || 1
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    drawFrame(ctx, anim, timeRef.current, (size * dpr) / 100)
  }, [anim, size])

  useEffect(() => {
    if (!anim) return
    render()
    if (!playing) return
    const duration = anim.keyframes[anim.keyframes.length - 1].t
    let last = performance.now()
    let raf = 0
    const tick = (now: number) => {
      timeRef.current += ((now - last) / 1000) * speed
      last = now
      if (timeRef.current >= duration) {
        if (loop) timeRef.current = 0
        else {
          timeRef.current = duration
          render()
          setProgress(1)
          setPlaying(false)
          endRef.current?.()
          return
        }
      }
      render()
      setProgress(duration ? timeRef.current / duration : 1)
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [anim, playing, speed, loop, render])

  const dpr = typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1
  return (
    <div className="flex flex-col items-center gap-2">
      <div className="relative overflow-hidden rounded-2xl border-2 border-line" style={{ width: size, height: size, maxWidth: '100%' }}>
        <canvas
          ref={canvasRef}
          width={size * dpr}
          height={size * dpr}
          style={{ width: '100%', height: '100%' }}
          role="img"
          aria-label={anim?.sign ? `Animation of the sign ${anim.sign}` : 'Sign animation'}
        />
        {!anim && !error && (
          <div className="absolute inset-0 flex items-center justify-center bg-canvas">
            <Spinner className="h-6 w-6 text-brand-500" />
          </div>
        )}
        {error && <div className="absolute inset-0 flex items-center justify-center bg-canvas p-3 text-center text-sm font-bold text-red-600">{error}</div>}
      </div>
      <div className="flex w-full max-w-[280px] items-center gap-2">
        <button
          type="button"
          className="rounded-xl border-2 border-line bg-white p-2 text-ink-700 hover:bg-gray-50"
          onClick={() => {
            if (!playing && progress >= 1) timeRef.current = 0
            setPlaying((p) => !p)
          }}
          aria-label={playing ? 'Pause animation' : 'Play animation'}
          disabled={!anim}
        >
          {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </button>
        <button
          type="button"
          className="rounded-xl border-2 border-line bg-white p-2 text-ink-700 hover:bg-gray-50"
          onClick={() => {
            timeRef.current = 0
            setProgress(0)
            setPlaying(true)
          }}
          aria-label="Replay animation"
          disabled={!anim}
        >
          <RotateCcw className="h-4 w-4" />
        </button>
        <div className="h-2 flex-1 overflow-hidden rounded-full bg-gray-200">
          <div className="h-full bg-brand-500" style={{ width: `${Math.round(progress * 100)}%` }} />
        </div>
        <select className="rounded-lg border-2 border-line bg-white px-1 py-1 text-xs font-bold" value={speed} onChange={(e) => setSpeed(Number(e.target.value))} aria-label="Playback speed">
          {[0.5, 0.75, 1, 1.5].map((s) => (
            <option key={s} value={s}>
              {s}x
            </option>
          ))}
        </select>
      </div>
      {anim?.schematic && <p className="max-w-[280px] text-center text-[11px] font-semibold text-ink-500">Schematic animation: approximate hand position, path and shape. Not verified by an ASL expert.</p>}
    </div>
  )
}
