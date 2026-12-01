import { CheckCircle2, MailCheck } from 'lucide-react'
import { useEffect, useRef, useState, type ChangeEvent, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { ApiError, api } from '../lib/api'
import type { User } from '../lib/types'
import { ErrorBox, Field, Notice, PageLoader, Spinner } from '../components/ui'

const PASSWORD_HINT = 'At least 8 characters, with a letter and a number.'

function validPassword(p: string) {
  return p.length >= 8 && /[A-Za-z]/.test(p) && /\d/.test(p)
}

function AuthCard({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <div className="mx-auto max-w-md">
      <div className="card p-6 sm:p-8">
        <h1 className="text-center text-3xl font-black">{title}</h1>
        {subtitle && <p className="mt-2 text-center font-semibold text-ink-500">{subtitle}</p>}
        <div className="mt-6">{children}</div>
      </div>
    </div>
  )
}

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? '/'
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const errs: Record<string, string> = {}
    if (!identifier.trim()) errs.identifier = 'Enter your email or username'
    if (!password) errs.password = 'Enter your password'
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    setError(null)
    try {
      await login(identifier.trim(), password)
      navigate(from, { replace: true })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Login failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthCard title="Log in" subtitle="Continue your ASL journey">
      <form onSubmit={submit} className="space-y-4" noValidate>
        {error && <ErrorBox message={error} />}
        <Field label="Email or username" name="identifier" autoComplete="username" value={identifier} onChange={(e) => setIdentifier(e.target.value)} error={errors.identifier} autoFocus />
        <Field label="Password" name="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} error={errors.password} />
        <div className="text-right">
          <Link to="/forgot-password" className="text-sm font-extrabold text-brand-500 hover:underline">
            Forgot password?
          </Link>
        </div>
        <button type="submit" className="btn btn-primary w-full" disabled={busy}>
          {busy && <Spinner />} Log in
        </button>
        <p className="text-center text-sm font-semibold text-ink-500">
          New to VisionSign?{' '}
          <Link to="/register" className="font-extrabold text-brand-500 hover:underline">
            Create an account
          </Link>
        </p>
      </form>
    </AuthCard>
  )
}

export function RegisterPage() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ display_name: '', username: '', email: '', password: '', confirm: '' })
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const set = (k: keyof typeof form) => (e: ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [k]: e.target.value }))

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const errs: Record<string, string> = {}
    if (!form.display_name.trim()) errs.display_name = 'Enter your name'
    if (!/^[a-zA-Z0-9_]{3,30}$/.test(form.username)) errs.username = '3-30 letters, numbers or underscores'
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) errs.email = 'Enter a valid email address'
    if (!validPassword(form.password)) errs.password = PASSWORD_HINT
    if (form.confirm !== form.password) errs.confirm = 'Passwords do not match'
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    setError(null)
    try {
      await register({ display_name: form.display_name.trim(), username: form.username, email: form.email.trim(), password: form.password })
      navigate('/', { replace: true, state: { welcome: true } })
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors(err.fieldErrors())
        setError(err.message)
      } else setError('Registration failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthCard title="Create your account" subtitle="Learn ASL with real-time feedback">
      <form onSubmit={submit} className="space-y-4" noValidate>
        {error && <ErrorBox message={error} />}
        <Field label="Name" name="display_name" autoComplete="name" value={form.display_name} onChange={set('display_name')} error={errors.display_name} autoFocus />
        <Field label="Username" name="username" autoComplete="username" value={form.username} onChange={set('username')} error={errors.username} />
        <Field label="Email" name="email" type="email" autoComplete="email" value={form.email} onChange={set('email')} error={errors.email} />
        <Field label="Password" name="password" type="password" autoComplete="new-password" value={form.password} onChange={set('password')} error={errors.password} hint={PASSWORD_HINT} />
        <Field label="Confirm password" name="confirm" type="password" autoComplete="new-password" value={form.confirm} onChange={set('confirm')} error={errors.confirm} />
        <button type="submit" className="btn btn-primary w-full" disabled={busy}>
          {busy && <Spinner />} Sign up
        </button>
        <p className="text-center text-sm font-semibold text-ink-500">
          Already have an account?{' '}
          <Link to="/login" className="font-extrabold text-brand-500 hover:underline">
            Log in
          </Link>
        </p>
      </form>
    </AuthCard>
  )
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [err, setErr] = useState<string | undefined>()
  const [error, setError] = useState<string | null>(null)
  const [sent, setSent] = useState(false)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return setErr('Enter a valid email address')
    setErr(undefined)
    setBusy(true)
    setError(null)
    try {
      await api.post('/api/auth/password/forgot', { email: email.trim() }, false)
      setSent(true)
    } catch (e2) {
      setError(e2 instanceof ApiError ? e2.message : 'Request failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthCard title="Forgot password" subtitle="We will email you a link to reset it">
      {sent ? (
        <div className="space-y-4 text-center">
          <MailCheck className="mx-auto h-12 w-12 text-leaf-500" />
          <Notice tone="success">If an account exists for {email}, a reset link has been sent. The link is valid for 60 minutes.</Notice>
          <Link to="/login" className="btn btn-ghost w-full">
            Back to log in
          </Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          {error && <ErrorBox message={error} />}
          <Field label="Email" name="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} error={err} autoFocus />
          <button type="submit" className="btn btn-primary w-full" disabled={busy}>
            {busy && <Spinner />} Send reset link
          </button>
        </form>
      )}
    </AuthCard>
  )
}

export function ResetPasswordPage() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const errs: Record<string, string> = {}
    if (!validPassword(password)) errs.password = PASSWORD_HINT
    if (confirm !== password) errs.confirm = 'Passwords do not match'
    setErrors(errs)
    if (Object.keys(errs).length) return
    setBusy(true)
    setError(null)
    try {
      await api.post('/api/auth/password/reset', { token, new_password: password }, false)
      setDone(true)
    } catch (e2) {
      setError(e2 instanceof ApiError ? e2.message : 'Reset failed')
    } finally {
      setBusy(false)
    }
  }

  if (!token) {
    return (
      <AuthCard title="Reset password">
        <ErrorBox message="This reset link is missing its token. Request a new link." />
        <Link to="/forgot-password" className="btn btn-ghost mt-4 w-full">
          Request a new link
        </Link>
      </AuthCard>
    )
  }

  return (
    <AuthCard title="Choose a new password">
      {done ? (
        <div className="space-y-4 text-center">
          <CheckCircle2 className="mx-auto h-12 w-12 text-leaf-500" />
          <Notice tone="success">Your password has been reset. All other sessions were signed out.</Notice>
          <Link to="/login" className="btn btn-primary w-full">
            Log in
          </Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          {error && <ErrorBox message={error} />}
          <Field label="New password" name="password" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} error={errors.password} hint={PASSWORD_HINT} autoFocus />
          <Field label="Confirm password" name="confirm" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} error={errors.confirm} />
          <button type="submit" className="btn btn-primary w-full" disabled={busy}>
            {busy && <Spinner />} Reset password
          </button>
        </form>
      )}
    </AuthCard>
  )
}

export function VerifyEmailPage() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const { user, setUser } = useAuth()
  const [state, setState] = useState<'loading' | 'ok' | 'error'>(token ? 'loading' : 'error')
  const [message, setMessage] = useState(token ? '' : 'This verification link is missing its token.')
  const ran = useRef(false)

  useEffect(() => {
    if (!token || ran.current) return
    ran.current = true
    api
      .post<User>('/api/auth/verify-email/confirm', { token }, false)
      .then((u) => {
        setState('ok')
        if (user && user.id === u.id) setUser(u)
      })
      .catch((e) => {
        setState('error')
        setMessage(e instanceof ApiError ? e.message : 'Verification failed')
      })
  }, [token, user, setUser])

  return (
    <AuthCard title="Email verification">
      {state === 'loading' && <PageLoader label="Verifying your email..." />}
      {state === 'ok' && (
        <div className="space-y-4 text-center">
          <CheckCircle2 className="mx-auto h-12 w-12 text-leaf-500" />
          <Notice tone="success">Your email address is verified.</Notice>
          <Link to="/" className="btn btn-primary w-full">
            Continue
          </Link>
        </div>
      )}
      {state === 'error' && (
        <div className="space-y-4">
          <ErrorBox message={message} />
          <p className="text-sm font-semibold text-ink-500">You can request a new verification email from your profile.</p>
          <Link to="/profile" className="btn btn-ghost w-full">
            Go to profile
          </Link>
        </div>
      )}
    </AuthCard>
  )
}
