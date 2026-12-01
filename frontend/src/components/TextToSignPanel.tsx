import { ChevronLeft, ChevronRight, Languages, Mic, MicOff, Play, Plus, X } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { useSpeechInput } from '../hooks/useSpeechInput'
import { ApiError, api } from '../lib/api'
import type { Phrase, TextToSignResult, TranslationToken } from '../lib/types'
import { FingerspellPlayer, SignClip } from './SignMedia'
import { ErrorBox, Spinner } from './ui'

const TOKEN_STYLE: Record<TranslationToken['type'], string> = {
  sign: 'border-brand-200 bg-brand-50 text-brand-700',
  fingerspell: 'border-purple-200 bg-purple-50 text-purple-700',
  skipped: 'border-line bg-gray-50 text-ink-300 line-through',
  unsupported: 'border-red-200 bg-red-50 text-red-600',
}

function tokenTitle(t: TranslationToken): string {
  if (t.type === 'sign') return t.sign.meaning
  if (t.type === 'fingerspell') return 'Fingerspelled (not in the vocabulary)'
  return t.reason
}

/** Plays the signs / fingerspelled words of a translation one after another. */
export function SignSequencePlayer({ result }: { result: TextToSignResult }) {
  const playable = useMemo(() => result.tokens.map((t, i) => ({ t, i })).filter(({ t }) => t.type === 'sign' || t.type === 'fingerspell'), [result])
  const [pos, setPos] = useState(0)
  const [auto, setAuto] = useState(true)
  useEffect(() => {
    setPos(0)
    setAuto(true)
  }, [result])
  const next = useCallback(() => {
    if (!auto) return
    setPos((p) => (p + 1 < playable.length ? p + 1 : p))
  }, [auto, playable.length])

  if (!playable.length) return <p className="font-semibold text-ink-500">Nothing to sign: no known words or letters in this text.</p>
  // pos can briefly point past a new, shorter result before the reset effect runs: clamp it
  const safe = Math.min(pos, playable.length - 1)
  const cur = playable[safe].t
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2" aria-label="Translation">
        {result.tokens.map((t, i) => {
          const pIdx = playable.findIndex((p) => p.i === i)
          const active = pIdx === safe
          return (
            <button
              key={i}
              type="button"
              disabled={pIdx < 0}
              title={tokenTitle(t)}
              onClick={() => { setPos(pIdx); setAuto(false) }}
              className={`rounded-xl border-2 px-3 py-1 text-sm font-black ${TOKEN_STYLE[t.type]} ${active ? 'ring-4 ring-brand-200' : ''}`}
            >
              {t.type === 'sign' ? t.sign.label : t.type === 'fingerspell' ? `fs-${t.text.toUpperCase()}` : t.text}
            </button>
          )
        })}
      </div>
      <div className="flex min-h-[300px] flex-col items-center justify-center gap-2">
        <p className="text-xs font-extrabold uppercase tracking-wider text-ink-500">
          {safe + 1} / {playable.length}
        </p>
        {cur.type === 'sign' && (
          <>
            <p className="text-2xl font-black">{cur.sign.gloss}</p>
            <SignClip key={`${result.input}-${safe}`} sign={cur.sign} onEnd={next} />
          </>
        )}
        {cur.type === 'fingerspell' && <FingerspellPlayer key={`${result.input}-${safe}`} word={cur.text} letters={cur.letters} onEnd={next} />}
      </div>
      <div className="flex flex-wrap items-center justify-center gap-2">
        <button type="button" className="btn btn-ghost !px-3 !py-2" onClick={() => { setPos(Math.max(0, safe - 1)); setAuto(false) }} disabled={safe === 0} aria-label="Previous sign">
          <ChevronLeft className="h-4 w-4" />
        </button>
        <button type="button" className="btn btn-primary !py-2" onClick={() => { setPos(0); setAuto(true) }}>
          <Play className="h-4 w-4" /> Play all
        </button>
        <button type="button" className="btn btn-ghost !px-3 !py-2" onClick={() => { setPos(Math.min(playable.length - 1, safe + 1)); setAuto(false) }} disabled={safe >= playable.length - 1} aria-label="Next sign">
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}

/** Text / voice / quick-phrase input that calls the text-to-sign API. */
export function TextToSignInput({
  onResult,
  source = 'translator',
  initialText = '',
  compact = false,
}: {
  onResult: (r: TextToSignResult) => void
  source?: 'translator' | 'communication' | 'phrase'
  initialText?: string
  compact?: boolean
}) {
  const [text, setText] = useState(initialText)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [phrases, setPhrases] = useState<Phrase[]>([])
  const [newPhrase, setNewPhrase] = useState('')
  const [showAdd, setShowAdd] = useState(false)

  useEffect(() => {
    api.get<Phrase[]>('/api/phrases').then(setPhrases).catch(() => setPhrases([]))
  }, [])

  const translate = useCallback(
    async (value: string, src = source) => {
      if (!value.trim()) {
        setError('Type or say something to translate.')
        return
      }
      setBusy(true)
      setError(null)
      try {
        onResult(await api.post<TextToSignResult>('/api/translate/text-to-sign', { text: value, source: src }))
      } catch (e) {
        setError(e instanceof ApiError ? e.message : 'Translation failed')
      } finally {
        setBusy(false)
      }
    },
    [onResult, source],
  )

  const speech = useSpeechInput(
    useCallback(
      (spoken: string) => {
        setText(spoken)
        translate(spoken)
      },
      [translate],
    ),
  )

  const submit = (e: FormEvent) => {
    e.preventDefault()
    translate(text)
  }

  const addPhrase = async (e: FormEvent) => {
    e.preventDefault()
    if (!newPhrase.trim()) return
    try {
      const p = await api.post<Phrase>('/api/phrases', { text: newPhrase })
      setPhrases((ps) => [...ps, p])
      setNewPhrase('')
      setShowAdd(false)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not save the phrase')
    }
  }

  const removePhrase = async (id: number) => {
    try {
      await api.del(`/api/phrases/${id}`)
      setPhrases((ps) => ps.filter((p) => p.id !== id))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not delete the phrase')
    }
  }

  return (
    <div className="space-y-3">
      <form onSubmit={submit} className="space-y-3">
        <label htmlFor="t2s-text" className="label">
          English text
        </label>
        <textarea
          id="t2s-text"
          className="input min-h-24 resize-y"
          placeholder="e.g. Hello, nice to meet you. I need help."
          maxLength={500}
          value={speech.listening && speech.interim ? speech.interim : text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              translate(text)
            }
          }}
        />
        <div className="flex flex-wrap items-center gap-2">
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? <Spinner /> : <Languages className="h-4 w-4" />} Translate to sign
          </button>
          {speech.supported ? (
            <button type="button" className={`btn ${speech.listening ? 'btn-danger' : 'btn-ghost'}`} onClick={speech.listening ? speech.stop : speech.start} aria-pressed={speech.listening}>
              {speech.listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />} {speech.listening ? 'Stop' : 'Speak'}
            </button>
          ) : (
            <span className="text-xs font-semibold text-ink-500">Voice input needs Chrome or Edge.</span>
          )}
          <span className="ml-auto text-xs font-semibold text-ink-300">{text.length}/500</span>
        </div>
        {speech.listening && <p className="text-sm font-bold text-red-600" role="status">Listening... speak now.</p>}
        {speech.supported && !compact && <p className="text-xs font-semibold text-ink-300">Voice input uses the browser's speech service (in Chrome, audio is processed by Google).</p>}
        {(error || speech.error) && <ErrorBox message={(error || speech.error) as string} />}
      </form>

      <div>
        <div className="mb-2 flex items-center justify-between">
          <p className="label !mb-0">Quick phrases</p>
          <button type="button" className="flex items-center gap-1 text-xs font-extrabold text-brand-600" onClick={() => setShowAdd((s) => !s)}>
            <Plus className="h-3.5 w-3.5" /> Add phrase
          </button>
        </div>
        {showAdd && (
          <form onSubmit={addPhrase} className="mb-2 flex gap-2">
            <input className="input !py-2" maxLength={200} placeholder="Your phrase" value={newPhrase} onChange={(e) => setNewPhrase(e.target.value)} aria-label="New quick phrase" />
            <button type="submit" className="btn btn-primary !py-2">
              Save
            </button>
          </form>
        )}
        <div className="flex flex-wrap gap-2">
          {phrases.map((p) => (
            <span key={p.id} className="inline-flex items-center rounded-full border-2 border-line bg-white text-sm font-bold text-ink-700">
              <button type="button" className="px-3 py-1 hover:text-brand-600" onClick={() => { setText(p.text); translate(p.text, 'phrase') }}>
                {p.text}
              </button>
              {!p.is_default && (
                <button type="button" className="pr-2 text-ink-300 hover:text-red-500" onClick={() => removePhrase(p.id)} aria-label={`Delete phrase ${p.text}`}>
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}
