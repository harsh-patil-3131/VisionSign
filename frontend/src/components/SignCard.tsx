import { Hand, Lightbulb } from 'lucide-react'
import type { Sign } from '../lib/types'

/** Written description of how to perform a sign (dictionary + lessons). */
export default function SignInstructions({ sign, compact = false }: { sign: Sign; compact?: boolean }) {
  const steps = sign.how_to.split('\n').filter(Boolean)
  return (
    <div className="space-y-4">
      <div>
        <p className="text-xs font-extrabold uppercase tracking-wider text-ink-500">Target sign</p>
        <h2 className="text-4xl font-black text-ink-900">{sign.gloss}</h2>
        <p className="mt-1 font-semibold text-ink-500">{sign.meaning}</p>
      </div>
      <div className="flex flex-wrap gap-2 text-xs font-extrabold uppercase tracking-wider">
        <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-3 py-1 text-brand-600">
          <Hand className="h-3.5 w-3.5" /> {sign.handshape}
        </span>
        <span className="rounded-full bg-gray-100 px-3 py-1 text-ink-500">{sign.movement} sign</span>
      </div>
      <div>
        <p className="label">How to sign it</p>
        <ol className="space-y-2">
          {steps.map((s, i) => (
            <li key={i} className="flex gap-3 font-semibold text-ink-700">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-500 text-xs font-black text-white">{i + 1}</span>
              <span>{s}</span>
            </li>
          ))}
        </ol>
      </div>
      {!compact && sign.tips && (
        <p className="flex gap-2 rounded-2xl bg-sun-100 px-4 py-3 text-sm font-bold text-ink-700">
          <Lightbulb className="h-4 w-4 shrink-0 text-sun-600" /> {sign.tips}
        </p>
      )}
    </div>
  )
}
