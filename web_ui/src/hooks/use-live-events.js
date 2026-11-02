import { useEffect, useRef, useState } from 'react'
import { getToken, webSocketUrl } from '../api/client'

const MAX_RETRY_MS = 15000
const CLOSE_UNAUTHORIZED = 4401
const CLOSE_NOT_FOUND = 4404

/**
 * Nhận sự kiện thời gian thực. Tự kết nối lại khi mất mạng.
 * Sau khi kết nối lại, gọi onEvent({ event: 'reconnected' }) để trang tải lại phần đã lỡ.
 */
export function useLiveEvents(path, onEvent) {
  const [status, setStatus] = useState('connecting')
  const handler = useRef(onEvent)

  useEffect(() => {
    handler.current = onEvent
  })

  useEffect(() => {
    let socket
    let retryTimer
    let attempts = 0
    let stopped = false
    let hadConnection = false

    function connect() {
      setStatus('connecting')
      socket = new WebSocket(webSocketUrl(path))
      // Token gửi ở tin đầu tiên, không đưa lên URL để không lọt vào log
      socket.onopen = () => socket.send(JSON.stringify({ token: getToken() }))
      socket.onmessage = (message) => {
        const event = JSON.parse(message.data)
        if (event.event !== 'ready') {
          handler.current(event)
          return
        }
        attempts = 0
        setStatus('live')
        if (hadConnection) handler.current({ event: 'reconnected' })
        hadConnection = true
      }
      socket.onclose = (closed) => {
        if (stopped) return
        setStatus('offline')
        if (closed.code === CLOSE_UNAUTHORIZED || closed.code === CLOSE_NOT_FOUND) return
        retryTimer = setTimeout(connect, Math.min(1000 * 2 ** attempts, MAX_RETRY_MS))
        attempts += 1
      }
    }

    connect()
    return () => {
      stopped = true
      clearTimeout(retryTimer)
      socket.close()
    }
  }, [path])

  return status
}
