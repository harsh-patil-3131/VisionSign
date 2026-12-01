/**
 * Real-time hand + body tracking in the browser with MediaPipe Tasks for Web (HandLandmarker + PoseLandmarker).
 *
 * - Runs on the user's device (GPU via WebGL when available, otherwise CPU) at up to 30 FPS.
 * - Only the landmark coordinates are sent to the server (~2 KB per frame), never the video.
 * - The WASM runtime is bundled from node_modules, so it works offline. The two model files are loaded from
 *   /models (run `npm run fetch-models` once for offline use) and otherwise from Google's model CDN.
 */
import type { HandLandmarker, NormalizedLandmark, PoseLandmarker } from '@mediapipe/tasks-vision'
import wasmBinaryPath from '@mediapipe/tasks-vision/vision_wasm_internal.wasm?url'
import wasmLoaderPath from '@mediapipe/tasks-vision/vision_wasm_internal.js?url'

const MODELS = {
  hand: {
    local: '/models/hand_landmarker.task',
    remote: 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task',
  },
  pose: {
    local: '/models/pose_landmarker_lite.task',
    remote: 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task',
  },
}

/** One frame in the server's keypoint format (report Eq. 5.1 without the face mesh). */
export interface KeypointFrame {
  pose: number[] | null // 33 x (x, y, z, visibility)
  left: number[] | null // 21 x (x, y, z)
  right: number[] | null // 21 x (x, y, z)
}

export interface TrackingResult {
  hands: { landmarks: NormalizedLandmark[]; side: 'Left' | 'Right' }[]
  pose: NormalizedLandmark[] | null
  keypoints: KeypointFrame
}

export interface Tracker {
  hand: HandLandmarker
  pose: PoseLandmarker
  delegate: 'GPU' | 'CPU'
  modelSource: 'local' | 'remote'
}

let trackerPromise: Promise<Tracker> | null = null

async function modelPath(m: { local: string; remote: string }): Promise<{ path: string; local: boolean }> {
  try {
    const r = await fetch(m.local, { method: 'HEAD' })
    // the dev server answers unknown paths with index.html, so check the content type too
    if (r.ok && !(r.headers.get('content-type') ?? '').includes('text/html')) return { path: m.local, local: true }
  } catch {
    /* fall through to the CDN */
  }
  return { path: m.remote, local: false }
}

async function create(): Promise<Tracker> {
  const vision = await import('@mediapipe/tasks-vision')
  const fileset = { wasmLoaderPath, wasmBinaryPath }
  const [handModel, poseModel] = await Promise.all([modelPath(MODELS.hand), modelPath(MODELS.pose)])
  const build = async (delegate: 'GPU' | 'CPU') => {
    const hand = await vision.HandLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: handModel.path, delegate },
      runningMode: 'VIDEO',
      numHands: 2,
      minHandDetectionConfidence: 0.5,
      minHandPresenceConfidence: 0.5,
      minTrackingConfidence: 0.5,
    })
    const pose = await vision.PoseLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: poseModel.path, delegate },
      runningMode: 'VIDEO',
      numPoses: 1,
    })
    return { hand, pose, delegate, modelSource: handModel.local && poseModel.local ? 'local' : 'remote' } as Tracker
  }
  try {
    return await build('GPU')
  } catch {
    return await build('CPU') // no WebGL2: slower, but still real time on most laptops
  }
}

/** Loads the models once and shares them between pages. */
export function loadTracker(): Promise<Tracker> {
  if (!trackerPromise) {
    trackerPromise = create().catch((e) => {
      trackerPromise = null // allow a retry
      throw e
    })
  }
  return trackerPromise
}

const r4 = (v: number) => Math.round(v * 10000) / 10000

let lastTimestamp = 0

export function detect(tracker: Tracker, video: HTMLVideoElement, timestamp: number): TrackingResult {
  // MediaPipe VIDEO mode needs strictly increasing timestamps across every caller of the shared tracker
  const ts = Math.max(timestamp, lastTimestamp + 1)
  lastTimestamp = ts
  const h = tracker.hand.detectForVideo(video, ts)
  const p = tracker.pose.detectForVideo(video, ts)
  const hands = h.landmarks.map((landmarks, i) => ({
    landmarks,
    side: (h.handedness[i]?.[0]?.categoryName === 'Left' ? 'Left' : 'Right') as 'Left' | 'Right',
  }))
  const pose = p.landmarks[0] ?? null
  const keypoints: KeypointFrame = { pose: null, left: null, right: null }
  if (pose) keypoints.pose = pose.flatMap((l) => [r4(l.x), r4(l.y), r4(l.z), r4(l.visibility ?? 0)])
  for (const hand of hands) {
    const flat = hand.landmarks.flatMap((l) => [r4(l.x), r4(l.y), r4(l.z)])
    if (hand.side === 'Left' && !keypoints.left) keypoints.left = flat
    else if (!keypoints.right) keypoints.right = flat
    else keypoints.left ??= flat
  }
  return { hands, pose, keypoints }
}

// ---------------------------------------------------------------- drawing

/** Finger chains from the wrist (0) to each fingertip, MediaPipe hand landmark indices. */
const FINGERS: { chain: number[]; color: string }[] = [
  { chain: [0, 1, 2, 3, 4], color: '#ff9600' }, // thumb
  { chain: [0, 5, 6, 7, 8], color: '#ffc800' }, // index
  { chain: [9, 10, 11, 12], color: '#58cc02' }, // middle
  { chain: [13, 14, 15, 16], color: '#1cb0f6' }, // ring
  { chain: [0, 17, 18, 19, 20], color: '#ce82ff' }, // pinky
]
const PALM = [5, 9, 13, 17]
const TIPS = new Set([4, 8, 12, 16, 20])
/** Upper body only: shoulders, arms and hips (pose landmark indices). */
const BODY: [number, number][] = [
  [11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24], [23, 24],
]

function line(ctx: CanvasRenderingContext2D, pts: { x: number; y: number }[], w: number, h: number) {
  ctx.beginPath()
  pts.forEach((p, i) => (i ? ctx.lineTo(p.x * w, p.y * h) : ctx.moveTo(p.x * w, p.y * h)))
  ctx.stroke()
}

/** Draws the "connected dots" skeleton: glowing coloured finger bones and white joints. */
export function drawTracking(ctx: CanvasRenderingContext2D, result: TrackingResult, w: number, h: number) {
  ctx.clearRect(0, 0, w, h)
  const unit = Math.max(1.5, w / 320)
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'

  if (result.pose) {
    const pose = result.pose
    ctx.strokeStyle = 'rgba(255,255,255,0.55)'
    ctx.lineWidth = unit * 1.6
    ctx.shadowBlur = 0
    for (const [a, b] of BODY) {
      if ((pose[a]?.visibility ?? 0) > 0.5 && (pose[b]?.visibility ?? 0) > 0.5) line(ctx, [pose[a], pose[b]], w, h)
    }
    ctx.fillStyle = 'rgba(255,255,255,0.8)'
    for (const i of [11, 12, 13, 14, 15, 16]) {
      const p = pose[i]
      if (!p || (p.visibility ?? 0) < 0.5) continue
      ctx.beginPath()
      ctx.arc(p.x * w, p.y * h, unit * 2.2, 0, Math.PI * 2)
      ctx.fill()
    }
  }

  for (const hand of result.hands) {
    const lm = hand.landmarks
    // palm outline
    ctx.shadowColor = 'rgba(255,255,255,0.6)'
    ctx.shadowBlur = unit * 4
    ctx.strokeStyle = 'rgba(255,255,255,0.9)'
    ctx.lineWidth = unit * 2.2
    line(ctx, PALM.map((i) => lm[i]), w, h)
    // fingers, each in its own colour
    for (const f of FINGERS) {
      ctx.shadowColor = f.color
      ctx.strokeStyle = f.color
      ctx.lineWidth = unit * 3
      line(ctx, f.chain.map((i) => lm[i]), w, h)
    }
    // joints
    ctx.shadowBlur = unit * 3
    lm.forEach((p, i) => {
      const finger = FINGERS.find((f) => f.chain.includes(i) && (i !== 0 || f === FINGERS[0]))
      const r = i === 0 ? unit * 4.2 : TIPS.has(i) ? unit * 3.8 : unit * 2.8
      ctx.shadowColor = finger?.color ?? '#ffffff'
      ctx.beginPath()
      ctx.arc(p.x * w, p.y * h, r, 0, Math.PI * 2)
      ctx.fillStyle = '#ffffff'
      ctx.fill()
      ctx.lineWidth = unit * 1.4
      ctx.strokeStyle = finger?.color ?? '#1cb0f6'
      ctx.stroke()
    })
  }
  ctx.shadowBlur = 0
}
