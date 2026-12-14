import { ArrowLeft, Cpu, Plus, ScanLine } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, toQuery } from '../api/client'
import { AttendanceMark, AttendanceSummary } from '../components/attendance-display'
import ScanResult from '../components/scan-result'
import {
  Button,
  ConfirmModal,
  EmptyNote,
  ErrorNote,
  LiveIndicator,
  LoadingNote,
  Modal,
  OnlineDot,
  Pill,
  TableScroll,
  inputClass,
} from '../components/ui'
import { useToast } from '../components/toast'
import { useLiveEvents } from '../hooks/use-live-events'
import { useResource } from '../hooks/use-resource'
import { SCAN_TYPE_LABELS, formatClock, formatExamDate, formatTime } from '../lib/format'

const RECENT_SCANS = 15
const JUST_CHECKED_MS = 3000
const DEVICE_REFRESH_MS = 30000

function parseMssvList(text) {
  return [...new Set(text.split(/[\s,;]+/).filter(Boolean))]
}

function AddStudentsModal({ roomId, onClose, onSaved }) {
  const [text, setText] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const count = parseMssvList(text).length

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const added = await api.post(`/api/exam-rooms/${roomId}/students`, { mssv: parseMssvList(text) })
      setResult(added)
      await onSaved()
      if (added.not_found.length === 0 && added.already_in_room.length === 0) onClose()
    } catch (caught) {
      setError(caught.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title="Thêm sinh viên vào phòng" onClose={onClose}>
      <form onSubmit={submit}>
        <label htmlFor="mssv-list" className="mb-1 block text-sm font-medium">
          Danh sách MSSV
        </label>
        <textarea
          id="mssv-list"
          rows={7}
          className={`${inputClass} w-full`}
          placeholder={'20210001\n20210002'}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <p className="mt-1 text-xs text-ink-soft">
          Dán từ Excel được. Mỗi dòng một MSSV. Sinh viên cần có sẵn trong trang Sinh viên.
        </p>
        <div className="mt-3">
          <ErrorNote>{error}</ErrorNote>
        </div>
        {result && (
          <div className="mt-3 space-y-1 rounded-md bg-paper p-3 text-sm">
            <p>Đã thêm {result.added.length} sinh viên.</p>
            {result.already_in_room.length > 0 && (
              <p className="text-ink-soft">Đã có trong phòng: {result.already_in_room.join(', ')}</p>
            )}
            {result.not_found.length > 0 && (
              <p className="text-danger-dark">Không tìm thấy: {result.not_found.join(', ')}</p>
            )}
          </div>
        )}
        <div className="mt-4 flex justify-end gap-2">
          <Button onClick={onClose}>Đóng</Button>
          <Button type="submit" variant="primary" disabled={busy || count === 0}>
            Thêm {count > 0 ? `${count} sinh viên` : 'sinh viên'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function DevicesPanel({ roomId, devices, allDevices, onChanged }) {
  const toast = useToast()
  const [selected, setSelected] = useState('')
  const available = (allDevices ?? []).filter((device) => device.assigned_room_id !== roomId)

  async function assign(deviceId, room) {
    try {
      await api.put(`/api/devices/${deviceId}/room`, { room_id: room })
      setSelected('')
      await onChanged()
    } catch (caught) {
      toast.error(caught.message)
    }
  }

  return (
    <section className="surface panel-body">
      <h2 className="panel-heading mb-3 flex items-center gap-2">
        <Cpu aria-hidden="true" className="size-4 text-accent" />
        Thiết bị trong phòng
      </h2>
      {devices.length === 0 && (
        <p className="rounded-md bg-warn-wash p-2.5 text-xs leading-relaxed text-warn">Chưa gán thiết bị nào, nên chưa quét được ở phòng này.</p>
      )}
      <ul>
        {devices.map((device) => (
          <li key={device.id} className="flex items-center justify-between gap-2 border-b border-rule py-2">
            <span className="min-w-0">
              <span className="block truncate text-sm font-medium">{device.name}</span>
              <OnlineDot online={device.is_online} />
            </span>
            <Button variant="quiet" onClick={() => assign(device.id, null)}>
              Bỏ gán
            </Button>
          </li>
        ))}
      </ul>
      {available.length > 0 && (
        <div className="mt-3 flex gap-2">
          <select
            aria-label="Chọn thiết bị để gán vào phòng"
            className={`${inputClass} min-w-0 flex-1`}
            value={selected}
            onChange={(event) => setSelected(event.target.value)}
          >
            <option value="">Chọn thiết bị</option>
            {available.map((device) => (
              <option key={device.id} value={device.id}>
                {device.name}
                {device.assigned_room_name ? ` (đang ở ${device.assigned_room_name})` : ''}
              </option>
            ))}
          </select>
          <Button disabled={!selected} onClick={() => assign(Number(selected), roomId)}>
            Gán
          </Button>
        </div>
      )}
      <p className="mt-2 text-xs text-ink-soft">Thiết bị hiện offline cho tới khi được mở khóa bằng nút bấm.</p>
    </section>
  )
}

function ScanFeed({ scans }) {
  return (
    <section className="surface panel-body">
      <h2 className="panel-heading mb-3 flex items-center gap-2">
        <ScanLine aria-hidden="true" className="size-4 text-accent" />
        Lượt quét gần nhất
      </h2>
      {scans.length === 0 && <p className="py-2 text-sm text-ink-soft">Chưa có lượt quét nào ở phòng này.</p>}
      <ol>
        {scans.map((scan) => (
          <li key={scan.id} className="border-b border-rule py-2 text-sm">
            <span className="flex items-baseline justify-between gap-2">
              <span className="min-w-0 truncate font-medium">{scan.full_name ?? scan.identifier ?? 'Dữ liệu không hợp lệ'}</span>
              <span className="shrink-0 text-xs text-ink-soft">{formatTime(scan.scanned_at)}</span>
            </span>
            <span className="flex flex-wrap items-baseline justify-between gap-x-2">
              <ScanResult result={scan.result} reason={scan.reason} />
              <span className="text-xs text-ink-soft">{SCAN_TYPE_LABELS[scan.scan_type] ?? scan.scan_type}</span>
            </span>
          </li>
        ))}
      </ol>
    </section>
  )
}

export default function RoomDetailPage() {
  const roomId = Number(useParams().roomId)
  const toast = useToast()
  const [modal, setModal] = useState(null)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const [justChecked, setJustChecked] = useState(() => new Set())
  const timers = useRef([])

  const room = useResource(() => api.get(`/api/exam-rooms/${roomId}`), roomId)
  const students = useResource(() => api.get(`/api/exam-rooms/${roomId}/students`), roomId)
  const devices = useResource(() => api.get(`/api/exam-rooms/${roomId}/devices`), roomId)
  const allDevices = useResource(() => api.get('/api/devices'), 'devices')
  const scans = useResource(
    () => api.get(`/api/scan-logs${toQuery({ room_id: roomId, page_size: RECENT_SCANS })}`),
    roomId,
  )

  function markJustChecked(mssv) {
    setJustChecked((current) => new Set(current).add(mssv))
    timers.current.push(
      setTimeout(() => {
        setJustChecked((current) => {
          const next = new Set(current)
          next.delete(mssv)
          return next
        })
      }, JUST_CHECKED_MS),
    )
  }

  async function reloadDevices() {
    await Promise.all([devices.reload(), allDevices.reload(), room.reload()])
  }

  function reloadAll() {
    room.reload()
    students.reload()
    scans.reload()
    reloadDevices()
  }

  const liveStatus = useLiveEvents(`/ws/rooms/${roomId}`, (event) => {
    switch (event.event) {
      case 'student_checked_in':
        students.setData((current) =>
          current?.map((student) =>
            student.mssv === event.mssv
              ? {
                  ...student,
                  attendance_status: event.attendance_status,
                  checked_in_at: event.checked_in_at,
                  check_in_method: event.check_in_method,
                  check_in_device: event.check_in_device,
                }
              : student,
          ),
        )
        room.setData((current) => current && { ...current, present_count: current.present_count + 1 })
        markJustChecked(event.mssv)
        break
      case 'scan':
        scans.setData(
          (current) =>
            current && {
              ...current,
              items: [{ ...event.scan, room_id: roomId }, ...current.items].slice(0, RECENT_SCANS),
            },
        )
        break
      case 'room_status':
        room.setData((current) => current && { ...current, is_open: event.is_open })
        break
      case 'device_status':
        reloadDevices()
        break
      case 'room_students_changed':
        room.reload()
        students.reload()
        break
      case 'reconnected':
        reloadAll()
        break
      default:
    }
  })

  useEffect(() => {
    const pending = timers.current
    return () => pending.forEach(clearTimeout)
  }, [])

  // Offline xảy ra khi thiết bị ngừng gửi tin, nên cũng làm mới định kỳ để không phụ thuộc WebSocket
  useEffect(() => {
    const timer = setInterval(() => devices.reload(), DEVICE_REFRESH_MS)
    return () => clearInterval(timer)
  }, [devices.reload])

  const visible = useMemo(() => {
    const term = search.trim().toLowerCase()
    return (students.data ?? []).filter((student) => {
      if (filter === 'present' && student.attendance_status !== 'PRESENT') return false
      if (filter === 'pending' && student.attendance_status !== 'PENDING') return false
      return !term || student.mssv.includes(term) || student.full_name.toLowerCase().includes(term)
    })
  }, [students.data, search, filter])

  async function toggleOpen() {
    const current = room.data
    try {
      const updated = await api.post(`/api/exam-rooms/${roomId}/${current.is_open ? 'close' : 'open'}`)
      room.setData(updated)
    } catch (caught) {
      toast.error(caught.message)
    }
  }

  async function removeStudent(student) {
    await api.delete(`/api/exam-rooms/${roomId}/students/${student.mssv}`)
    toast.success(`Đã xóa ${student.full_name} khỏi phòng`)
    await Promise.all([students.reload(), room.reload()])
  }

  if (room.error && !room.data) {
    return (
      <>
        <ErrorNote>{room.error}</ErrorNote>
        <Link to="/exam-rooms" className="mt-3 inline-block text-sm font-medium text-accent hover:underline">
          Về danh sách phòng thi
        </Link>
      </>
    )
  }
  if (!room.data) return <LoadingNote />

  const { room_name, subject, exam_date, start_time, end_time, is_open, present_count, total_students } = room.data

  return (
    <>
      <Link to="/exam-rooms" className="mb-3 inline-flex items-center gap-1.5 text-sm font-medium text-accent hover:underline">
        <ArrowLeft aria-hidden="true" className="size-4" />
        Phòng thi
      </Link>

      <header className="surface room-header mb-5 flex flex-wrap items-center justify-between gap-4 p-4 sm:p-6">
        <div className="min-w-0">
          <h1 className="page-title">{room_name}</h1>
          <p className="mt-1 text-sm text-ink-soft">
            {subject}, ngày {formatExamDate(exam_date)}, {formatClock(start_time)}–{formatClock(end_time)}
          </p>
          <div className="mt-4 flex flex-wrap items-center gap-2.5">
            <Pill tone={is_open ? 'ok' : 'neutral'}>{is_open ? 'Đang mở điểm danh' : 'Đã đóng điểm danh'}</Pill>
            <Button variant={is_open ? 'secondary' : 'primary'} onClick={toggleOpen}>
              {is_open ? 'Đóng điểm danh' : 'Mở điểm danh'}
            </Button>
            <LiveIndicator status={liveStatus} />
          </div>
        </div>
        <AttendanceSummary present={present_count} total={total_students} />
      </header>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1fr)_19rem]">
        <section className="min-w-0">
          <div className="toolbar surface">
            <input
              type="search"
              aria-label="Tìm trong phòng"
              placeholder="Tìm MSSV hoặc họ tên"
              className={`${inputClass} max-w-xs flex-1 basis-40`}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
            <select
              aria-label="Lọc theo tình trạng có mặt"
              className={`${inputClass} w-auto`}
              value={filter}
              onChange={(event) => setFilter(event.target.value)}
            >
              <option value="all">Tất cả</option>
              <option value="present">Đã có mặt</option>
              <option value="pending">Chưa đến</option>
            </select>
            <Button className="sm:ml-auto" onClick={() => setModal({ type: 'add' })}>
              <Plus aria-hidden="true" className="size-4" />
              Thêm sinh viên
            </Button>
          </div>

          <ErrorNote>{students.error}</ErrorNote>

          {students.data && students.data.length === 0 && (
            <EmptyNote framed>Phòng này chưa có sinh viên. Hãy thêm danh sách MSSV.</EmptyNote>
          )}
          {students.data && students.data.length > 0 && visible.length === 0 && (
            <EmptyNote framed>Không có sinh viên nào khớp với bộ lọc.</EmptyNote>
          )}
          {visible.length > 0 && (
            <TableScroll>
              <table className="data-table roster-table">
                <thead>
                  <tr>
                    <th scope="col" className="check-cell">
                      <span className="sr-only">Dấu có mặt</span>
                    </th>
                    <th scope="col">MSSV</th>
                    <th scope="col">Họ tên</th>
                    <th scope="col" className="hidden sm:table-cell">Lớp</th>
                    <th scope="col">Tình trạng</th>
                    <th scope="col">
                      <span className="sr-only">Thao tác</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((student) => {
                    const present = student.attendance_status === 'PRESENT'
                    const fresh = justChecked.has(student.mssv)
                    return (
                      <tr key={student.mssv} className={fresh ? 'row-just-checked' : undefined}>
                        <td className="check-cell">{present && <AttendanceMark animated={fresh} />}</td>
                        <td className="whitespace-nowrap">{student.mssv}</td>
                        <td>
                          <span className="font-medium">{student.full_name}</span>
                          {student.status === 'BLOCKED' && (
                            <>
                              {' '}
                              <Pill tone="danger">Bị chặn</Pill>
                            </>
                          )}
                        </td>
                        <td className="hidden sm:table-cell">{student.class_name}</td>
                        <td className="text-sm">
                          {present ? (
                            <>
                              <span className="font-medium whitespace-nowrap text-accent-dark">Có mặt lúc {formatTime(student.checked_in_at)}</span>
                              <span className="block text-xs text-ink-soft">
                                {SCAN_TYPE_LABELS[student.check_in_method] ?? student.check_in_method}
                                {student.check_in_device ? `, ${student.check_in_device}` : ''}
                              </span>
                            </>
                          ) : (
                            <span className="text-ink-soft">Chưa đến</span>
                          )}
                        </td>
                        <td className="text-right">
                          <Button
                            variant="danger-quiet"
                            aria-label={`Xóa ${student.full_name} khỏi phòng`}
                            onClick={() => setModal({ type: 'remove', student })}
                          >
                            Xóa
                          </Button>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </TableScroll>
          )}
        </section>

        <aside className="grid min-w-0 content-start gap-5 md:grid-cols-2 xl:grid-cols-1">
          <DevicesPanel
            roomId={roomId}
            devices={devices.data ?? []}
            allDevices={allDevices.data}
            onChanged={reloadDevices}
          />
          <ScanFeed scans={scans.data?.items ?? []} />
        </aside>
      </div>

      {modal?.type === 'add' && (
        <AddStudentsModal
          roomId={roomId}
          onClose={() => setModal(null)}
          onSaved={async () => {
            await Promise.all([students.reload(), room.reload()])
          }}
        />
      )}
      {modal?.type === 'remove' && (
        <ConfirmModal
          title="Xóa khỏi phòng?"
          message={
            modal.student.attendance_status === 'PRESENT'
              ? `${modal.student.full_name} đã điểm danh. Kết quả điểm danh ở phòng này sẽ bị xóa.`
              : `${modal.student.full_name} sẽ không còn trong danh sách phòng này.`
          }
          confirmLabel="Xóa khỏi phòng"
          onConfirm={() => removeStudent(modal.student)}
          onClose={() => setModal(null)}
        />
      )}
    </>
  )
}
