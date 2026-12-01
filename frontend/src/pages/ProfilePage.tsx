import { Award, BadgeCheck, CheckCircle2, Flame, MailWarning, Star, Target, XCircle } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ErrorBox, Field, Notice, PageHeader, PageLoader, ProgressBar, Spinner, StatCard } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { useApi } from '../hooks/useApi'
import { ApiError, api } from '../lib/api'
import type { ProfileStats, User } from '../lib/types'
import { QuestList } from './HomePage'

function AccountSettings() {
  const { user, setUser, logout } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState(user?.display_name ?? '')
  const [nameMsg, setNameMsg] = useState<string | null>(null)
  const [nameErr, setNameErr] = useState<string | null>(null)
  const [pw, setPw] = useState({ current: '', next: '', confirm: '' })
  const [pwErrors, setPwErrors] = useState<Record<string, string>>({})
  const [pwError, setPwError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [verifyMsg, setVerifyMsg] = useState<string | null>(null)

  if (!user) return null

  const saveName = async (e: FormEvent) => {
    e.preventDefault()
    setNameMsg(null)
    setNameErr(null)
    if (!name.trim()) return setNameErr('Name is required')
    setBusy('name')
    try {
      setUser(await api.patch<User>('/api/auth/me', { display_name: name.trim() }))
      setNameMsg('Saved')
    } catch (err) {
      setNameErr(err instanceof ApiError ? err.message : 'Could not save')
    } finally {
      setBusy(null)
    }
  }

  const changePassword = async (e: FormEvent) => {
    e.preventDefault()
    const errs: Record<string, string> = {}
    if (!pw.current) errs.current = 'Enter your current password'
    if (pw.next.length < 8 || !/[A-Za-z]/.test(pw.next) || !/\d/.test(pw.next)) errs.next = 'At least 8 characters, with a letter and a number'
    if (pw.confirm !== pw.next) errs.confirm = 'Passwords do not match'
    setPwErrors(errs)
    if (Object.keys(errs).length) return
    setBusy('pw')
    setPwError(null)
    try {
      await api.post('/api/auth/change-password', { current_password: pw.current, new_password: pw.next })
      await logout()
      navigate('/login', { replace: true })
    } catch (err) {
      setPwError(err instanceof ApiError ? err.message : 'Could not change password')
    } finally {
      setBusy(null)
    }
  }

  const resendVerification = async () => {
    setBusy('verify')
    try {
      const r = await api.post<{ message: string }>('/api/auth/verify-email/request')
      setVerifyMsg(r.message)
    } catch (err) {
      setVerifyMsg(err instanceof ApiError ? err.message : 'Could not send email')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="grid gap-5 md:grid-cols-2">
      <div className="card space-y-4 p-6">
        <h2 className="text-xl font-black">Account</h2>
        <div className="text-sm font-semibold text-ink-500">
          <p>
            <b className="text-ink-900">@{user.username}</b> - {user.email}
          </p>
          <p className="mt-1">Member since {new Date(user.created_at + 'Z').toLocaleDateString()}</p>
        </div>
        {user.is_verified ? (
          <Notice tone="success">
            <span className="flex items-center gap-2">
              <BadgeCheck className="h-4 w-4" /> Email verified
            </span>
          </Notice>
        ) : (
          <div className="space-y-2">
            <Notice tone="warn">
              <span className="flex items-center gap-2">
                <MailWarning className="h-4 w-4" /> Email not verified yet
              </span>
            </Notice>
            <button type="button" className="btn btn-ghost w-full" onClick={resendVerification} disabled={busy === 'verify'}>
              {busy === 'verify' && <Spinner />} Resend verification email
            </button>
            {verifyMsg && <p className="text-sm font-bold text-ink-500">{verifyMsg}</p>}
          </div>
        )}
        <form onSubmit={saveName} className="space-y-3" noValidate>
          <Field label="Display name" name="display_name" value={name} maxLength={60} onChange={(e) => setName(e.target.value)} error={nameErr ?? undefined} />
          <button type="submit" className="btn btn-primary" disabled={busy === 'name'}>
            {busy === 'name' && <Spinner />} Save name
          </button>
          {nameMsg && <span className="ml-3 text-sm font-bold text-leaf-600">{nameMsg}</span>}
        </form>
      </div>
      <form onSubmit={changePassword} className="card space-y-4 p-6" noValidate>
        <h2 className="text-xl font-black">Change password</h2>
        {pwError && <ErrorBox message={pwError} />}
        <Field label="Current password" name="current" type="password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} error={pwErrors.current} />
        <Field label="New password" name="next" type="password" autoComplete="new-password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} error={pwErrors.next} />
        <Field label="Confirm new password" name="confirm" type="password" autoComplete="new-password" value={pw.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} error={pwErrors.confirm} />
        <p className="text-xs font-semibold text-ink-500">You will be logged out of all devices after changing your password.</p>
        <button type="submit" className="btn btn-primary" disabled={busy === 'pw'}>
          {busy === 'pw' && <Spinner />} Change password
        </button>
      </form>
    </div>
  )
}

export default function ProfilePage() {
  const { user } = useAuth()
  const { data, loading, error, reload } = useApi<ProfileStats>('/api/progress/stats')
  if (loading && !data) return <PageLoader />
  if (error) return <ErrorBox message={error.message} onRetry={reload} />
  if (!data || !user) return null
  const { stats } = data

  return (
    <div className="space-y-8">
      <PageHeader title={user.display_name} subtitle={`Level ${stats.level} learner`} />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard icon={<Star className="h-7 w-7 text-sun-500" />} tint="bg-sun-100" label="Total XP" value={stats.total_xp} />
        <StatCard icon={<Flame className="h-7 w-7 text-flame-500" />} tint="bg-flame-100" label={`Streak - best ${stats.longest_streak}`} value={`${stats.current_streak} ${stats.current_streak === 1 ? 'day' : 'days'}`} />
        <StatCard icon={<Award className="h-7 w-7 text-brand-500" />} tint="bg-brand-100" label="Lessons" value={`${stats.lessons_completed}/${stats.total_lessons}`} />
        <StatCard icon={<Target className="h-7 w-7 text-purple-600" />} tint="bg-purple-100" label="Accuracy" value={`${data.practice.accuracy_percent}%`} />
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <div className="card space-y-4 p-6">
          <h2 className="text-xl font-black">Learning progress</h2>
          <div>
            <div className="mb-1 flex justify-between text-sm font-extrabold">
              <span>Level {stats.level}</span>
              <span className="text-ink-500">
                {stats.xp_into_level}/{stats.xp_for_next_level} XP
              </span>
            </div>
            <ProgressBar value={(100 * stats.xp_into_level) / stats.xp_for_next_level} color="bg-sun-500" label="Level progress" />
          </div>
          {data.units.map((u) => (
            <div key={u.unit_id}>
              <div className="mb-1 flex justify-between text-sm font-extrabold">
                <span>{u.title}</span>
                <span className="text-ink-500">
                  {u.completed_lessons}/{u.total_lessons}
                </span>
              </div>
              <ProgressBar value={u.progress_percent} label={u.title} />
            </div>
          ))}
        </div>
        <div className="card p-6">
          <h2 className="mb-4 text-xl font-black">Daily tasks</h2>
          <QuestList quests={data.quests} />
        </div>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <div className="card p-6">
          <h2 className="text-xl font-black">Sign tests</h2>
          <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
            <div className="rounded-2xl bg-gray-50 p-3">
              <dt className="text-[10px] font-extrabold uppercase tracking-wider text-ink-500">Taken</dt>
              <dd className="text-2xl font-black">{data.tests.tests_taken}</dd>
            </div>
            <div className="rounded-2xl bg-gray-50 p-3">
              <dt className="text-[10px] font-extrabold uppercase tracking-wider text-ink-500">Most recent</dt>
              <dd className="text-2xl font-black">{data.tests.most_recent_score === null ? '-' : `${data.tests.most_recent_score}%`}</dd>
            </div>
            <div className="rounded-2xl bg-gray-50 p-3">
              <dt className="text-[10px] font-extrabold uppercase tracking-wider text-ink-500">Highest</dt>
              <dd className="text-2xl font-black">{data.tests.highest_score === null ? '-' : `${data.tests.highest_score}%`}</dd>
            </div>
          </dl>
          <Link to="/tests" className="btn btn-ghost mt-4 w-full">
            View tests
          </Link>
        </div>
        <div className="card p-6">
          <h2 className="text-xl font-black">Recent practice</h2>
          <p className="text-sm font-semibold text-ink-500">
            {data.practice.correct_attempts} correct of {data.practice.total_attempts} attempts
          </p>
          {data.recent_attempts.length === 0 ? (
            <p className="mt-4 font-semibold text-ink-300">No practice attempts yet.</p>
          ) : (
            <ul className="mt-3 divide-y-2 divide-line">
              {data.recent_attempts.map((a) => (
                <li key={a.id} className="flex items-center gap-3 py-2 text-sm">
                  {a.is_correct ? <CheckCircle2 className="h-5 w-5 shrink-0 text-leaf-500" /> : <XCircle className="h-5 w-5 shrink-0 text-red-500" />}
                  <span className="flex-1 font-bold">
                    {a.sign_label} <span className="font-semibold text-ink-500">- predicted {a.predicted_label ?? 'none'}</span>
                  </span>
                  <span className="font-bold text-ink-500">{Math.round(a.confidence * 100)}%</span>
                  <span className="rounded-full bg-gray-100 px-2 text-xs font-bold text-ink-500">{a.mode}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <AccountSettings />
    </div>
  )
}
