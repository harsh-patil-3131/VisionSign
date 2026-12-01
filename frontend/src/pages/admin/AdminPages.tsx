import { BadgeCheck, Database, FileUp, LayoutDashboard, ListChecks, Plus, Save, Trash2, Upload, Users } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link, NavLink, Navigate, Outlet, useNavigate, useParams } from 'react-router-dom'
import { SignMedia } from '../../components/SignMedia'
import { ErrorBox, Field, Notice, PageLoader, Spinner } from '../../components/ui'
import { useAuth } from '../../context/AuthContext'
import { useApi } from '../../hooks/useApi'
import { ApiError, api, qs } from '../../lib/api'
import type { AdminStats, AdminUserRow, Category, ImportResult, Paged, VocabDetail, VocabItem } from '../../lib/types'
import { Pagination } from '../DictionaryPages'

const errMsg = (e: unknown, fallback: string) => (e instanceof ApiError ? e.message : fallback)

/** Only users with the admin role may open /admin pages (the API enforces the same rule). */
export function AdminRoute() {
  const { user } = useAuth()
  if (!user) return <Navigate to="/login" replace />
  if (user.role !== 'admin') {
    return (
      <div className="card mx-auto max-w-md p-8 text-center">
        <p className="text-2xl font-black">Administrators only</p>
        <p className="mt-2 font-semibold text-ink-500">Your account does not have access to the admin dashboard.</p>
        <Link to="/" className="btn btn-primary mt-6">
          Go home
        </Link>
      </div>
    )
  }
  return <Outlet />
}

const TABS = [
  { to: '/admin', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/admin/vocabulary', label: 'Vocabulary', icon: ListChecks },
  { to: '/admin/import', label: 'Import', icon: FileUp },
  { to: '/admin/users', label: 'Users', icon: Users },
  { to: '/admin/dataset', label: 'Training data', icon: Database },
]

export function AdminLayout() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-black">Admin dashboard</h1>
        <nav className="mt-4 flex flex-wrap gap-2" aria-label="Admin">
          {TABS.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => `flex items-center gap-1.5 rounded-xl border-2 px-3 py-2 text-xs font-extrabold uppercase ${isActive ? 'border-brand-400 bg-brand-50 text-brand-600' : 'border-line bg-white text-ink-500'}`}>
              <Icon className="h-4 w-4" /> {label}
            </NavLink>
          ))}
        </nav>
      </div>
      <Outlet />
    </div>
  )
}

function Stat({ label, value, note }: { label: string; value: number | string; note?: string }) {
  return (
    <div className="card p-4">
      <p className="text-[11px] font-extrabold uppercase tracking-wider text-ink-500">{label}</p>
      <p className="text-3xl font-black">{value}</p>
      {note && <p className="text-xs font-semibold text-ink-300">{note}</p>}
    </div>
  )
}

export function AdminDashboard() {
  const stats = useApi<AdminStats>('/api/admin/stats')
  const [kind, setKind] = useState<'' | 'video' | 'animation' | 'image'>('')
  const [page, setPage] = useState(1)
  const missing = useApi<Paged<VocabItem>>(`/api/admin/missing-assets${qs({ kind, page, page_size: 20 })}`)
  if (stats.loading && !stats.data) return <PageLoader />
  if (stats.error) return <ErrorBox message={stats.error.message} onRetry={stats.reload} />
  const c = stats.data!.content
  const u = stats.data!.usage
  return (
    <div className="space-y-6">
      <section>
        <h2 className="mb-3 text-xl font-black">Vocabulary</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Total entries" value={c.total_entries} note={`${c.words} words, ${c.phrases} phrases, ${c.letters} letters`} />
          <Stat label="Categories" value={c.categories} />
          <Stat label="Verified" value={c.verified} note="reviewed by an admin" />
          <Stat label="With instructions" value={c.with_instructions} />
          <Stat label="With video" value={c.with_video} />
          <Stat label="With animation" value={c.with_animation} />
          <Stat label="With image" value={c.with_image} />
          <Stat label="No media at all" value={c.missing_any_asset} />
          <Stat label="Camera recognition" value={c.recognition_supported} note="signs the recogniser targets" />
          <Stat label="Fingerspelling letters" value={c.fingerspelling_letters} />
          <Stat label="Lesson signs" value={c.lesson_signs} />
        </div>
      </section>
      <section>
        <h2 className="mb-3 text-xl font-black">Usage</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Users" value={u.users} note={`${u.learners} ${u.learners === 1 ? 'learner' : 'learners'}, ${u.admins} ${u.admins === 1 ? 'admin' : 'admins'}`} />
          <Stat label="Practice attempts" value={u.practice_attempts} />
          <Stat label="Text-to-sign" value={u.translations_text_to_sign} />
          <Stat label="Sign-to-text" value={u.translations_sign_to_text} />
        </div>
      </section>
      <section className="card p-5">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <h2 className="mr-auto text-xl font-black">Missing assets</h2>
          {([['', 'No media at all'], ['video', 'No video'], ['animation', 'No animation'], ['image', 'No image']] as const).map(([k, l]) => (
            <button key={k} type="button" aria-pressed={kind === k} onClick={() => { setKind(k); setPage(1) }} className={`rounded-full border-2 px-3 py-1 text-xs font-extrabold uppercase ${kind === k ? 'border-brand-400 bg-brand-50 text-brand-600' : 'border-line text-ink-500'}`}>
              {l}
            </button>
          ))}
        </div>
        {missing.error && <ErrorBox message={missing.error.message} onRetry={missing.reload} />}
        <ul className="divide-y-2 divide-line">
          {missing.data?.items.map((s) => (
            <li key={s.id} className="flex items-center gap-3 py-2">
              <span className="flex-1 font-bold">
                {s.gloss} <span className="text-xs text-ink-300">{s.label} - {s.category_name}</span>
              </span>
              <Link to={`/admin/vocabulary/${s.id}`} className="text-sm font-extrabold text-brand-600">
                Add media
              </Link>
            </li>
          ))}
        </ul>
        {missing.data && <Pagination page={missing.data.page} pages={missing.data.pages} total={missing.data.total} onPage={setPage} />}
      </section>
    </div>
  )
}

const EMPTY = { label: '', gloss: '', category_slug: '', kind: 'word', aliases: '', meaning: '' }

export function AdminVocabulary() {
  const navigate = useNavigate()
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const list = useApi<Paged<VocabItem>>(`/api/vocabulary${qs({ q: q.trim() || undefined, page, page_size: 25 })}`)
  const cats = useApi<Category[]>('/api/categories')
  const [form, setForm] = useState(EMPTY)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const create = async (e: FormEvent) => {
    e.preventDefault()
    const errs: Record<string, string> = {}
    if (!form.label.trim()) errs.label = 'Required'
    if (!form.gloss.trim()) errs.gloss = 'Required'
    if (!form.meaning.trim()) errs.meaning = 'Required'
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    setError(null)
    try {
      const created = await api.post<VocabDetail>('/api/admin/vocabulary', {
        ...form,
        category_slug: form.category_slug || null,
        aliases: form.aliases.split(',').map((a) => a.trim()).filter(Boolean),
      })
      navigate(`/admin/vocabulary/${created.id}`)
    } catch (err) {
      if (err instanceof ApiError) setErrors(err.fieldErrors())
      setError(errMsg(err, 'Could not create the sign'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr] [&>*]:min-w-0">
      <div className="card p-5">
        <input className="input mb-3" placeholder="Search vocabulary" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} aria-label="Search vocabulary" />
        {list.error && <ErrorBox message={list.error.message} onRetry={list.reload} />}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs font-extrabold uppercase text-ink-500">
              <tr>
                <th className="py-2">Sign</th>
                <th>Category</th>
                <th>Media</th>
                <th>Verified</th>
              </tr>
            </thead>
            <tbody className="divide-y-2 divide-line">
              {list.data?.items.map((s) => (
                <tr key={s.id}>
                  <td className="py-2 font-bold">
                    <Link to={`/admin/vocabulary/${s.id}`} className="text-brand-600 hover:underline">
                      {s.gloss}
                    </Link>
                    <span className="block text-xs text-ink-300">{s.label}</span>
                  </td>
                  <td className="font-semibold text-ink-500">{s.category_name ?? '-'}</td>
                  <td className="text-xs font-bold text-ink-500">{[s.has_video && 'video', s.has_animation && 'anim', s.has_image && 'image'].filter(Boolean).join(', ') || 'none'}</td>
                  <td>{s.verified ? <BadgeCheck className="h-5 w-5 text-leaf-500" aria-label="Verified" /> : <span className="text-ink-300">-</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {list.data && <div className="mt-3"><Pagination page={list.data.page} pages={list.data.pages} total={list.data.total} onPage={setPage} /></div>}
      </div>
      <form onSubmit={create} className="card h-fit space-y-3 p-5" noValidate>
        <h2 className="flex items-center gap-2 text-xl font-black">
          <Plus className="h-5 w-5" /> New sign
        </h2>
        {error && <ErrorBox message={error} />}
        <Field label="Label (gloss)" name="label" value={form.label} onChange={(e) => setForm({ ...form, label: e.target.value })} error={errors.label} hint="Unique, e.g. BICYCLE" maxLength={40} />
        <Field label="Display name" name="gloss" value={form.gloss} onChange={(e) => setForm({ ...form, gloss: e.target.value })} error={errors.gloss} maxLength={60} />
        <div>
          <label className="label" htmlFor="new-cat">Category</label>
          <select id="new-cat" className="input" value={form.category_slug} onChange={(e) => setForm({ ...form, category_slug: e.target.value })}>
            <option value="">None</option>
            {cats.data?.map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="new-kind">Kind</label>
          <select id="new-kind" className="input" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>
            <option value="word">Word</option>
            <option value="phrase">Phrase</option>
            <option value="letter">Letter</option>
          </select>
        </div>
        <Field label="English words (comma separated)" name="aliases" value={form.aliases} onChange={(e) => setForm({ ...form, aliases: e.target.value })} hint="Used by the text-to-sign translator" error={errors.aliases} />
        <Field label="Meaning" name="meaning" value={form.meaning} onChange={(e) => setForm({ ...form, meaning: e.target.value })} error={errors.meaning} maxLength={2000} />
        <button type="submit" className="btn btn-primary w-full" disabled={busy}>
          {busy && <Spinner />} Create sign
        </button>
      </form>
    </div>
  )
}

export function AdminSignEdit() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [sign, setSign] = useState<VocabDetail | null>(null)
  const [form, setForm] = useState<Record<string, string | boolean>>({})
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [upload, setUpload] = useState<{ kind: string; file: File | null; source: string; license: string }>({ kind: 'video', file: null, source: '', license: '' })
  const cats = useApi<Category[]>('/api/categories')

  const load = useCallback(async () => {
    try {
      const s = await api.get<VocabDetail>(`/api/vocabulary/${Number(id)}`)
      setSign(s)
      setForm({
        gloss: s.gloss, meaning: s.meaning, category_slug: s.category_slug ?? '', aliases: s.aliases.join(', '),
        how_to: s.how_to, handshape: s.handshape, tips: s.tips, movement: s.movement, verified: s.verified,
        source: s.source, content_license: s.content_license,
      })
    } catch (e) {
      setError(errMsg(e, 'Could not load the sign'))
    }
  }, [id])
  useEffect(() => {
    load()
  }, [load])

  const save = async (e: FormEvent) => {
    e.preventDefault()
    setBusy('save')
    setError(null)
    setMsg(null)
    try {
      const s = await api.patch<VocabDetail>(`/api/admin/vocabulary/${sign!.id}`, {
        ...form,
        category_slug: form.category_slug || null,
        aliases: String(form.aliases).split(',').map((a) => a.trim()).filter(Boolean),
      })
      setSign(s)
      setMsg('Saved')
    } catch (err) {
      setError(errMsg(err, 'Could not save'))
    } finally {
      setBusy(null)
    }
  }

  const doUpload = async (e: FormEvent) => {
    e.preventDefault()
    setUploadError(null)
    if (!upload.file) return setUploadError('Choose a file to upload')
    if (!upload.source.trim() || !upload.license.trim()) return setUploadError('Source and licence are required for every asset')
    const fd = new FormData()
    fd.append('kind', upload.kind)
    fd.append('file', upload.file)
    fd.append('source', upload.source)
    fd.append('license', upload.license)
    setBusy('upload')
    try {
      await api.upload(`/api/admin/vocabulary/${sign!.id}/assets`, fd)
      setUpload({ ...upload, file: null })
      const input = document.getElementById('asset-file') as HTMLInputElement | null
      if (input) input.value = ''
      setMsg('Asset uploaded')
      await load()
    } catch (err) {
      setUploadError(errMsg(err, 'Upload failed'))
    } finally {
      setBusy(null)
    }
  }

  const removeAsset = async (assetId: number) => {
    if (!window.confirm('Delete this asset file permanently?')) return
    try {
      await api.del(`/api/admin/assets/${assetId}`)
      await load()
    } catch (err) {
      setError(errMsg(err, 'Could not delete the asset'))
    }
  }

  const removeSign = async () => {
    if (!sign || !window.confirm(`Delete the sign "${sign.gloss}" and all its media permanently?`)) return
    try {
      await api.del(`/api/admin/vocabulary/${sign.id}`)
      navigate('/admin/vocabulary')
    } catch (err) {
      setError(errMsg(err, 'Could not delete the sign'))
    }
  }

  if (!sign) return error ? <ErrorBox message={error} /> : <PageLoader />
  const set = (k: string) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value })
  const accept = { video: '.mp4,.webm', image: '.png,.jpg,.jpeg,.webp', animation: '.json' }[upload.kind]

  return (
    <div className="space-y-4">
      <Link to="/admin/vocabulary" className="font-extrabold text-ink-500 hover:text-ink-900">
        Back to vocabulary
      </Link>
      {error && <ErrorBox message={error} />}
      {msg && <Notice tone="success">{msg}</Notice>}
      <div className="grid gap-6 lg:grid-cols-2 [&>*]:min-w-0">
        <form onSubmit={save} className="card space-y-3 p-5" noValidate>
          <h2 className="text-xl font-black">
            {sign.label} <span className="text-sm font-bold text-ink-300">#{sign.id}</span>
          </h2>
          <label className="flex items-center gap-2 font-extrabold">
            <input type="checkbox" className="h-5 w-5 accent-leaf-500" checked={Boolean(form.verified)} onChange={(e) => setForm({ ...form, verified: e.target.checked })} />
            Verified (content reviewed by a knowledgeable signer)
          </label>
          <Field label="Display name" name="gloss" value={String(form.gloss)} onChange={set('gloss')} maxLength={60} />
          <div>
            <label className="label" htmlFor="edit-cat">Category</label>
            <select id="edit-cat" className="input" value={String(form.category_slug)} onChange={set('category_slug')}>
              <option value="">None</option>
              {cats.data?.map((c) => <option key={c.id} value={c.slug}>{c.name}</option>)}
            </select>
          </div>
          <Field label="English words (comma separated)" name="aliases" value={String(form.aliases)} onChange={set('aliases')} />
          <Field label="Meaning" name="meaning" value={String(form.meaning)} onChange={set('meaning')} maxLength={2000} />
          <Field label="Handshape" name="handshape" value={String(form.handshape)} onChange={set('handshape')} maxLength={120} />
          <div>
            <label className="label" htmlFor="edit-howto">How to sign it (one step per line)</label>
            <textarea id="edit-howto" className="input min-h-28" value={String(form.how_to)} onChange={set('how_to')} maxLength={4000} />
          </div>
          <Field label="Tips" name="tips" value={String(form.tips)} onChange={set('tips')} maxLength={2000} />
          <Field label="Content source" name="source" value={String(form.source)} onChange={set('source')} maxLength={200} />
          <Field label="Content licence" name="content_license" value={String(form.content_license)} onChange={set('content_license')} maxLength={80} />
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="btn btn-primary" disabled={busy === 'save'}>
              {busy === 'save' ? <Spinner /> : <Save className="h-4 w-4" />} Save
            </button>
            {!sign.lesson_id && (
              <button type="button" className="btn btn-danger" onClick={removeSign}>
                <Trash2 className="h-4 w-4" /> Delete sign
              </button>
            )}
          </div>
          {sign.lesson_id && <p className="text-xs font-semibold text-ink-500">Part of a lesson: it cannot be deleted.</p>}
        </form>
        <div className="space-y-4">
          <div className="card p-5">
            <h2 className="mb-3 text-xl font-black">Media preview</h2>
            <SignMedia sign={sign} />
            {sign.assets.length > 0 && (
              <ul className="mt-4 divide-y-2 divide-line text-sm">
                {sign.assets.map((a) => (
                  <li key={a.id} className="flex items-center gap-2 py-2">
                    <span className="w-20 font-extrabold uppercase text-ink-500">{a.kind}</span>
                    <a href={a.url} target="_blank" rel="noreferrer" className="min-w-0 flex-1 truncate font-semibold text-brand-600">
                      {a.url.split('/').pop()}
                    </a>
                    <span className="text-xs text-ink-300">{Math.round(a.size_bytes / 1024)} KB</span>
                    <button type="button" onClick={() => removeAsset(a.id)} className="rounded-lg p-1 text-ink-300 hover:text-red-500" aria-label={`Delete ${a.kind}`}>
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <form onSubmit={doUpload} className="card space-y-3 p-5">
            <h2 className="flex items-center gap-2 text-xl font-black">
              <Upload className="h-5 w-5" /> Upload media
            </h2>
            <div>
              <label className="label" htmlFor="asset-kind">Type</label>
              <select id="asset-kind" className="input" value={upload.kind} onChange={(e) => setUpload({ ...upload, kind: e.target.value })}>
                <option value="video">Video (.mp4, .webm - max 50 MB)</option>
                <option value="image">Image (.png, .jpg, .webp - max 5 MB)</option>
                <option value="animation">Animation (.json visionsign-anim/1)</option>
              </select>
            </div>
            <input id="asset-file" type="file" accept={accept} className="block w-full text-sm font-semibold" onChange={(e) => setUpload({ ...upload, file: e.target.files?.[0] ?? null })} aria-label="Media file" />
            <Field label="Source" name="asset_source" value={upload.source} onChange={(e) => setUpload({ ...upload, source: e.target.value })} hint="Who recorded / created it" maxLength={200} />
            <Field label="Licence" name="asset_license" value={upload.license} onChange={(e) => setUpload({ ...upload, license: e.target.value })} hint="e.g. CC BY 4.0, or 'own recording, permission given'" maxLength={80} />
            {uploadError && <ErrorBox message={uploadError} />}
            <button type="submit" className="btn btn-primary" disabled={busy === 'upload'}>
              {busy === 'upload' ? <Spinner /> : <Upload className="h-4 w-4" />} Upload
            </button>
            <p className="text-xs font-semibold text-ink-500">Only upload media you have the right to use. Files are checked by type and content.</p>
          </form>
        </div>
      </div>
    </div>
  )
}

export function AdminImport() {
  const [file, setFile] = useState<File | null>(null)
  const [result, setResult] = useState<ImportResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const run = async (dryRun: boolean) => {
    if (!file) return setError('Choose a CSV or JSON file')
    const fd = new FormData()
    fd.append('file', file)
    fd.append('dry_run', String(dryRun))
    setBusy(true)
    setError(null)
    try {
      setResult(await api.upload<ImportResult>('/api/admin/vocabulary/import', fd))
    } catch (e) {
      setError(errMsg(e, 'Import failed'))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="grid gap-6 lg:grid-cols-2 [&>*]:min-w-0">
      <div className="card space-y-4 p-5">
        <h2 className="text-xl font-black">Import vocabulary</h2>
        <p className="text-sm font-semibold text-ink-500">
          CSV with a header row: <code className="break-all rounded bg-gray-100 px-1">label,gloss,category,kind,aliases,meaning,handshape,movement,how_to,tips,verified,source,license</code>. Separate
          aliases with <code>|</code>. Or a JSON list of objects with the same keys. Rows are matched by label: new labels are created, existing ones updated, and empty cells keep existing values. If any row
          has an error, nothing is saved.
        </p>
        <input type="file" accept=".csv,.json" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null) }} className="block w-full text-sm font-semibold" aria-label="Vocabulary file" />
        {error && <ErrorBox message={error} />}
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn btn-ghost" onClick={() => run(true)} disabled={busy}>
            {busy && <Spinner />} Validate (dry run)
          </button>
          <button type="button" className="btn btn-primary" onClick={() => run(false)} disabled={busy}>
            {busy ? <Spinner /> : <FileUp className="h-4 w-4" />} Import
          </button>
        </div>
      </div>
      <div className="card p-5">
        <h2 className="mb-3 text-xl font-black">Result</h2>
        {!result ? (
          <p className="font-semibold text-ink-300">Run a dry run first to check the file.</p>
        ) : (
          <div className="space-y-3">
            <Notice tone={result.errors.length ? 'warn' : 'success'}>
              {result.dry_run ? 'Dry run (nothing saved): ' : result.errors.length ? 'Nothing saved: ' : 'Saved: '}
              {result.created} new, {result.updated} updated{result.errors.length ? `, ${result.errors.length} errors` : ''}
            </Notice>
            {result.errors.length > 0 && (
              <ul className="max-h-80 space-y-1 overflow-y-auto text-sm">
                {result.errors.map((e, i) => (
                  <li key={i} className="font-semibold text-red-700">
                    Row {e.row}
                    {e.label ? ` (${e.label})` : ''}: {e.message}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </div>
  )
}

export function AdminUsers() {
  const { user: me } = useAuth()
  const [q, setQ] = useState('')
  const [page, setPage] = useState(1)
  const path = useMemo(() => `/api/admin/users${qs({ q: q.trim() || undefined, page, page_size: 25 })}`, [q, page])
  const { data, error, reload } = useApi<Paged<AdminUserRow>>(path)
  const [actionError, setActionError] = useState<string | null>(null)
  const patch = async (id: number, body: Partial<Pick<AdminUserRow, 'role' | 'is_active'>>) => {
    setActionError(null)
    try {
      await api.patch(`/api/admin/users/${id}`, body)
      reload()
    } catch (e) {
      setActionError(errMsg(e, 'Update failed'))
    }
  }
  return (
    <div className="card space-y-3 p-5">
      <input className="input" placeholder="Search users" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} aria-label="Search users" />
      {(error || actionError) && <ErrorBox message={error?.message ?? actionError ?? ''} />}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-xs font-extrabold uppercase text-ink-500">
            <tr>
              <th className="py-2">User</th>
              <th>Role</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody className="divide-y-2 divide-line">
            {data?.items.map((u) => (
              <tr key={u.id}>
                <td className="py-2">
                  <span className="font-bold">{u.display_name}</span>
                  <span className="block text-xs text-ink-300">@{u.username} - {u.email}</span>
                </td>
                <td>
                  <select className="rounded-lg border-2 border-line bg-white px-2 py-1 text-sm font-bold" value={u.role} disabled={u.id === me?.id} onChange={(e) => patch(u.id, { role: e.target.value as AdminUserRow['role'] })} aria-label={`Role of ${u.username}`}>
                    <option value="learner">Learner</option>
                    <option value="admin">Admin</option>
                  </select>
                </td>
                <td className={`font-bold ${u.is_active ? 'text-leaf-600' : 'text-red-600'}`}>{u.is_active ? 'Active' : 'Disabled'}</td>
                <td className="text-right">
                  {u.id !== me?.id && (
                    <button type="button" className="text-xs font-extrabold text-ink-500 hover:text-ink-900" onClick={() => patch(u.id, { is_active: !u.is_active })}>
                      {u.is_active ? 'Disable' : 'Enable'}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data && <Pagination page={data.page} pages={data.pages} total={data.total} onPage={setPage} />}
    </div>
  )
}
