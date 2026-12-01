import { Hand, Heart, Languages, RotateCcw, Trash2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ErrorBox, PageHeader, PageLoader, Spinner } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { ApiError, api, qs } from '../lib/api'
import type { HistoryEntry, Paged, VocabItem } from '../lib/types'
import { Pagination, VocabCard } from './DictionaryPages'

export function FavoritesPage() {
  const { data, loading, error, reload, setData } = useApi<VocabItem[]>('/api/favorites')
  if (loading && !data) return <PageLoader />
  if (error) return <ErrorBox message={error.message} onRetry={reload} />
  return (
    <div>
      <PageHeader title="Favourites" subtitle="Signs you saved from the dictionary." />
      {data && data.length === 0 ? (
        <div className="card p-10 text-center">
          <Heart className="mx-auto h-10 w-10 text-ink-300" />
          <p className="mt-2 font-bold text-ink-500">No favourites yet. Tap the heart on any sign in the dictionary.</p>
          <Link to="/dictionary" className="btn btn-primary mt-4">
            Open dictionary
          </Link>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {data?.map((s) => (
            <VocabCard key={s.id} s={s} onFavChange={(fav) => !fav && setData((d) => (d ?? []).filter((x) => x.id !== s.id))} />
          ))}
        </div>
      )}
    </div>
  )
}

export function HistoryPage() {
  const [direction, setDirection] = useState<'' | 'text_to_sign' | 'sign_to_text'>('')
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)
  const path = useMemo(() => `/api/history${qs({ direction, q: q.trim() || undefined, page, page_size: 20 })}`, [direction, q, page])
  const { data, loading, error, reload } = useApi<Paged<HistoryEntry>>(path)

  const remove = async (id: number) => {
    setActionError(null)
    try {
      await api.del(`/api/history/${id}`)
      reload()
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : 'Could not delete')
    }
  }
  const clearAll = async () => {
    if (!window.confirm('Delete your whole translation history? This cannot be undone.')) return
    setBusy(true)
    try {
      await api.del('/api/history')
      setPage(1)
      reload()
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : 'Could not clear history')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title="Translation history"
        subtitle="Your text-to-sign and sign-to-text translations."
        action={
          data && data.total > 0 ? (
            <button type="button" className="btn btn-ghost !py-2" onClick={clearAll} disabled={busy}>
              {busy ? <Spinner /> : <Trash2 className="h-4 w-4" />} Clear all
            </button>
          ) : undefined
        }
      />
      <div className="flex flex-wrap items-center gap-2">
        {([['', 'All'], ['text_to_sign', 'Text to sign'], ['sign_to_text', 'Sign to text']] as const).map(([value, label]) => (
          <button key={value} type="button" aria-pressed={direction === value} onClick={() => { setDirection(value); setPage(1) }} className={`rounded-full border-2 px-3 py-1.5 text-xs font-extrabold uppercase ${direction === value ? 'border-brand-400 bg-brand-50 text-brand-600' : 'border-line bg-white text-ink-500'}`}>
            {label}
          </button>
        ))}
        <input className="input !w-auto flex-1 !py-2" placeholder="Search history" value={q} maxLength={100} onChange={(e) => { setQ(e.target.value); setPage(1) }} aria-label="Search history" />
      </div>
      {(error || actionError) && <ErrorBox message={error?.message ?? actionError ?? ''} onRetry={error ? reload : undefined} />}
      {loading && !data ? (
        <PageLoader />
      ) : data && data.items.length === 0 ? (
        <p className="card p-8 text-center font-bold text-ink-500">No translations yet.</p>
      ) : (
        <>
          <ul className={`card divide-y-2 divide-line overflow-hidden ${loading ? 'opacity-60' : ''}`}>
            {data?.items.map((h) => (
              <li key={h.id} className="flex items-start gap-3 p-4">
                {h.direction === 'text_to_sign' ? <Languages className="mt-1 h-5 w-5 shrink-0 text-brand-500" /> : <Hand className="mt-1 h-5 w-5 shrink-0 text-sun-600" />}
                <div className="min-w-0 flex-1">
                  <p className="break-words font-black">{h.input_text}</p>
                  <p className="break-words text-sm font-semibold text-ink-500">{h.output_text}</p>
                  <p className="text-xs font-bold text-ink-300">
                    {h.direction === 'text_to_sign' ? 'Text to sign' : 'Sign to text'} - {new Date(h.created_at + 'Z').toLocaleString()}
                  </p>
                </div>
                {h.direction === 'text_to_sign' && (
                  <Link to={`/text-to-sign${qs({ text: h.input_text })}`} className="rounded-xl p-2 text-ink-500 hover:bg-gray-100" aria-label="Translate again">
                    <RotateCcw className="h-4 w-4" />
                  </Link>
                )}
                <button type="button" className="rounded-xl p-2 text-ink-300 hover:bg-red-50 hover:text-red-500" onClick={() => remove(h.id)} aria-label="Delete entry">
                  <Trash2 className="h-4 w-4" />
                </button>
              </li>
            ))}
          </ul>
          {data && <Pagination page={data.page} pages={data.pages} total={data.total} onPage={setPage} />}
        </>
      )}
    </div>
  )
}
