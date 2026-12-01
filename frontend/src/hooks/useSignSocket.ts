import { useCallback, useEffect, useRef, useState } from 'react'
import { getValidAccessToken, wsUrl } from '../lib/api'
import type { ServerEvent } from '../lib/types'

export type SocketStatus = 'disconnected' | 'connecting' | 'connected' | 'error'

/**
 * WebSocket connection to /ws/asl, /ws/practice or /ws/translate.
 * Authenticates with a first {"type":"auth"} message so the token never appears in URLs or logs.
 */
export function useSignSocket(path: string, onEvent: (e: ServerEvent) => void) {
  const wsRef = useRef<WebSocket | null>(null)
  const handler = useRef(onEvent)
  const [status, setStatus] = useState<SocketStatus>('disconnected')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    handler.current = onEvent
  }, [onEvent])

  const disconnect = useCallback(() => {
    const ws = wsRef.current
    wsRef.current = null
    if (ws && ws.readyState <= WebSocket.OPEN) ws.close(1000)
    setStatus('disconnected')
  }, [])

  const connect = useCallback(async (): Promise<boolean> => {
    if (wsRef.current && wsRef.current.readyState <= WebSocket.OPEN) return true
    setError(null)
    setStatus('connecting')
    const token = await getValidAccessToken()
    if (!token) {
      setStatus('error')
      setError('Your session has expired. Please log in again.')
      return false
    }
    return new Promise<boolean>((resolve) => {
      let settled = false
      const ws = new WebSocket(wsUrl(path))
      wsRef.current = ws
      ws.onopen = () => ws.send(JSON.stringify({ type: 'auth', token }))
      ws.onmessage = (msg) => {
        let data: ServerEvent
        try {
          data = JSON.parse(msg.data)
        } catch {
          return
        }
        if (data.type === 'ready') {
          setStatus('connected')
          if (!settled) {
            settled = true
            resolve(true)
          }
        }
        if (data.type === 'error' && data.code === 'unauthorized') {
          setError(data.message)
        }
        handler.current(data)
      }
      ws.onerror = () => {
        setError('Could not connect to the recognition server.')
      }
      ws.onclose = (ev) => {
        if (wsRef.current === ws) wsRef.current = null
        setStatus(ev.code === 1000 ? 'disconnected' : 'error')
        if (ev.code === 4401) setError('Authentication failed. Please log in again.')
        else if (ev.code !== 1000 && ev.code !== 1001) setError((prev) => prev ?? 'Connection to the server was lost.')
        if (!settled) {
          settled = true
          resolve(false)
        }
      }
    })
  }, [path])

  const send = useCallback((payload: Record<string, unknown>) => {
    const ws = wsRef.current
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(payload))
      return true
    }
    return false
  }, [])

  /** For high-rate live data (keypoints at ~30 FPS): dropped instead of queued when the connection is backed up. */
  const sendLive = useCallback((payload: Record<string, unknown>) => {
    const ws = wsRef.current
    if (ws && ws.readyState === WebSocket.OPEN && ws.bufferedAmount < 256 * 1024) {
      ws.send(JSON.stringify(payload))
      return true
    }
    return false
  }, [])

  useEffect(() => disconnect, [disconnect])

  return { status, error, connect, disconnect, send, sendLive }
}
