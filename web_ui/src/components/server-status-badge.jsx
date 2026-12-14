import { useEffect, useState } from 'react'
import { fetchHealth } from '../api/client'

const REFRESH_MS = 15000

const STATES = {
  checking: { label: 'Đang kiểm tra', dot: 'bg-ink-soft' },
  ok: { label: 'Máy chủ hoạt động', dot: 'bg-ok' },
  'no-database': { label: 'Mất kết nối database', dot: 'bg-danger' },
  'no-mqtt': { label: 'Mất kết nối MQTT', dot: 'bg-danger' },
  'mqtt-disabled': { label: 'Chưa cấu hình MQTT', dot: 'bg-warn' },
  offline: { label: 'Không kết nối được máy chủ', dot: 'bg-danger' },
}

function stateFromHealth(health) {
  if (health.database !== 'ok') return 'no-database'
  if (health.mqtt === 'disconnected') return 'no-mqtt'
  if (health.mqtt === 'disabled') return 'mqtt-disabled'
  return 'ok'
}

export default function ServerStatusBadge() {
  const [state, setState] = useState('checking')

  useEffect(() => {
    let cancelled = false

    async function refresh() {
      try {
        const health = await fetchHealth()
        if (!cancelled) setState(stateFromHealth(health))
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
    <span role="status" className="inline-flex items-center gap-2 text-xs text-ink-soft">
      <span aria-hidden="true" className={`size-2 rounded-full ${dot}`} />
      {label}
    </span>
  )
}
