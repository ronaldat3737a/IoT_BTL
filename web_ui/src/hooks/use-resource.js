import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Tải dữ liệu khi `key` đổi. Phản hồi của lần tải cũ đến muộn sẽ bị bỏ qua.
 * `reload` tải lại mà không xóa dữ liệu đang hiện, nên màn hình không bị nháy khi cập nhật trực tiếp.
 */
export function useResource(fetcher, key) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const latestRequest = useRef(0)
  const latestFetcher = useRef(fetcher)

  useEffect(() => {
    latestFetcher.current = fetcher
  })

  const reload = useCallback(async () => {
    const request = ++latestRequest.current
    try {
      const result = await latestFetcher.current()
      if (request !== latestRequest.current) return
      setData(result)
      setError(null)
    } catch (caught) {
      if (request !== latestRequest.current) return
      setError(caught.message)
    } finally {
      if (request === latestRequest.current) setLoading(false)
    }
  }, [])

  useEffect(() => {
    setLoading(true)
    reload()
  }, [key, reload])

  return { data, error, loading, reload, setData }
}
