import { useEffect, useRef, useState } from 'react'

export interface Run {
  id: number
  scope: string
  source: 'manual' | 'schedule'
  status: 'queued' | 'running' | 'completed' | 'failed' | 'paused'
  created_at: string
  finished_at: string | null
  total: number
  processed: number
  shipped: number
  review: number
  waiting: number
  cancelled: number
  errors: number
  message: string
  step_delay_ms: number
}
export interface Review {
  id: number
  run_id: number
  order_no: string
  reason: string
  cause: Cause | null
  movement: string | null
  candidates: string[]
  created_at: string
}
export type Cause = 'payment' | 'stock' | 'address' | 'cancellation' | 'mismatch' | 'screen' | 'system'
export const causes: Record<Cause, string> = {
  payment: 'Ödeme', stock: 'Stok', address: 'Adres', cancellation: 'İptal ve iade',
  mismatch: 'Kayıt uyuşmazlığı', screen: 'Ekran doğrulanamadı', system: 'Teknik hata'
}
export interface Item {
  order_no: string
  status: 'shipped' | 'review' | 'waiting' | 'cancelled' | 'error'
  cause: Cause | null
  message: string
  invoice: string | null
  tracking: string | null
  carrier: string | null
}
export interface RunDetail extends Run {
  items: Item[]
  causes: { cause: Cause, count: number }[]
  events: { id: number, has_screenshot: boolean, at: string, order_no: string | null, message: string, level: 'info' | 'warning' | 'error' }[]
}
export interface Schedule { enabled: boolean, minutes: number, next_at: string | null }
interface Snapshot { runs: Run[], active_id: number | null, schedule: Schedule, reviews: Review[] }

export const simulation = 'http://127.0.0.1:8010'
const format = (options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat('tr-TR', { timeZone: 'Europe/Istanbul', ...options })
const clock = format({ timeStyle: 'medium' })
const stamp = format({ day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
export const date = (iso: string, short = false) => (short ? clock : stamp).format(new Date(iso))
export const scope = (run: Run) => run.scope === 'all' ? 'Tüm siparişler' : run.scope
export const seconds = (ms: number) => (ms / 1000).toLocaleString('tr-TR') + ' sn'
export const speeds = [[0, 'Normal'], [800, 'Yavaş'], [1800, 'Sunum']] as const
export const speed = (ms: number) => speeds.find(([value]) => value === ms)?.[1] ?? seconds(ms)
export const pace = (run: Run) => run.step_delay_ms ? 'Adım arası ' + seconds(run.step_delay_ms) : ''
export const done = (run: Run) => run.status === 'completed' || run.status === 'failed'

export async function api<T>(path: string, method = 'GET', body?: object): Promise<T> {
  const response = await fetch('/api/' + path, {
    method, headers: body ? { 'Content-Type': 'application/json' } : {},
    body: JSON.stringify(body), signal: AbortSignal.timeout(15000)
  })
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    throw new Error(typeof data?.detail === 'string' ? data.detail : 'Sunucudan yanıt alınamadı.')
  }
  return data
}

export function useSnapshot() {
  const [state, setState] = useState<Snapshot>()
  const [online, setOnline] = useState(false)
  const [offline, setOffline] = useState(false)
  const [updated, setUpdated] = useState('')
  const version = useRef(0)
  function accept(next: Snapshot) {
    version.current++
    setState(next)
    setUpdated(date(new Date().toISOString(), true))
    setOffline(false)
  }
  async function refresh() {
    const requested = ++version.current
    try {
      const next = await api<Snapshot>('state')
      if (requested === version.current) accept(next)
    } catch {
      if (requested === version.current) setOffline(true)
    }
  }
  useEffect(() => {
    let closed = false
    let socket: WebSocket
    let timer: number
    function connect() {
      void refresh()
      socket = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws')
      socket.onopen = () => setOnline(true)
      socket.onmessage = event => accept(JSON.parse(event.data))
      socket.onclose = () => {
        if (closed) return
        setOnline(false)
        timer = window.setTimeout(connect, 3000)
      }
    }
    connect()
    return () => {
      closed = true
      clearTimeout(timer)
      socket.close()
    }
  }, [])
  return { state, online, offline, updated, refresh }
}

export function useDetail(id: number | undefined, finished: boolean) {
  const [detail, setDetail] = useState<RunDetail>()
  const [error, setError] = useState('')
  useEffect(() => {
    let closed = false
    let timer: number
    setError('')
    if (!id) return
    async function load() {
      try {
        const next = await api<RunDetail>('runs/' + id)
        if (closed) return
        setDetail(next)
        setError('')
        if (done(next)) return
      } catch (e) {
        if (closed) return
        setError((e as Error).message)
      }
      timer = window.setTimeout(load, 2000)
    }
    void load()
    return () => {
      closed = true
      clearTimeout(timer)
    }
  }, [id, finished])
  return { detail: detail?.id === id ? detail : undefined, error }
}
