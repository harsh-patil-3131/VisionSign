import { ArrowLeft, BadgeCheck, Camera, ChevronLeft, ChevronRight, Film, Heart, Image as ImageIcon, Search, Shapes } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type MouseEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import SignInstructions from '../components/SignCard'
import { SignMedia } from '../components/SignMedia'
import { ErrorBox, PageHeader, PageLoader } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { ApiError, api, qs } from '../lib/api'
import type { Category, Paged, VocabDetail, VocabItem } from '../lib/types'

const FILTERS = [
  { key: 'has_video', label: 'Video', icon: Film },
  { key: 'has_animation', label: 'Animation', icon: Shapes },
  { key: 'has_image', label: 'Image', icon: ImageIcon },
  { key: 'verified', label: 'Verified', icon: BadgeCheck },
  { key: 'recognition', label: 'Camera practice', icon: Camera },
  { key: 'favorites', label: 'Favourites', icon: Heart },
] as const

export function FavoriteButton({ item, onChange, size = 'sm' }: { item: Pick<VocabItem, 'id' | 'is_favorite' | 'gloss'>; onChange?: (fav: boolean) => void; size?: 'sm' | 'lg' }) {
  const [fav, setFav] = useState(item.is_favorite)
  const [busy, setBusy] = useState(false)
  useEffect(() => setFav(item.is_favorite), [item.is_favorite])
  const toggle = async (e: MouseEvent) => {
    e.preventDefault()
    e.stopPropagation()
    setBusy(true)
    try {
      if (fav) await api.del(`/api/favorites/${item.id}`)
      else await api.put(`/api/favorites/${item.id}`)
      setFav(!fav)
      onChange?.(!fav)
    } catch {
      /* keep previous state */
    } finally {
      setBusy(false)
    }
  }
  return (
    <button type="button" onClick={toggle} disabled={busy} aria-pressed={fav} aria-label={fav ? `Remove ${item.gloss} from favourites` : `Add ${item.gloss} to favourites`} className={`rounded-full p-2 transition hover:bg-red-50 ${fav ? 'text-red-500' : 'text-ink-300'}`}>
      <Heart className={size === 'lg' ? 'h-6 w-6' : 'h-5 w-5'} fill={fav ? 'currentColor' : 'none'} />
    </button>
  )
}

export function VocabCard({ s, onFavChange }: { s: VocabItem; onFavChange?: (fav: boolean) => void }) {
  return (
    <Link to={`/dictionary/${s.id}`} className="card relative block p-5 transition hover:-translate-y-0.5 hover:border-brand-200">
      <div className="absolute right-2 top-2">
        <FavoriteButton item={s} onChange={onFavChange} />
      </div>
      <p className="pr-8 text-xs font-extrabold uppercase tracking-wider text-brand-500">{s.category_name ?? 'Uncategorised'}</p>
      <h2 className="mt-1 text-2xl font-black">{s.gloss}</h2>
      <p className="mt-1 line-clamp-2 font-semibold text-ink-500">{s.meaning}</p>
      <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] font-extrabold uppercase">
        {s.has_video && <span className="rounded-full bg-brand-50 px-2 py-0.5 text-brand-600">Video</span>}
        {s.has_animation && <span className="rounded-full bg-purple-50 px-2 py-0.5 text-purple-600">Animation</span>}
        {s.has_image && <span className="rounded-full bg-green-50 px-2 py-0.5 text-green-700">Image</span>}
        {s.verified && <span className="rounded-full bg-leaf-100 px-2 py-0.5 text-leaf-600">Verified</span>}
        {s.recognition_supported && <span className="rounded-full bg-sun-100 px-2 py-0.5 text-sun-600">Camera</span>}
        {!s.has_video && !s.has_animation && !s.has_image && <span className="rounded-full bg-gray-100 px-2 py-0.5 text-ink-500">{s.has_instructions ? 'Text only' : 'No media yet'}</span>}
      </div>
    </Link>
  )
}

export function Pagination({ page, pages, total, onPage }: { page: number; pages: number; total: number; onPage: (p: number) => void }) {
  if (pages <= 1) return <p className="text-center text-sm font-bold text-ink-500">{total} {total === 1 ? 'entry' : 'entries'}</p>
  return (
    <nav className="flex items-center justify-center gap-3" aria-label="Pagination">
      <button type="button" className="btn btn-ghost !px-3 !py-2" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Previous page">
        <ChevronLeft className="h-4 w-4" />
      </button>
      <span className="text-sm font-extrabold text-ink-700">
        Page {page} of {pages} ({total})
      </span>
      <button type="button" className="btn btn-ghost !px-3 !py-2" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label="Next page">
        <ChevronRight className="h-4 w-4" />
      </button>
    </nav>
  )
}

/** Dictionary list. Filters live in the URL so results can be bookmarked and the back button works. */
export function DictionaryPage() {
  const { slug } = useParams()
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const categories = useApi<Category[]>('/api/categories')
  const [query, setQuery] = useState(params.get('q') ?? '')
  const page = Number(params.get('page') ?? '1') || 1

  const update = useCallback(
    (changes: Record<string, string | null>) => {
      const next = new URLSearchParams(params)
      for (const [k, v] of Object.entries(changes)) {
        if (v === null || v === '') next.delete(k)
        else next.set(k, v)
      }
      if (!('page' in changes)) next.delete('page')
      setParams(next, { replace: true })
    },
    [params, setParams],
  )

  useEffect(() => {
    const t = window.setTimeout(() => {
      if ((params.get('q') ?? '') !== query.trim()) update({ q: query.trim() || null })
    }, 300)
    return () => window.clearTimeout(t)
  }, [query]) // eslint-disable-line react-hooks/exhaustive-deps

  const path = useMemo(() => {
    const filters: Record<string, string | number | undefined> = { q: params.get('q') ?? undefined, category: slug, page, page_size: 24 }
    for (const f of FILTERS) if (params.get(f.key) === 'true') filters[f.key] = 'true'
    return `/api/vocabulary${qs(filters)}`
  }, [params, slug, page])
  const { data, loading, error, reload } = useApi<Paged<VocabItem>>(path)
  const current = categories.data?.find((c) => c.slug === slug)

  return (
    <div>
      {slug ? (
        <div className="mb-6">
          <Link to="/dictionary" className="mb-2 flex items-center gap-1 font-extrabold text-ink-500 hover:text-ink-900">
            <ArrowLeft className="h-5 w-5" /> All categories
          </Link>
          <PageHeader title={current?.name ?? 'Category'} subtitle={current ? `${current.sign_count} signs` : undefined} />
        </div>
      ) : (
        <PageHeader title="Sign dictionary" subtitle="Search the vocabulary, browse categories and filter by available media." />
      )}
      <div className="relative mb-4">
        <Search className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-ink-300" />
        <input className="input !pl-12" placeholder="Search e.g. hello, mom, toilet" value={query} onChange={(e) => setQuery(e.target.value)} maxLength={60} aria-label="Search signs" />
      </div>
      {!slug && (
        <div className="mb-3 flex flex-wrap gap-2" aria-label="Categories">
          {categories.data?.map((c) => (
            <button key={c.id} type="button" onClick={() => navigate(`/dictionary/category/${c.slug}${qs({ q: params.get('q') })}`)} className="rounded-full border-2 border-line bg-white px-3 py-1.5 text-sm font-extrabold text-ink-700 hover:border-brand-200">
              {c.name} <span className="text-ink-300">{c.sign_count}</span>
            </button>
          ))}
        </div>
      )}
      <div className="mb-6 flex flex-wrap gap-2" aria-label="Filters">
        {FILTERS.map(({ key, label, icon: Icon }) => {
          const on = params.get(key) === 'true'
          return (
            <button key={key} type="button" aria-pressed={on} onClick={() => update({ [key]: on ? null : 'true' })} className={`flex items-center gap-1 rounded-full border-2 px-3 py-1.5 text-xs font-extrabold uppercase ${on ? 'border-brand-400 bg-brand-50 text-brand-600' : 'border-line bg-white text-ink-500'}`}>
              <Icon className="h-3.5 w-3.5" /> {label}
            </button>
          )
        })}
      </div>
      {error && <ErrorBox message={error.message} onRetry={reload} />}
      {loading && !data ? (
        <PageLoader />
      ) : data && data.items.length === 0 ? (
        <p className="card p-8 text-center font-bold text-ink-500">No signs match your search and filters.</p>
      ) : (
        <div className={`space-y-6 ${loading ? 'opacity-60' : ''}`}>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data?.items.map((s) => (
              <VocabCard key={s.id} s={s} />
            ))}
          </div>
          {data && <Pagination page={data.page} pages={data.pages} total={data.total} onPage={(p) => { update({ page: String(p) }); window.scrollTo({ top: 0 }) }} />}
        </div>
      )}
    </div>
  )
}

export function SignDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [sign, setSign] = useState<VocabDetail | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const load = useCallback(() => {
    setError(null)
    api.get<VocabDetail>(`/api/vocabulary/${Number(id)}`).then(setSign).catch((e) => setError(e instanceof ApiError ? e : new ApiError(0, 'unknown', 'Could not load the sign')))
  }, [id])
  useEffect(load, [load])

  if (error) return <ErrorBox message={error.message} onRetry={error.status === 404 ? undefined : load} />
  if (!sign) return <PageLoader />
  const steps = sign.how_to.split('\n').filter(Boolean)
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <button type="button" onClick={() => navigate(-1)} className="flex items-center gap-1 font-extrabold text-ink-500 hover:text-ink-900">
        <ArrowLeft className="h-5 w-5" /> Back
      </button>
      <div className="card space-y-6 p-6">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-xs font-extrabold uppercase tracking-wider text-brand-500">
              {sign.category_slug ? <Link to={`/dictionary/category/${sign.category_slug}`}>{sign.category_name}</Link> : 'Uncategorised'} - {sign.kind}
            </p>
            <h1 className="text-4xl font-black">{sign.gloss}</h1>
            <p className="font-semibold text-ink-500">{sign.meaning}</p>
          </div>
          <FavoriteButton item={sign} size="lg" />
        </div>
        <div className="flex flex-wrap gap-2 text-xs font-extrabold uppercase">
          {sign.verified ? <span className="flex items-center gap-1 rounded-full bg-leaf-100 px-3 py-1 text-leaf-600"><BadgeCheck className="h-3.5 w-3.5" /> Verified</span> : <span className="rounded-full bg-gray-100 px-3 py-1 text-ink-500">Not yet verified</span>}
          {sign.recognition_supported && <span className="rounded-full bg-sun-100 px-3 py-1 text-sun-600">Camera practice supported</span>}
          {sign.aliases.length > 0 && <span className="rounded-full bg-brand-50 px-3 py-1 normal-case text-brand-700">English: {sign.aliases.join(', ')}</span>}
        </div>
        <SignMedia sign={sign} />
        {steps.length > 0 ? (
          <SignInstructions sign={{ ...sign, lesson_id: sign.lesson_id ?? 0 }} />
        ) : (
          <p className="rounded-2xl bg-gray-50 p-4 text-sm font-bold text-ink-500">Written instructions have not been added for this sign yet.</p>
        )}
        <p className="text-xs font-semibold text-ink-300">
          Content source: {sign.source} - {sign.content_license}
        </p>
        {sign.lesson_id && (
          <Link to={`/lessons/${sign.lesson_id}`} className="btn btn-primary w-full">
            <Camera className="h-4 w-4" /> Practise this sign with the camera
          </Link>
        )}
      </div>
    </div>
  )
}
