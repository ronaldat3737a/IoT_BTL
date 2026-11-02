import { useEffect, useState } from 'react'
import { fetchHealth } from '../api/client'

const REFRESH_MS = 15000

const STATES = {
  checking: { label: 'Đang kiểm tra', dot: 'bg-slate-400' },
  ok: { label: 'Máy chủ hoạt động', dot: 'bg-emerald-500' },
  degraded: { label: 'Mất kết nối database', dot: 'bg-amber-500' },
  offline: { label: 'Không kết nối được máy chủ', dot: 'bg-red-500' },
}

export default function ServerStatusBadge() {
  const [state, setState] = useState('checking')

  useEffect(() => {
    let cancelled = false

    async function refresh() {
      try {
        const health = await fetchHealth()
        if (!cancelled) setState(health.status === 'ok' ? 'ok' : 'degraded')
      } catch {
        if (!cancelled) setState('offline')
      }
    }

    refresh()
    const timer = setInterval(refresh, REFRESH_MS)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [])

  const { label, dot } = STATES[state]
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
      <span aria-hidden="true" className={`size-2 rounded-full ${dot}`} />
      {label}
    </span>
  )
}
