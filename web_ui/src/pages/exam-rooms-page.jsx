import { ClipboardList, Plus } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, toQuery } from '../api/client'
import { Button, ConfirmModal, EmptyNote, ErrorNote, LoadingNote, PageHeader, Pill, TableScroll, inputClass } from '../components/ui'
import { useToast } from '../components/toast'
import { useResource } from '../hooks/use-resource'
import { formatClock, formatExamDate } from '../lib/format'
import RoomFormModal from './room-form-modal'

export default function ExamRoomsPage() {
  const toast = useToast()
  const [examDate, setExamDate] = useState('')
  const [modal, setModal] = useState(null)
  const query = toQuery({ exam_date: examDate })
  const { data: rooms, error, reload } = useResource(() => api.get(`/api/exam-rooms${query}`), query)

  async function toggleOpen(room) {
    const action = room.is_open ? 'close' : 'open'
    try {
      await api.post(`/api/exam-rooms/${room.id}/${action}`)
      toast.success(room.is_open ? `Đã đóng điểm danh ${room.room_name}` : `Đã mở điểm danh ${room.room_name}`)
      await reload()
    } catch (caught) {
      toast.error(caught.message)
    }
  }

  async function deleteRoom(room) {
    await api.delete(`/api/exam-rooms/${room.id}`)
    toast.success(`Đã xóa phòng ${room.room_name}`)
    await reload()
  }

  const closeModal = () => setModal(null)

  return (
    <>
      <PageHeader title="Phòng thi">
        <Button variant="primary" onClick={() => setModal({ type: 'create' })}>
          <Plus aria-hidden="true" className="size-4" />
          Tạo phòng thi
        </Button>
      </PageHeader>

      <div className="toolbar surface">
        <label htmlFor="room-date" className="text-sm text-ink-soft">
          Ngày thi
        </label>
        <input
          id="room-date"
          type="date"
          className={`${inputClass} w-auto`}
          value={examDate}
          onChange={(event) => setExamDate(event.target.value)}
        />
        {examDate && (
          <Button variant="quiet" onClick={() => setExamDate('')}>
            Xem mọi ngày
          </Button>
        )}
      </div>

      <ErrorNote>{error}</ErrorNote>
      {!rooms && !error && <LoadingNote />}

      {rooms && rooms.length === 0 && (
        <EmptyNote framed icon={ClipboardList}>{examDate ? 'Ngày này chưa có phòng thi.' : 'Chưa có phòng thi nào. Hãy tạo phòng đầu tiên.'}</EmptyNote>
      )}

      {rooms && rooms.length > 0 && (
        <TableScroll>
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Phòng</th>
                <th scope="col">Môn thi</th>
                <th scope="col">Ngày</th>
                <th scope="col">Giờ</th>
                <th scope="col">Có mặt</th>
                <th scope="col">Thiết bị</th>
                <th scope="col">Điểm danh</th>
                <th scope="col">
                  <span className="sr-only">Thao tác</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {rooms.map((room) => (
                <tr key={room.id}>
                  <td>
                    <Link to={`/exam-rooms/${room.id}`} className="font-medium text-accent hover:underline">
                      {room.room_name}
                    </Link>
                  </td>
                  <td>{room.subject}</td>
                  <td className="whitespace-nowrap">{formatExamDate(room.exam_date)}</td>
                  <td className="whitespace-nowrap">
                    {formatClock(room.start_time)}–{formatClock(room.end_time)}
                  </td>
                  <td className="whitespace-nowrap">
                    {room.present_count}/{room.total_students}
                  </td>
                  <td>{room.device_count}</td>
                  <td>
                    <Pill tone={room.is_open ? 'ok' : 'neutral'}>{room.is_open ? 'Đang mở' : 'Đã đóng'}</Pill>
                  </td>
                  <td className="text-right whitespace-nowrap">
                    <Button variant={room.is_open ? 'secondary' : 'quiet'} onClick={() => toggleOpen(room)}>
                      {room.is_open ? 'Đóng điểm danh' : 'Mở điểm danh'}
                    </Button>{' '}
                    <Button variant="quiet" onClick={() => setModal({ type: 'edit', room })}>
                      Sửa
                    </Button>{' '}
                    <Button variant="danger-quiet" onClick={() => setModal({ type: 'delete', room })}>
                      Xóa
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      )}

      {modal?.type === 'create' && <RoomFormModal onClose={closeModal} onSaved={reload} />}
      {modal?.type === 'edit' && <RoomFormModal room={modal.room} onClose={closeModal} onSaved={reload} />}
      {modal?.type === 'delete' && (
        <ConfirmModal
          title="Xóa phòng thi?"
          message={`Phòng ${modal.room.room_name} và kết quả điểm danh của ${modal.room.total_students} sinh viên trong phòng sẽ bị xóa. Sinh viên, thiết bị và nhật ký quét vẫn được giữ lại.`}
          confirmLabel="Xóa phòng thi"
          onConfirm={() => deleteRoom(modal.room)}
          onClose={closeModal}
        />
      )}
    </>
  )
}
