import { Camera, Hand, MessageSquare, Play, Square, Type, ZoomIn } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { CameraError, CameraView, ConfidenceMeter, ConnectionBadge, ProviderBanner } from '../components/recognition'
import { SignSequencePlayer, TextToSignInput } from '../components/TextToSignPanel'
import { ErrorBox, PageHeader, Spinner } from '../components/ui'
import { useLiveRecognition } from '../hooks/useLiveRecognition'
import { useSignSocket } from '../hooks/useSignSocket'
import { useWebcam } from '../hooks/useWebcam'
import type { PredictionEvent, ReadyEvent, ServerEvent, TextToSignResult, TranslationEvent } from '../lib/types'

interface Message {
  id: number
  from: 'signer' | 'speaker'
  text: string
  detail: string
  at: Date
}

let nextId = 1

/** Signer side: camera -> /ws/asl -> English sentences. */
function SignerPanel({ onMessage }: { onMessage: (text: string, detail: string) => void }) {
  const cam = useWebcam()
  const [running, setRunning] = useState(false)
  const [ready, setReady] = useState<ReadyEvent | null>(null)
  const [prediction, setPrediction] = useState<PredictionEvent | null>(null)
  const [sequence, setSequence] = useState<string[]>([])
  const [translating, setTranslating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const receivedRef = useRef<() => void>(() => undefined)
  const msgRef = useRef(onMessage)
  useEffect(() => {
    msgRef.current = onMessage
  }, [onMessage])

  const handle = useCallback((e: ServerEvent) => {
    if (e.type === 'ready') {
      setReady(e as ReadyEvent)
      setSequence([])
    } else if (e.type === 'prediction') {
      setPrediction(e as PredictionEvent)
      receivedRef.current()
    } else if (e.type === 'sequence_updated') setSequence(e.sequence)
    else if (e.type === 'translating') setTranslating(true)
    else if (e.type === 'translation') {
      const t = e as TranslationEvent
      setTranslating(false)
      msgRef.current(t.text, `${t.signs.join(' ')}${t.fallback ? ' (rule-based fallback)' : ''}`)
    } else if (e.type === 'error') {
      setTranslating(false)
      if (e.code !== 'unauthorized') setError(e.message)
      receivedRef.current()
    }
  }, [])

  const socket = useSignSocket('/ws/asl', handle)
  const live = useLiveRecognition({ cam, socket, enabled: running, input: ready?.input ?? 'keypoints', fps: 3 })
  const { tracking } = live
  useEffect(() => {
    receivedRef.current = live.received
  }, [live.received])

  // In a conversation the signer decides when a message is complete, so automatic translation is off.
  const { send: sendMessage } = socket
  useEffect(() => {
    if (socket.status === 'connected') sendMessage({ type: 'config', auto_translate: false })
  }, [socket.status, sendMessage])

  useEffect(() => () => { cam.stop(); socket.disconnect() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const start = async () => {
    setError(null)
    if (!cam.active && !(await cam.start())) return
    if (!(await socket.connect())) return
    setRunning(true)
  }
  const stop = () => {
    setRunning(false)
    cam.stop()
    socket.disconnect()
  }
  const send = () => {
    if (socket.send({ type: 'translate' })) {
      setTranslating(true)
      socket.send({ type: 'reset' })
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="eyebrow text-brand-500">
          <Hand className="h-4 w-4" /> Signer (camera)
        </h2>
        <ConnectionBadge status={socket.status} />
      </div>
      <ProviderBanner provider={ready?.provider ?? null} description={ready?.description} />
      <CameraView
        videoRef={cam.videoRef}
        canvasRef={tracking.canvasRef}
        tracking={tracking}
        active={cam.active}
        overlay={
          <>
            <Camera className="h-10 w-10 text-brand-400" />
            <button type="button" className="btn btn-primary" onClick={start} disabled={cam.starting || socket.status === 'connecting'}>
              {cam.starting || socket.status === 'connecting' ? <Spinner /> : <Play className="h-4 w-4" />} Start camera
            </button>
          </>
        }
      />
      {cam.error && <CameraError message={cam.error} />}
      {tracking.error && <ErrorBox message={tracking.error} />}
      {(error || socket.error) && <ErrorBox message={(error || socket.error) as string} />}
      <div className="grid grid-cols-2 gap-3">
        <div className="rounded-2xl bg-gray-50 p-3 text-center">
          <p className="text-[10px] font-extrabold uppercase tracking-wider text-ink-500">Current sign</p>
          <p className="text-xl font-black text-brand-500">{prediction?.sign ?? prediction?.leader ?? '-'}</p>
        </div>
        <div className="rounded-2xl bg-gray-50 p-3">
          <ConfidenceMeter value={prediction?.confidence ?? 0} threshold={ready?.config?.min_confidence ?? 0.6} />
        </div>
      </div>
      <div className="flex min-h-10 flex-wrap gap-1.5">
        {sequence.map((s, i) => (
          <span key={i} className="rounded-lg bg-brand-50 px-2 py-0.5 text-sm font-black text-brand-700">
            {s}
          </span>
        ))}
        {!sequence.length && <span className="text-sm font-semibold text-ink-300">Recognised signs appear here.</span>}
      </div>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn btn-sun !py-2" onClick={send} disabled={socket.status !== 'connected' || !sequence.length || translating}>
          {translating ? <Spinner /> : <MessageSquare className="h-4 w-4" />} Send as message
        </button>
        {running && (
          <button type="button" className="btn btn-ghost !py-2" onClick={stop}>
            <Square className="h-4 w-4" /> Stop
          </button>
        )}
      </div>
    </div>
  )
}

/**
 * Communication Mode: a two-way conversation screen.
 * The signer signs to the camera (sign -> text); the hearing person types, speaks or taps a quick phrase
 * (text -> sign). Both sides appear in one transcript.
 */
export default function CommunicationPage() {
  const [messages, setMessages] = useState<Message[]>([])
  const [last, setLast] = useState<TextToSignResult | null>(null)
  const [large, setLarge] = useState(false)
  const endRef = useRef<HTMLDivElement>(null)

  const addMessage = useCallback((from: Message['from'], text: string, detail: string) => {
    setMessages((m) => [...m, { id: nextId++, from, text, detail, at: new Date() }].slice(-100))
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [messages])

  const onSpeakerResult = useCallback(
    (r: TextToSignResult) => {
      setLast(r)
      addMessage('speaker', r.input, r.gloss)
    },
    [addMessage],
  )
  const onSignerMessage = useCallback((text: string, detail: string) => addMessage('signer', text, detail), [addMessage])

  return (
    <div className="space-y-6">
      <PageHeader
        title="Communication Mode"
        subtitle="A shared screen for a conversation between a signer and a hearing person."
        action={
          <button type="button" className={`btn ${large ? 'btn-primary' : 'btn-ghost'} !py-2`} onClick={() => setLarge((l) => !l)} aria-pressed={large}>
            <ZoomIn className="h-4 w-4" /> Large text
          </button>
        }
      />
      <div className="grid gap-6 lg:grid-cols-2 [&>*]:min-w-0">
        <div className="card p-5">
          <SignerPanel onMessage={onSignerMessage} />
        </div>
        <div className="card space-y-4 p-5">
          <h2 className="eyebrow text-sun-600">
            <Type className="h-4 w-4" /> Hearing person (text / voice)
          </h2>
          <TextToSignInput onResult={onSpeakerResult} source="communication" compact />
          {last && <SignSequencePlayer key={`${last.history_id ?? ""}-${last.input}`} result={last} />}
        </div>
      </div>
      <div className="card p-5">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-xl font-black">Conversation</h2>
          {messages.length > 0 && (
            <button type="button" className="text-sm font-extrabold text-ink-500 hover:text-red-600" onClick={() => setMessages([])}>
              Clear
            </button>
          )}
        </div>
        {messages.length === 0 ? (
          <p className="font-semibold text-ink-300">Messages from both people appear here. Translations are also saved in your History.</p>
        ) : (
          <ul className="max-h-[420px] space-y-3 overflow-y-auto pr-1" aria-live="polite">
            {messages.map((m) => (
              <li key={m.id} className={`flex ${m.from === 'signer' ? 'justify-start' : 'justify-end'}`}>
                <div className={`max-w-[85%] rounded-2xl px-4 py-2 ${m.from === 'signer' ? 'bg-brand-50 text-brand-700' : 'bg-sun-100 text-ink-900'}`}>
                  <p className="text-[10px] font-extrabold uppercase tracking-wider opacity-70">
                    {m.from === 'signer' ? 'Signer' : 'Hearing person'} - {m.at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                  </p>
                  <p className={`${large ? 'text-3xl' : 'text-lg'} font-black`}>{m.text}</p>
                  <p className="text-xs font-semibold opacity-70">{m.detail}</p>
                </div>
              </li>
            ))}
            <div ref={endRef} />
          </ul>
        )}
      </div>
    </div>
  )
}
