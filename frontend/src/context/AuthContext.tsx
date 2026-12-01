import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, SESSION_EXPIRED_EVENT, tokenStore } from '../lib/api'
import type { AuthResponse, User } from '../lib/types'

interface RegisterInput {
  email: string
  username: string
  display_name: string
  password: string
}

interface AuthState {
  user: User | null
  loading: boolean
  login: (identifier: string, password: string) => Promise<User>
  register: (input: RegisterInput) => Promise<User>
  logout: () => Promise<void>
  setUser: (u: User) => void
  reloadUser: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const reloadUser = useCallback(async () => {
    if (!tokenStore.get()) {
      setUser(null)
      return
    }
    try {
      setUser(await api.get<User>('/api/auth/me'))
    } catch {
      tokenStore.clear()
      setUser(null)
    }
  }, [])

  useEffect(() => {
    reloadUser().finally(() => setLoading(false))
    const onExpired = () => {
      tokenStore.clear()
      setUser(null)
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired)
  }, [reloadUser])

  const login = useCallback(async (identifier: string, password: string) => {
    const data = await api.post<AuthResponse>('/api/auth/login', { identifier, password }, false)
    tokenStore.set(data.tokens)
    setUser(data.user)
    return data.user
  }, [])

  const register = useCallback(async (input: RegisterInput) => {
    const data = await api.post<AuthResponse>('/api/auth/register', input, false)
    tokenStore.set(data.tokens)
    setUser(data.user)
    return data.user
  }, [])

  const logout = useCallback(async () => {
    const tokens = tokenStore.get()
    tokenStore.clear()
    setUser(null)
    if (tokens) {
      try {
        await api.post('/api/auth/logout', { refresh_token: tokens.refresh_token }, false)
      } catch {
        /* already logged out locally */
      }
    }
  }, [])

  const value = useMemo(
    () => ({ user, loading, login, register, logout, setUser, reloadUser }),
    [user, loading, login, register, logout, reloadUser],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
