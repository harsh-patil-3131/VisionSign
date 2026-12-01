import { AlertTriangle, Loader2, RefreshCw } from 'lucide-react'
import type { InputHTMLAttributes, ReactNode } from 'react'

export function Spinner({ className = 'h-5 w-5' }: { className?: string }) {
  return <Loader2 className={`animate-spin ${className}`} aria-hidden />
}

export function PageLoader({ label = 'Loading...' }: { label?: string }) {
  return (
    <div className="flex min-h-[40vh] flex-col items-center justify-center gap-3 text-ink-500" role="status">
      <Spinner className="h-8 w-8 text-brand-500" />
      <span className="font-bold">{label}</span>
    </div>
  )
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-start gap-3 rounded-2xl border-2 border-red-200 bg-red-50 p-4 text-red-700 sm:flex-row sm:items-center">
      <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden />
      <p className="flex-1 font-bold">{message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="btn btn-ghost !px-3 !py-2 text-xs">
          <RefreshCw className="h-4 w-4" /> Retry
        </button>
      )}
    </div>
  )
}

export function Notice({ tone = 'info', children }: { tone?: 'info' | 'success' | 'warn'; children: ReactNode }) {
  const tones = {
    info: 'border-brand-200 bg-brand-50 text-brand-700',
    success: 'border-green-200 bg-green-50 text-green-700',
    warn: 'border-amber-200 bg-amber-50 text-amber-800',
  }
  return <div className={`rounded-2xl border-2 px-4 py-3 text-sm font-bold ${tones[tone]}`}>{children}</div>
}

export function ProgressBar({ value, color = 'bg-brand-500', label }: { value: number; color?: string; label?: string }) {
  const p = Math.max(0, Math.min(100, Math.round(value)))
  return (
    <div className="h-4 w-full overflow-hidden rounded-full bg-gray-200" role="progressbar" aria-valuenow={p} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
      <div className={`h-full rounded-full ${color} transition-all duration-500`} style={{ width: `${p}%` }} />
    </div>
  )
}

export function StatCard({ icon, label, value, tint }: { icon: ReactNode; label: string; value: ReactNode; tint: string }) {
  return (
    <div className="card flex items-center gap-4 p-5">
      <div className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl ${tint}`}>{icon}</div>
      <div className="min-w-0">
        <p className="text-xs font-extrabold uppercase tracking-wider text-ink-500">{label}</p>
        <p className="truncate text-2xl font-black text-ink-900">{value}</p>
      </div>
    </div>
  )
}

interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  error?: string
  hint?: string
}

export function Field({ label, error, hint, id, ...props }: FieldProps) {
  const inputId = id ?? props.name
  return (
    <div>
      <label htmlFor={inputId} className="label">
        {label}
      </label>
      <input id={inputId} className={`input ${error ? '!border-red-400' : ''}`} aria-invalid={Boolean(error)} aria-describedby={error ? `${inputId}-err` : undefined} {...props} />
      {error ? (
        <p id={`${inputId}-err`} className="mt-1 text-sm font-bold text-red-600">
          {error}
        </p>
      ) : hint ? (
        <p className="mt-1 text-xs font-semibold text-ink-500">{hint}</p>
      ) : null}
    </div>
  )
}

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-3xl font-black text-ink-900">{title}</h1>
        {subtitle && <p className="mt-1 font-semibold text-ink-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}
