import { CalendarDays, ChartNoAxesCombined, ClipboardList, Cpu, ScanLine, UserCheck } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { CategoryBars, DENIED_COLOR, HourlyScansChart } from '../components/charts'
import ScanResult from '../components/scan-result'
import { EmptyNote, ErrorNote, LiveIndicator, LoadingNote, PageHeader, TableScroll } from '../components/ui'
import { useLiveEvents } from '../hooks/use-live-events'
import { useResource } from '../hooks/use-resource'
import { REASON_LABELS, SCAN_TYPE_LABELS, formatLongToday, formatTime } from '../lib/format'

const REFRESH_MS = 30000
const LIVE_DEBOUNCE_MS = 400

function Section({ title, children, framed = true }) {
  return (
    <section className={framed ? 'surface panel-body' : 'panel-body'}>
      <h2 className="panel-heading mb-3">{title}</h2>
      {children}
    </section>
  )
}

function Stat({ value, label, detail, icon: Icon }) {
  return (
    <div className="dashboard-stat">
      <dt className="flex items-center gap-2 text-xs leading-tight font-medium text-ink-soft">
        <Icon aria-hidden="true" className="size-4 shrink-0 text-accent" />
        {label}
      </dt>
      <dd className="stat-value">{value}</dd>
      {detail && <dd className="mt-1.5 text-xs text-ink-soft">{detail}</dd>}
    </div>
  )
}

function RoomProgress({ room }) {
  const percent = room.total_students ? Math.round((room.present_count / room.total_students) * 100) : 0
  return (
    <li className="border-b border-rule py-3 last:border-b-0">
      <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-2">
        <Link to={`/exam-rooms/${room.id}`} className="font-medium text-accent hover:underline">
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
        <div className="h-full rounded-r-sm bg-accent" style={{ width: `${percent}%` }} />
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
      <PageHeader
        title="Tổng quan điểm danh"
        description={
          <span className="inline-flex items-center gap-2">
            <CalendarDays aria-hidden="true" className="size-4 text-accent" />
            <span className="first-letter:uppercase">{formatLongToday()}</span>
          </span>
        }
      >
        <LiveIndicator status={liveStatus} />
      </PageHeader>

      <ErrorNote>{error}</ErrorNote>
      {!stats && !error && <LoadingNote />}

      {stats && (
        <>
          <dl className="dashboard-stats surface mb-5">
            <Stat icon={UserCheck} value={`${stats.present_today}/${stats.enrolled_today}`} label="Sinh viên có mặt" />
            <Stat icon={ClipboardList} value={stats.rooms_open} label="Phòng đang mở" detail={`Trong ${stats.rooms_today} phòng hôm nay`} />
            <Stat icon={Cpu} value={`${stats.devices_online}/${stats.devices_total}`} label="Thiết bị online" />
            <Stat icon={ScanLine} value={stats.scans_today} label="Lượt quét hôm nay" detail={`${stats.denied_today} lượt bị từ chối`} />
          </dl>

          <div className="mb-5 grid gap-5 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <Section title="Lượt quét theo giờ">
              {stats.scans_by_hour.length === 0 ? (
                <EmptyNote icon={ChartNoAxesCombined}>Hôm nay chưa có lượt quét nào.</EmptyNote>
              ) : (
                <HourlyScansChart rows={stats.scans_by_hour} />
              )}
            </Section>

            <Section title="Phòng đang mở điểm danh">
              {stats.open_rooms.length === 0 ? (
                <EmptyNote icon={ClipboardList}>
                  Chưa có phòng nào đang mở.{' '}
                  <Link to="/exam-rooms" className="font-medium text-accent hover:underline">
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
          </div>

          <div className="surface dashboard-breakdown mb-5">
            <Section title="Theo cách quét" framed={false}>
              {stats.scans_by_type.length === 0 ? (
                <EmptyNote icon={ScanLine}>Chưa có dữ liệu.</EmptyNote>
              ) : (
                <CategoryBars
                  rows={stats.scans_by_type.map((row) => ({
                    label: SCAN_TYPE_LABELS[row.scan_type] ?? row.scan_type,
                    count: row.count,
                  }))}
                />
              )}
            </Section>

            <Section title="Lý do từ chối" framed={false}>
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

          <Section title="Lượt quét gần nhất">
            {stats.recent_scans.length === 0 ? (
              <EmptyNote>Chưa có lượt quét nào.</EmptyNote>
            ) : (
              <TableScroll framed={false}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Giờ</th>
                      <th scope="col">Sinh viên</th>
                      <th scope="col">Kết quả</th>
                      <th scope="col">Cách quét</th>
                      <th scope="col">Phòng</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stats.recent_scans.map((scan) => (
                      <tr key={scan.id}>
                        <td className="whitespace-nowrap">{formatTime(scan.scanned_at)}</td>
                        <td>{scan.full_name ?? scan.identifier ?? 'Dữ liệu không hợp lệ'}</td>
                        <td className="whitespace-nowrap">
                          <ScanResult result={scan.result} reason={scan.reason} />
                        </td>
                        <td className="whitespace-nowrap">{SCAN_TYPE_LABELS[scan.scan_type] ?? scan.scan_type}</td>
                        <td className="whitespace-nowrap">{scan.room_name ?? scan.device_id}</td>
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
