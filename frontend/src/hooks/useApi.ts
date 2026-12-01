import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, api } from '../lib/api'

/** GET a resource with loading / error state and a reload function. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(Boolean(path))
  const [error, setError] = useState<ApiError | null>(null)
  const ctrl = useRef<AbortController | null>(null)

  const load = useCallback(async () => {
    if (!path) return
    ctrl.current?.abort()
    const c = new AbortController()
    ctrl.current = c
    setLoading(true)
    setError(null)
    try {
      const result = await api.get<T>(path, c.signal)
      if (!c.signal.aborted) setData(result)
    } catch (e) {
      if ((e as Error).name === 'AbortError') return
      setError(e instanceof ApiError ? e : new ApiError(0, 'unknown', 'Something went wrong'))
    } finally {
      if (!c.signal.aborted) setLoading(false)
    }
  }, [path])

  useEffect(() => {
    load()
    return () => ctrl.current?.abort()
  }, [load])

  return { data, loading, error, reload: load, setData }
}
