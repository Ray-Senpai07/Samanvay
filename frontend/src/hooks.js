import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import { subscribe } from './offline/queue.js'

const read = (key, fallback) => {
  try {
    const v = localStorage.getItem(key)
    return v ? JSON.parse(v) : fallback
  } catch {
    return fallback
  }
}
const write = (key, value) => {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* storage full or blocked: ignore */
  }
}

/** Static config (users, sectors, checklist...). Cached so the field app works offline. */
export function useConfig() {
  const [config, setConfig] = useState(() => read('samanvay.config', null))
  useEffect(() => {
    api('/config')
      .then((c) => {
        setConfig(c)
        write('samanvay.config', c)
      })
      .catch(() => {})
  }, [])
  return config
}

/** Live dashboard state: SSE push, falling back to polling every 2s. */
export function useLiveState() {
  const [state, setState] = useState(() => read('samanvay.state', null))
  const [mode, setMode] = useState('connecting') // live | polling | offline
  const [clockOffset, setClockOffset] = useState(0) // server clock - device clock (ms)

  const refresh = useCallback(async () => {
    try {
      const s = await api('/state')
      setState(s)
      setClockOffset(new Date(s.server_time).getTime() - Date.now())
      write('samanvay.state', s)
      return s
    } catch {
      setMode('offline')
      return null
    }
  }, [])

  useEffect(() => {
    let es
    let poll = null
    const startPolling = () => {
      if (poll) return
      setMode('polling')
      poll = setInterval(refresh, 2000)
    }
    const stopPolling = () => {
      clearInterval(poll)
      poll = null
    }
    refresh()
    if ('EventSource' in window) {
      es = new EventSource('/api/stream')
      es.onopen = () => {
        stopPolling()
        setMode('live')
      }
      es.onmessage = () => {
        setMode('live')
        refresh()
      }
      es.onerror = startPolling // EventSource reconnects by itself; poll meanwhile
    } else {
      startPolling()
    }
    return () => {
      es?.close()
      stopPolling()
    }
  }, [refresh])

  return { state, mode, refresh, clockOffset }
}

/** Offline queue items, live. */
export function useQueue() {
  const [items, setItems] = useState([])
  useEffect(() => subscribe(setItems), [])
  return items
}

/** Online/offline flag from the browser. */
export function useOnline() {
  const [online, setOnline] = useState(navigator.onLine)
  useEffect(() => {
    const on = () => setOnline(true)
    const off = () => setOnline(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    return () => {
      window.removeEventListener('online', on)
      window.removeEventListener('offline', off)
    }
  }, [])
  return online
}

/** Demo "login": remembers the picked user per screen. */
export function useUser(screen, fallback = null) {
  const key = `samanvay.user.${screen}`
  const [user, setUserState] = useState(() => read(key, fallback))
  const setUser = (u) => {
    setUserState(u)
    write(key, u)
  }
  return [user, setUser]
}

/** Re-render every `ms` (for countdowns). */
export function useTick(ms = 500) {
  const [, setN] = useState(0)
  const ref = useRef()
  useEffect(() => {
    ref.current = setInterval(() => setN((n) => n + 1), ms)
    return () => clearInterval(ref.current)
  }, [ms])
}
