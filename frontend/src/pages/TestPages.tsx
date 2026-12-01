import { ArrowLeft, CheckCircle2, ClipboardCheck, Flag, SkipForward, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import PracticeChecker from '../components/PracticeChecker'
import SignInstructions from '../components/SignCard'
import { ErrorBox, Notice, PageHeader, PageLoader, Spinner } from '../components/ui'
import { useApi } from '../hooks/useApi'
import { ApiError, api } from '../lib/api'
import type { PracticeResultEvent, TestItemResult, TestListItem, TestReport, TestSession } from '../lib/types'

const fmtDate = (iso: string) => new Date(iso + 'Z').toLocaleString()

export function TestsPage() {
  const navigate = useNavigate()
  const { data, loading, error, reload } = useApi<TestListItem[]>('/api/tests')
  const [count, setCount] = useState(5)
  const [busy, setBusy] = useState(false)
  const [startError, setStartError] = useState<string | null>(null)

  const start = async () => {
    setBusy(true)
    setStartError(null)
    try {
      const t = await api.post<TestSession>('/api/tests', { count })
      navigate(`/tests/${t.id}`)
    } catch (e) {
      setStartError(e instanceof ApiError ? e.message : 'Could not start the test')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader title="Sign tests" subtitle="Test yourself on signs from the lessons you have completed." />
      <div className="card space-y-4 p-6">
        <p className="eyebrow text-brand-500">
          <ClipboardCheck className="h-4 w-4" /> New test
        </p>
        <p className="font-semibold text-ink-500">
          You will be asked to perform each sign in front of your camera. Each correct sign earns 10 XP when you finish the test. Signs you skip are reported as not evaluated.
        </p>
        {startError && <ErrorBox message={startError} />}
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 font-extrabold text-ink-700">
            Number of signs
            <select className="rounded-xl border-2 border-line bg-white px-3 py-2" value={count} onChange={(e) => setCount(Number(e.target.value))}>
              {[3, 5, 10, 15].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <button type="button" className="btn btn-primary" onClick={start} disabled={busy}>
            {busy && <Spinner />} Start test
          </button>
        </div>
      </div>
      <div className="card overflow-hidden">
        <h2 className="border-b-2 border-line px-6 py-4 text-xl font-black">History</h2>
        {loading && !data ? (
          <PageLoader />
        ) : error ? (
          <div className="p-4">
            <ErrorBox message={error.message} onRetry={reload} />
          </div>
        ) : data && data.length === 0 ? (
          <p className="p-6 font-semibold text-ink-500">No tests yet.</p>
        ) : (
          <ul className="divide-y-2 divide-line">
            {data?.map((t) => (
              <li key={t.id}>
                <Link to={`/tests/${t.id}`} className="flex items-center gap-4 px-6 py-3 hover:bg-gray-50">
                  <span className="flex-1">
                    <span className="block font-black">Test #{t.id}</span>
                    <span className="text-xs font-bold text-ink-500">{fmtDate(t.started_at)}</span>
                  </span>
                  {t.status === 'completed' ? (
                    <span className="font-black">
                      {t.score}% <span className="text-sm font-bold text-ink-500">({t.correct}/{t.total})</span>
                    </span>
                  ) : (
                    <span className="rounded-full bg-sun-100 px-3 py-1 text-xs font-extrabold text-sun-600">In progress</span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

function ItemRow({ item }: { item: TestItemResult }) {
  return (
    <li className="flex items-center gap-3 px-5 py-3">
      {item.evaluated ? item.correct ? <CheckCircle2 className="h-6 w-6 text-leaf-500" /> : <XCircle className="h-6 w-6 text-red-500" /> : <span className="h-6 w-6 rounded-full border-2 border-dashed border-ink-300" />}
      <span className="flex-1 font-black">{item.sign.gloss}</span>
      {item.evaluated ? (
        <span className="text-right text-sm font-bold text-ink-500">
          predicted {item.best_predicted_label ?? 'none'} - {Math.round(item.best_confidence * 100)}% - {item.votes}/5 votes - {item.attempts} attempt{item.attempts === 1 ? '' : 's'}
        </span>
      ) : (
        <span className="text-sm font-bold text-ink-300">not evaluated</span>
      )}
    </li>
  )
}

function Report({ report }: { report: TestReport }) {
  return (
    <div className="space-y-6">
      <div className="card p-6 text-center">
        <p className="eyebrow justify-center text-brand-500">Test #{report.id} result</p>
        <p className="mt-2 text-5xl font-black">{report.score}%</p>
        <p className="mt-1 font-bold text-ink-500">
          {report.correct} of {report.total} signs correct - +{report.xp_awarded} XP
        </p>
      </div>
      <div className="card overflow-hidden">
        <h2 className="border-b-2 border-line px-5 py-3 font-black">Evaluated signs (sorted by votes, then confidence)</h2>
        {report.evaluated.length === 0 ? <p className="p-5 font-semibold text-ink-500">No signs were evaluated.</p> : <ul className="divide-y-2 divide-line">{report.evaluated.map((i) => <ItemRow key={i.sign.id} item={i} />)}</ul>}
      </div>
      {report.not_evaluated.length > 0 && (
        <div className="card overflow-hidden">
          <h2 className="border-b-2 border-line px-5 py-3 font-black">Not yet evaluated</h2>
          <ul className="divide-y-2 divide-line">
            {report.not_evaluated.map((i) => (
              <ItemRow key={i.sign.id} item={i} />
            ))}
          </ul>
        </div>
      )}
      <div className="flex gap-3">
        <Link to="/tests" className="btn btn-primary">
          New test
        </Link>
        <Link to="/learn" className="btn btn-ghost">
          Back to lessons
        </Link>
      </div>
    </div>
  )
}

export function TestRunPage() {
  const { id } = useParams()
  const testId = Number(id)
  const { data, loading, error, reload, setData } = useApi<TestReport>(`/api/tests/${testId}`)
  const [index, setIndex] = useState(0)
  const [results, setResults] = useState<Record<number, boolean>>({})
  const [finishing, setFinishing] = useState(false)
  const [finishError, setFinishError] = useState<string | null>(null)

  // resume: jump to the first sign without an attempt
  useEffect(() => {
    if (!data || data.status !== 'in_progress') return
    const done: Record<number, boolean> = {}
    data.evaluated.forEach((i) => (done[i.sign.id] = i.correct))
    setResults(done)
    const first = data.signs.findIndex((s) => !(s.id in done))
    setIndex(first === -1 ? data.signs.length - 1 : first)
  }, [data])

  const onResult = useCallback((r: PracticeResultEvent) => {
    setResults((prev) => ({ ...prev, [r.sign_id]: prev[r.sign_id] || r.correct }))
  }, [])

  const finish = async () => {
    setFinishing(true)
    setFinishError(null)
    try {
      setData(await api.post<TestReport>(`/api/tests/${testId}/finish`))
    } catch (e) {
      setFinishError(e instanceof ApiError ? e.message : 'Could not finish the test')
    } finally {
      setFinishing(false)
    }
  }

  if (loading && !data) return <PageLoader />
  if (error) return <ErrorBox message={error.message} onRetry={error.status === 404 ? undefined : reload} />
  if (!data) return null
  if (data.status === 'completed') return <Report report={data} />

  const sign = data.signs[index]
  const answered = Object.keys(results).length

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/tests" className="flex items-center gap-1 font-extrabold text-ink-500 hover:text-ink-900">
          <ArrowLeft className="h-5 w-5" /> Tests
        </Link>
        <span className="font-extrabold text-ink-500">
          Sign {index + 1} of {data.total} - {answered} attempted
        </span>
      </div>
      <div className="flex flex-wrap gap-2">
        {data.signs.map((s, i) => (
          <button
            key={s.id}
            type="button"
            onClick={() => setIndex(i)}
            className={`h-10 min-w-10 rounded-xl border-2 border-b-4 px-3 text-sm font-black ${i === index ? 'border-brand-600 bg-brand-500 text-white' : s.id in results ? (results[s.id] ? 'border-leaf-600 bg-leaf-500 text-white' : 'border-red-300 bg-red-100 text-red-600') : 'border-line bg-white text-ink-500'}`}
            aria-label={`Sign ${i + 1}`}
          >
            {i + 1}
          </button>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-[1fr_1.3fr] [&>*]:min-w-0">
        <div className="card h-fit space-y-4 p-6">
          <SignInstructions sign={sign} compact />
          <Notice>Perform the sign, then move to the next one. You can retry a sign; the best attempt counts.</Notice>
          <div className="flex flex-wrap gap-3">
            <button type="button" className="btn btn-ghost" onClick={() => setIndex((i) => Math.min(data.signs.length - 1, i + 1))} disabled={index >= data.signs.length - 1}>
              <SkipForward className="h-4 w-4" /> Next sign
            </button>
            <button type="button" className="btn btn-success" onClick={finish} disabled={finishing}>
              {finishing ? <Spinner /> : <Flag className="h-4 w-4" />} Finish test
            </button>
          </div>
          {finishError && <ErrorBox message={finishError} />}
        </div>
        <div className="card p-6">
          <PracticeChecker sign={sign} mode="test" testId={data.id} onResult={onResult} />
        </div>
      </div>
    </div>
  )
}
