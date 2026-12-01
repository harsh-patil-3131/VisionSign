import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { SignSequencePlayer, TextToSignInput } from '../components/TextToSignPanel'
import { PageHeader } from '../components/ui'
import type { TextToSignResult } from '../lib/types'

/** Text-to-Sign translator: English text or speech -> signs (video / animation / image) and fingerspelling. */
export default function TextToSignPage() {
  const [params] = useSearchParams()
  const [result, setResult] = useState<TextToSignResult | null>(null)

  return (
    <div className="space-y-6">
      <PageHeader title="Text-to-Sign translator" subtitle="Type or speak English; VisionSign shows the signs, and fingerspells words that are not in the vocabulary." />
      <div className="grid gap-6 lg:grid-cols-[1fr_1.2fr] [&>*]:min-w-0">
        <div className="card h-fit p-5">
          <TextToSignInput onResult={setResult} initialText={params.get('text') ?? ''} />
        </div>
        <div className="card p-5">
          {result ? (
            <div className="space-y-4">
              <div>
                <p className="label">ASL gloss (English word order)</p>
                <p className="text-xl font-black text-ink-900">{result.gloss || '-'}</p>
                <p className="mt-1 text-xs font-bold text-ink-500">
                  {result.coverage.sign} signs - {result.coverage.fingerspell} fingerspelled - {result.coverage.skipped} skipped - {result.coverage.unsupported} unsupported
                </p>
              </div>
              <SignSequencePlayer key={`${result.history_id ?? ""}-${result.input}`} result={result} />
              <p className="text-xs font-semibold text-ink-300">
                This is a word-by-word gloss, not a full English-to-ASL grammatical translation. Words that ASL usually omits (a, the, is...) are skipped.
              </p>
            </div>
          ) : (
            <div className="flex min-h-[300px] flex-col items-center justify-center text-center">
              <p className="text-lg font-black text-ink-500">Your signs will appear here</p>
              <p className="text-sm font-semibold text-ink-300">Try a quick phrase such as "Thank you".</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
