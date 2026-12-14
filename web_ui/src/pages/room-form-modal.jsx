import { useState } from 'react'
import { api } from '../api/client'
import { Button, ErrorNote, Modal, TextField } from '../components/ui'
import { useToast } from '../components/toast'
import { formatClock, todayIso } from '../lib/format'

export default function RoomFormModal({ room, onClose, onSaved }) {
  const editing = Boolean(room)
  const toast = useToast()
  const [form, setForm] = useState({
    room_name: room?.room_name ?? '',
    subject: room?.subject ?? '',
    exam_date: room?.exam_date ?? todayIso(),
    start_time: formatClock(room?.start_time) || '08:00',
    end_time: formatClock(room?.end_time) || '10:00',
  })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const bind = (name) => ({
    value: form[name],
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
  })

  async function submit(event) {
    event.preventDefault()
    if (form.end_time <= form.start_time) {
      setError('Giờ kết thúc phải sau giờ bắt đầu')
      return
    }
    setBusy(true)
    setError(null)
    try {
      if (editing) {
        await api.put(`/api/exam-rooms/${room.id}`, form)
        toast.success('Đã lưu thay đổi')
      } else {
        await api.post('/api/exam-rooms', form)
        toast.success('Đã tạo phòng thi')
      }
      await onSaved()
      onClose()
    } catch (caught) {
      setError(caught.message)
      setBusy(false)
    }
  }

  return (
    <Modal title={editing ? 'Sửa phòng thi' : 'Tạo phòng thi'} onClose={onClose}>
      <form onSubmit={submit} className="grid grid-cols-2 gap-x-4 gap-y-3.5">
        <div className="col-span-2">
          <TextField label="Tên phòng" required placeholder="D3-101" {...bind('room_name')} />
        </div>
        <div className="col-span-2">
          <TextField label="Môn thi" required {...bind('subject')} />
        </div>
        <div className="col-span-2">
          <TextField label="Ngày thi" type="date" required {...bind('exam_date')} />
        </div>
        <TextField label="Giờ bắt đầu" type="time" required {...bind('start_time')} />
        <TextField label="Giờ kết thúc" type="time" required {...bind('end_time')} />
        <div className="col-span-2">
          <ErrorNote>{error}</ErrorNote>
        </div>
        <div className="col-span-2 flex justify-end gap-2">
          <Button onClick={onClose}>Hủy</Button>
          <Button type="submit" variant="primary" disabled={busy}>
            {editing ? 'Lưu thay đổi' : 'Tạo phòng thi'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
