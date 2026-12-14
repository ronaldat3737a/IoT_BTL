import { useState } from 'react'
import { api } from '../api/client'
import { Button, ConfirmModal, ErrorNote, Modal, Pill } from '../components/ui'
import { useToast } from '../components/toast'
import { STATUS_LABELS } from '../lib/format'

function Row({ label, children }) {
  return (
    <div className="grid grid-cols-[minmax(5rem,35%)_1fr] gap-3 border-b border-rule py-2.5 text-sm last:border-b-0">
      <dt className="text-ink-soft">{label}</dt>
      <dd className="min-w-0 wrap-break-word font-medium">{children || <span className="text-ink-soft">Chưa có</span>}</dd>
    </div>
  )
}

export default function StudentDetailModal({ student, onClose, onEdit, onDeleted }) {
  const toast = useToast()
  const [cccd, setCccd] = useState(null)
  const [error, setError] = useState(null)
  const [confirmingDelete, setConfirmingDelete] = useState(false)

  async function revealCccd() {
    setError(null)
    try {
      const result = await api.get(`/api/students/${student.mssv}/cccd`)
      setCccd(result.cccd)
    } catch (caught) {
      setError(caught.message)
    }
  }

  async function deleteStudent() {
    await api.delete(`/api/students/${student.mssv}`)
    toast.success(`Đã xóa sinh viên ${student.mssv}`)
    await onDeleted()
    onClose()
  }

  if (confirmingDelete) {
    return (
      <ConfirmModal
        title="Xóa sinh viên?"
        message={`${student.full_name} (${student.mssv}) sẽ bị xóa khỏi hệ thống và khỏi mọi phòng thi. Nhật ký quét vẫn được giữ lại.`}
        confirmLabel="Xóa sinh viên"
        onConfirm={deleteStudent}
        onClose={() => setConfirmingDelete(false)}
      />
    )
  }

  return (
    <Modal title={student.full_name} onClose={onClose}>
      <dl>
        <Row label="MSSV">{student.mssv}</Row>
        <Row label="Card UID">{student.card_uid}</Row>
        <Row label="CCCD">
          {student.cccd_masked && (
            <span className="flex flex-wrap items-center gap-2">
              {cccd ?? student.cccd_masked}
              {cccd ? (
                <Button variant="quiet" className="py-0.5" onClick={() => setCccd(null)}>
                  Ẩn số
                </Button>
              ) : (
                <Button variant="quiet" className="py-0.5" onClick={revealCccd}>
                  Xem số đầy đủ
                </Button>
              )}
            </span>
          )}
        </Row>
        <Row label="Email">{student.email}</Row>
        <Row label="Khoa">{student.faculty}</Row>
        <Row label="Lớp">{student.class_name}</Row>
        <Row label="Khóa">{student.course_year}</Row>
        <Row label="Trạng thái">
          <Pill tone={student.status === 'BLOCKED' ? 'danger' : 'neutral'}>{STATUS_LABELS[student.status]}</Pill>
        </Row>
      </dl>
      <div className="mt-3">
        <ErrorNote>{error}</ErrorNote>
      </div>
      <div className="mt-4 flex justify-between gap-2">
        <Button variant="danger-quiet" onClick={() => setConfirmingDelete(true)}>
          Xóa sinh viên
        </Button>
        <Button variant="primary" onClick={onEdit}>
          Sửa thông tin
        </Button>
      </div>
    </Modal>
  )
}
