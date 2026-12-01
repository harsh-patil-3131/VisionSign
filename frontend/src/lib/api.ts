// REST client: JSON requests with the access token, automatic refresh-token rotation on 401.
import type { AuthResponse, TokenPair } from './types'

const API_BASE: string = import.meta.env.VITE_API_URL ?? ''
const TOKEN_KEY = 'visionsign.tokens'

export class ApiError extends Error {
  status: number
  code: string
  details?: { field: string | null; message: string }[]

  constructor(status: number, code: string, message: string, details?: ApiError['details']) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }

  /** Validation messages keyed by field name (from 422 responses). */
  fieldErrors(): Record<string, string> {
    const out: Record<string, string> = {}
    for (const d of this.details ?? []) if (d.field) out[d.field] = d.message.replace(/^Value error, /, '')
    return out
  }
}

export const tokenStore = {
  get(): TokenPair | null {
    try {
      const raw = localStorage.getItem(TOKEN_KEY)
      return raw ? (JSON.parse(raw) as TokenPair) : null
    } catch {
      return null
    }
  },
  set(tokens: TokenPair) {
    try {
      localStorage.setItem(TOKEN_KEY, JSON.stringify(tokens))
    } catch {
      /* storage unavailable */
    }
  },
  clear() {
    try {
      localStorage.removeItem(TOKEN_KEY)
    } catch {
      /* storage unavailable */
    }
  },
}

/** Fired when the session can no longer be refreshed; AuthContext logs the user out. */
export const SESSION_EXPIRED_EVENT = 'visionsign:session-expired'

let refreshing: Promise<boolean> | null = null

async function refreshTokens(): Promise<boolean> {
  const current = tokenStore.get()
  if (!current?.refresh_token) return false
  if (!refreshing) {
    refreshing = (async () => {
      try {
        const r = await fetch(`${API_BASE}/api/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: current.refresh_token }),
        })
        if (!r.ok) return false
        const data = (await r.json()) as AuthResponse
        tokenStore.set(data.tokens)
        return true
      } catch {
        return false
      } finally {
        setTimeout(() => (refreshing = null), 0)
      }
    })()
  }
  return refreshing
}

function jwtExpiry(token: string): number {
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return (payload.exp as number) * 1000
  } catch {
    return 0
  }
}

/** Access token that is valid for at least another minute (refreshing if needed). Used for WebSockets. */
export async function getValidAccessToken(): Promise<string | null> {
  let tokens = tokenStore.get()
  if (!tokens) return null
  if (jwtExpiry(tokens.access_token) - Date.now() < 60_000) {
    if (!(await refreshTokens())) {
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
      return null
    }
    tokens = tokenStore.get()
  }
  return tokens?.access_token ?? null
}

interface RequestOptions {
  method?: string
  body?: unknown
  form?: FormData
  auth?: boolean
  signal?: AbortSignal
}

export async function request<T>(path: string, opts: RequestOptions = {}, retried = false): Promise<T> {
  const { method = 'GET', body, form, auth = true, signal } = opts
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (body !== undefined && !form) headers['Content-Type'] = 'application/json'
  const tokens = tokenStore.get()
  if (auth && tokens) headers.Authorization = `Bearer ${tokens.access_token}`

  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: form ?? (body === undefined ? undefined : JSON.stringify(body)),
      signal,
    })
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new ApiError(0, 'network_error', 'Cannot reach the VisionSign server. Is the backend running?')
  }

  if (response.status === 401 && auth && tokens && !retried) {
    if (await refreshTokens()) return request<T>(path, opts, true)
    tokenStore.clear()
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
  }

  if (!response.ok) {
    let data: { error?: string; message?: string; details?: ApiError['details'] } = {}
    try {
      data = await response.json()
    } catch {
      /* non-JSON error */
    }
    throw new ApiError(response.status, data.error ?? 'http_error', data.message ?? `Request failed (${response.status})`, data.details)
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal) => request<T>(path, { signal }),
  post: <T>(path: string, body?: unknown, auth = true) => request<T>(path, { method: 'POST', body: body ?? {}, auth }),
  patch: <T>(path: string, body: unknown) => request<T>(path, { method: 'PATCH', body }),
  put: <T>(path: string) => request<T>(path, { method: 'PUT' }),
  del: <T>(path: string) => request<T>(path, { method: 'DELETE' }),
  upload: <T>(path: string, form: FormData) => request<T>(path, { method: 'POST', form }),
}

/** Build a query string from defined, non-empty params. */
export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') p.set(k, String(v))
  const s = p.toString()
  return s ? `?${s}` : ''
}

export function wsUrl(path: string): string {
  const explicit: string | undefined = import.meta.env.VITE_WS_URL
  if (explicit) return `${explicit.replace(/\/$/, '')}${path}`
  if (API_BASE) return `${API_BASE.replace(/^http/, 'ws').replace(/\/$/, '')}${path}`
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${window.location.host}${path}`
}
