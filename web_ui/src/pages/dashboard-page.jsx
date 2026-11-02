import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { CategoryBars, DENIED_COLOR, HourlyScansChart } from '../components/charts'
import ScanResult from '../components/scan-result'
import { EmptyNote, ErrorNote, LiveIndicator, TableScroll } from '../components/ui'
import { useLiveEvents } from '../hooks/use-live-events'
import { useResource } from '../hooks/use-resource'
import { REASON_LABELS, SCAN_TYPE_LABELS, formatLongToday, formatTime } from '../lib/format'

const REFRESH_MS = 30000
const LIVE_DEBOUNCE_MS = 400

function Section({ title, children, className = '' }) {
  return (
    <section className={className}>
      <h2 className="mb-3 border-b-2 border-rule-strong pb-2 text-sm font-semibold">{title}</h2>
      {children}
    </section>
  )
}

function Stat({ value, label }) {
  return (
    <div className="flex flex-col-reverse justify-end border-l-2 border-rule-strong pl-3">
      <dt className="text-xs text-ink-soft">{label}</dt>
      <dd className="text-2xl font-semibold">{value}</dd>
    </div>
  )
}

function RoomProgress({ room }) {
  const percent = room.total_students ? Math.round((room.present_count / room.total_students) * 100) : 0
  return (
    <li className="border-b border-rule py-3">
      <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-2">
        <Link to={`/exam-rooms/${room.id}`} className="font-medium text-tim hover:underline">
          {room.room_name}
        </Link>
        <span className="text-sm text-ink-soft">{room.subject}</span>
        <span className="ml-auto text-sm font-medium">
          {room.present_count}/{room.total_students} có mặt
        </span>
      </div>
      <div
        role="progressbar"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`Tiến độ điểm danh ${room.room_name}`}
        className="h-2 overflow-hidden rounded-sm bg-rule"
      >
        <div className="h-full rounded-r-sm bg-tim" style={{ width: `${percent}%` }} />
      </div>
    </li>
  )
}

export default function DashboardPage() {
  const { data: stats, error, reload } = useResource(() => api.get('/api/dashboard/stats'), 'stats')
  const debounce = useRef(null)

  const liveStatus = useLiveEvents('/ws/dashboard', () => {
    clearTimeout(debounce.current)
    debounce.current = setTimeout(reload, LIVE_DEBOUNCE_MS)
  })

  useEffect(() => {
    const timer = setInterval(reload, REFRESH_MS)
    return () => {
      clearInterval(timer)
      clearTimeout(debounce.current)
    }
  }, [reload])

  return (
    <>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Hôm nay</h1>
          <p className="mt-1 text-sm text-ink-soft first-letter:uppercase">{formatLongToday()}</p>
        </div>
        <LiveIndicator status={liveStatus} />
      </div>

      <ErrorNote>{error}</ErrorNote>

      {stats && (
        <>
          <dl className="mb-8 grid grid-cols-2 gap-5 md:grid-cols-4">
            <Stat value={`${stats.present_today}/${stats.enrolled_today}`} label="Sinh viên đã có mặt hôm nay" />
            <Stat value={stats.rooms_open} label={`Phòng đang mở, trong ${stats.rooms_today} phòng hôm nay`} />
            <Stat value={`${stats.devices_online}/${stats.devices_total}`} label="Thiết bị online" />
            <Stat value={stats.scans_today} label={`Lượt quét hôm nay, ${stats.denied_today} bị từ chối`} />
          </dl>

          <Section title="Phòng đang mở điểm danh" className="mb-8">
            {stats.open_rooms.length === 0 ? (
              <EmptyNote>
                Chưa có phòng nào đang mở.{' '}
                <Link to="/exam-rooms" className="font-medium text-tim hover:underline">
                  Mở điểm danh ở trang Phòng thi
                </Link>
              </EmptyNote>
            ) : (
              <ul>
                {stats.open_rooms.map((room) => (
                  <RoomProgress key={room.id} room={room} />
                ))}
              </ul>
            )}
          </Section>

          <div className="mb-8 grid grid-cols-1 gap-8 lg:grid-cols-5">
            <Section title="Lượt quét theo giờ" className="min-w-0 lg:col-span-3">
              {stats.scans_by_hour.length === 0 ? (
                <EmptyNote>Hôm nay chưa có lượt quét nào.</EmptyNote>
              ) : (
                <HourlyScansChart rows={stats.scans_by_hour} />
              )}
            </Section>

            <div className="min-w-0 space-y-8 lg:col-span-2">
              <Section title="Theo cách quét">
                {stats.scans_by_type.length === 0 ? (
                  <EmptyNote>Chưa có dữ liệu.</EmptyNote>
                ) : (
                  <CategoryBars
                    rows={stats.scans_by_type.map((row) => ({
                      label: SCAN_TYPE_LABELS[row.scan_type] ?? row.scan_type,
                      count: row.count,
                    }))}
                  />
                )}
              </Section>
              <Section title="Lý do từ chối">
                {stats.denied_by_reason.length === 0 ? (
                  <EmptyNote>Hôm nay chưa có lượt nào bị từ chối.</EmptyNote>
                ) : (
                  <CategoryBars
                    color={DENIED_COLOR}
                    rows={stats.denied_by_reason.map((row) => ({
                      label: REASON_LABELS[row.reason] ?? row.reason ?? 'Khác',
                      count: row.count,
                    }))}
                  />
                )}
              </Section>
            </div>
          </div>

          <Section title="Lượt quét gần nhất">
            {stats.recent_scans.length === 0 ? (
              <EmptyNote>Chưa có lượt quét nào.</EmptyNote>
            ) : (
              <TableScroll>
                <table className="ruled">
                  <thead>
                    <tr>
                      <th scope="col">Giờ</th>
                      <th scope="col">Sinh viên</th>
                      <th scope="col">Cách quét</th>
                      <th scope="col">Phòng</th>
                      <th scope="col">Kết quả</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stats.recent_scans.map((scan) => (
                      <tr key={scan.id}>
                        <td className="whitespace-nowrap">{formatTime(scan.scanned_at)}</td>
                        <td>{scan.full_name ?? scan.identifier ?? 'Dữ liệu không hợp lệ'}</td>
                        <td className="whitespace-nowrap">{SCAN_TYPE_LABELS[scan.scan_type] ?? scan.scan_type}</td>
                        <td className="whitespace-nowrap">{scan.room_name ?? scan.device_id}</td>
                        <td>
                          <ScanResult result={scan.result} reason={scan.reason} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </TableScroll>
            )}
          </Section>
        </>
      )}
    </>
  )
}
