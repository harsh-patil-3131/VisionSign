import { ChevronLeft, ChevronRight, Film, Image as ImageIcon, Pause, Play, Shapes } from 'lucide-react'
import { lazy, Suspense, useEffect, useState } from 'react'
import type { Asset, FingerspellLetter, VocabDetail } from '../lib/types'
import { Spinner } from './ui'

const AnimationPlayer = lazy(() => import('./AnimationPlayer'))

export function pickAsset(assets: Asset[], kind: Asset['kind']) {
  return assets.find((a) => a.kind === kind)
}

function VideoPlayer({ asset, onEnd, autoPlay }: { asset: Asset; onEnd?: () => void; autoPlay?: boolean }) {
  return (
    // preload=metadata: only the header is downloaded until the user presses play (fast page loads)
    <video
      key={asset.url}
      src={asset.url}
      className="aspect-video w-full rounded-2xl bg-black"
      controls
      playsInline
      muted
      preload={autoPlay ? 'auto' : 'metadata'}
      autoPlay={autoPlay}
      onEnded={onEnd}
    >
      Your browser cannot play this video.
    </video>
  )
}

export function AnimationSlot(props: { url: string; autoPlay?: boolean; onEnd?: () => void; size?: number }) {
  return (
    <Suspense
      fallback={
        <div className="flex h-[280px] items-center justify-center">
          <Spinner className="h-6 w-6 text-brand-500" />
        </div>
      }
    >
      <AnimationPlayer {...props} />
    </Suspense>
  )
}

/** Shows the best available media for one sign, with tabs when several kinds exist. */
export function SignMedia({ sign }: { sign: VocabDetail }) {
  const kinds = (['video', 'animation', 'image'] as const).filter((k) => pickAsset(sign.assets, k))
  const [chosen, setChosen] = useState<(typeof kinds)[number] | undefined>(undefined)
  // Derived during render, so a deleted/added asset can never leave a tab pointing at missing media.
  const tab = chosen && kinds.includes(chosen) ? chosen : kinds[0]
  const setTab = setChosen

  if (!kinds.length || !tab) {
    return (
      <div className="flex flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-line bg-canvas p-8 text-center">
        <Shapes className="h-8 w-8 text-ink-300" />
        <p className="font-bold text-ink-500">No video, animation or image for this sign yet.</p>
        <p className="text-sm font-semibold text-ink-300">{sign.has_instructions ? 'Use the written instructions below.' : 'An administrator can add media from the admin dashboard.'}</p>
      </div>
    )
  }
  const asset = pickAsset(sign.assets, tab)!
  const icon = { video: Film, animation: Shapes, image: ImageIcon }
  return (
    <div className="space-y-3">
      {kinds.length > 1 && (
        <div className="flex gap-2" role="tablist">
          {kinds.map((k) => {
            const Icon = icon[k]
            return (
              <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`flex items-center gap-1 rounded-full border-2 px-3 py-1 text-xs font-extrabold uppercase ${tab === k ? 'border-brand-400 bg-brand-50 text-brand-600' : 'border-line bg-white text-ink-500'}`}>
                <Icon className="h-3.5 w-3.5" /> {k}
              </button>
            )
          })}
        </div>
      )}
      <div className="flex justify-center">
        {tab === 'video' && <VideoPlayer asset={asset} />}
        {tab === 'animation' && <AnimationSlot url={asset.url} autoPlay />}
        {tab === 'image' && <img src={asset.url} alt={`Sign for ${sign.gloss}`} loading="lazy" className="max-h-80 rounded-2xl border-2 border-line object-contain" />}
      </div>
      <p className="text-center text-xs font-semibold text-ink-500">
        Source: {asset.source || 'unknown'} - Licence: {asset.license || 'unknown'}
      </p>
    </div>
  )
}

/** Plays one sign's media and reports when it has finished (used by the sequence player). */
export function SignClip({ sign, onEnd }: { sign: VocabDetail; onEnd: () => void }) {
  const video = pickAsset(sign.assets, 'video')
  const anim = pickAsset(sign.assets, 'animation')
  const image = pickAsset(sign.assets, 'image')
  useEffect(() => {
    if (video || anim) return
    const t = window.setTimeout(onEnd, 2500) // image or text card: show for 2.5 s
    return () => window.clearTimeout(t)
  }, [sign.id, video, anim, onEnd])
  if (video) return <VideoPlayer asset={video} onEnd={onEnd} autoPlay />
  if (anim) return <AnimationSlot url={anim.url} autoPlay onEnd={onEnd} size={260} />
  if (image) return <img src={image.url} alt={`Sign for ${sign.gloss}`} className="max-h-64 rounded-2xl border-2 border-line object-contain" />
  return (
    <div className="flex h-[260px] w-full max-w-[280px] flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-line bg-canvas p-4 text-center">
      <p className="text-3xl font-black text-brand-500">{sign.gloss}</p>
      <p className="text-sm font-semibold text-ink-500">{sign.meaning}</p>
      <p className="text-xs font-bold text-ink-300">No media yet - see the dictionary for instructions.</p>
    </div>
  )
}

/** Fingerspelling: shows each letter with its handshape, one after another. */
export function FingerspellPlayer({ word, letters, autoPlay = true, onEnd }: { word: string; letters: FingerspellLetter[]; autoPlay?: boolean; onEnd?: () => void }) {
  const [i, setI] = useState(0)
  const [playing, setPlaying] = useState(autoPlay)
  const [ms, setMs] = useState(1100)
  useEffect(() => {
    setI(0)
    setPlaying(autoPlay)
  }, [word, autoPlay])
  useEffect(() => {
    if (!playing) return
    const t = window.setTimeout(() => {
      if (i + 1 < letters.length) setI(i + 1)
      else {
        setPlaying(false)
        onEnd?.()
      }
    }, ms)
    return () => window.clearTimeout(t)
  }, [i, playing, ms, letters.length, onEnd])
  const cur = letters[i]
  if (!cur) return null
  const img = pickAsset(cur.assets, 'image')
  return (
    <div className="flex w-full max-w-[320px] flex-col items-center gap-3">
      <p className="text-xs font-extrabold uppercase tracking-wider text-ink-500">Fingerspelling "{word.toUpperCase()}"</p>
      <div className="flex h-[200px] w-full flex-col items-center justify-center rounded-2xl border-2 border-line bg-canvas p-4 text-center">
        {img ? <img src={img.url} alt={`Letter ${cur.char}`} className="max-h-28 object-contain" /> : <p className="text-7xl font-black text-brand-500">{cur.char}</p>}
        <p className="mt-2 text-sm font-bold text-ink-700">{cur.handshape || 'No handshape description'}</p>
      </div>
      <div className="flex flex-wrap justify-center gap-1" aria-label="Letters">
        {letters.map((l, idx) => (
          <button key={idx} type="button" onClick={() => { setI(idx); setPlaying(false) }} className={`h-8 w-8 rounded-lg text-sm font-black ${idx === i ? 'bg-brand-500 text-white' : 'bg-gray-100 text-ink-700'}`}>
            {l.char}
          </button>
        ))}
      </div>
      <div className="flex items-center gap-2">
        <button type="button" className="rounded-xl border-2 border-line bg-white p-2" onClick={() => { setI(Math.max(0, i - 1)); setPlaying(false) }} aria-label="Previous letter">
          <ChevronLeft className="h-4 w-4" />
        </button>
        <button type="button" className="rounded-xl border-2 border-line bg-white p-2" onClick={() => { if (!playing && i === letters.length - 1) setI(0); setPlaying(!playing) }} aria-label={playing ? 'Pause' : 'Play'}>
          {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
        </button>
        <button type="button" className="rounded-xl border-2 border-line bg-white p-2" onClick={() => { setI(Math.min(letters.length - 1, i + 1)); setPlaying(false) }} aria-label="Next letter">
          <ChevronRight className="h-4 w-4" />
        </button>
        <select className="rounded-lg border-2 border-line bg-white px-1 py-1 text-xs font-bold" value={ms} onChange={(e) => setMs(Number(e.target.value))} aria-label="Letter speed">
          <option value={1600}>Slow</option>
          <option value={1100}>Normal</option>
          <option value={700}>Fast</option>
        </select>
      </div>
    </div>
  )
}
