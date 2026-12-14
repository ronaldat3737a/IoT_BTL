import { ScanLine } from 'lucide-react'
import { useRef, useState } from 'react'
import { api, toQuery } from '../api/client'
import ScanResult from '../components/scan-result'
import {
  Button,
  EmptyNote,
  ErrorNote,
  LoadingNote,
  LiveIndicator,
  PageHeader,
  Pagination,
  TableScroll,
  inputClass,
} from '../components/ui'
import { useLiveEvents } from '../hooks/use-live-events'
import { useResource } from '../hooks/use-resource'
import { SCAN_TYPE_LABELS, formatDateTime } from '../lib/format'

const PAGE_SIZE = 50
const LIVE_DEBOUNCE_MS = 400
const EMPTY_FILTERS = { room_id: '', scan_type: '', result: '', date_from: '', date_to: '' }

export default function ScanLogsPage() {
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const debounce = useRef(null)

  const query = toQuery({ ...filters, page, page_size: PAGE_SIZE })
  const { data, error, reload } = useResource(() => api.get(`/api/scan-logs${query}`), query)
  const rooms = useResource(() => api.get('/api/exam-rooms'), 'rooms')

  const liveStatus = useLiveEvents('/ws/dashboard', (event) => {
    // Chỉ tự cập nhật ở trang đầu, để danh sách không xô lệch khi đang xem trang sau
    if ((event.event === 'scan' || event.event === 'reconnected') && page === 1) {
      clearTimeout(debounce.current)
      debounce.current = setTimeout(reload, LIVE_DEBOUNCE_MS)
    }
  })

  function setFilter(name, value) {
    setFilters({ ...filters, [name]: value })
    setPage(1)
  }

  const hasFilters = Object.values(filters).some(Boolean)

  return (
    <>
      <PageHeader title="Nhật ký quét" description="Dùng Card UID trong nhật ký để đăng ký thẻ cho sinh viên.">
        <LiveIndicator status={liveStatus} />
      </PageHeader>

      <div className="toolbar toolbar-dates surface">
        <select
          aria-label="Lọc theo phòng"
          className={`${inputClass} w-auto`}
          value={filters.room_id}
          onChange={(event) => setFilter('room_id', event.target.value)}
        >
          <option value="">Mọi phòng</option>
          {(rooms.data ?? []).map((room) => (
            <option key={room.id} value={room.id}>
              {room.room_name}
            </option>
          ))}
        </select>
        <select
          aria-label="Lọc theo cách quét"
          className={`${inputClass} w-auto`}
          value={filters.scan_type}
          onChange={(event) => setFilter('scan_type', event.target.value)}
        >
          <option value="">Mọi cách quét</option>
          {Object.entries(SCAN_TYPE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        <select
          aria-label="Lọc theo kết quả"
          className={`${inputClass} w-auto`}
          value={filters.result}
          onChange={(event) => setFilter('result', event.target.value)}
        >
          <option value="">Mọi kết quả</option>
          <option value="accepted">Chấp nhận</option>
          <option value="denied">Từ chối</option>
        </select>
        <label className="text-xs text-ink-soft">
          Từ ngày
          <input
            type="date"
            className={`${inputClass} mt-0.5 block w-auto`}
            value={filters.date_from}
            onChange={(event) => setFilter('date_from', event.target.value)}
          />
        </label>
        <label className="text-xs text-ink-soft">
          Đến ngày
          <input
            type="date"
            className={`${inputClass} mt-0.5 block w-auto`}
            value={filters.date_to}
            onChange={(event) => setFilter('date_to', event.target.value)}
          />
        </label>
        {hasFilters && (
          <Button
            variant="quiet"
            onClick={() => {
              setFilters(EMPTY_FILTERS)
              setPage(1)
            }}
          >
            Xóa bộ lọc
          </Button>
        )}
      </div>

      <ErrorNote>{error}</ErrorNote>
      {!data && !error && <LoadingNote />}

      {data && data.items.length === 0 && (
        <EmptyNote framed icon={ScanLine}>{hasFilters ? 'Không có lượt quét nào khớp với bộ lọc.' : 'Chưa có lượt quét nào.'}</EmptyNote>
      )}

      {data && data.items.length > 0 && (
        <>
          <TableScroll>
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Thời gian</th>
                  <th scope="col">Cách quét</th>
                  <th scope="col">Định danh</th>
                  <th scope="col">Sinh viên</th>
                  <th scope="col">Phòng</th>
                  <th scope="col">Thiết bị</th>
                  <th scope="col">Kết quả</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((log) => (
                  <tr key={log.id}>
                    <td className="whitespace-nowrap">{formatDateTime(log.scanned_at)}</td>
                    <td className="whitespace-nowrap">{SCAN_TYPE_LABELS[log.scan_type] ?? log.scan_type}</td>
                    <td className="whitespace-nowrap">
                      {log.identifier ?? <span className="text-ink-soft">Không hợp lệ</span>}
                    </td>
                    <td>{log.mssv ? `${log.full_name} (${log.mssv})` : ''}</td>
                    <td className="whitespace-nowrap">{log.room_name}</td>
                    <td className="whitespace-nowrap">{log.device_id}</td>
                    <td>
                      <ScanResult result={log.result} reason={log.reason} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableScroll>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />
        </>
      )}
    </>
  )
}
