// Downloads the two MediaPipe model files into public/models so hand tracking also works offline
// (for example during a demo without internet). Run once:  npm run fetch-models
// Without them the app loads the same files from Google's model CDN.
import { mkdir, stat, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const OUT = join(dirname(fileURLToPath(import.meta.url)), '..', 'public', 'models')
const MODELS = {
  'hand_landmarker.task': 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task',
  'pose_landmarker_lite.task': 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task',
}

await mkdir(OUT, { recursive: true })
for (const [name, url] of Object.entries(MODELS)) {
  const file = join(OUT, name)
  try {
    if ((await stat(file)).size > 0) {
      console.log(`already present: public/models/${name}`)
      continue
    }
  } catch {
    /* not downloaded yet */
  }
  process.stdout.write(`downloading ${name} ... `)
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`)
  const data = Buffer.from(await res.arrayBuffer())
  await writeFile(file, data)
  console.log(`${(data.length / 1e6).toFixed(1)} MB`)
}
console.log('Done. Restart "npm run dev" if it is running.')
