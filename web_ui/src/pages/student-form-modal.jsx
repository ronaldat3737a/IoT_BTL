import { useState } from 'react'
import { api } from '../api/client'
import { Button, ErrorNote, Field, Modal, TextField, inputClass } from '../components/ui'
import { useToast } from '../components/toast'

const CCCD_REGEX = /^[0-9]{12}$/
const MSSV_REGEX = /^[0-9]{6,10}$/

export default function StudentFormModal({ student, onClose, onSaved }) {
  const editing = Boolean(student)
  const toast = useToast()
  const [form, setForm] = useState({
    mssv: student?.mssv ?? '',
    full_name: student?.full_name ?? '',
    card_uid: student?.card_uid ?? '',
    cccd: '',
    email: student?.email ?? '',
    faculty: student?.faculty ?? '',
    class_name: student?.class_name ?? '',
    course_year: student?.course_year ?? '',
    status: student?.status ?? 'ACTIVE',
  })
  const [clearCccd, setClearCccd] = useState(false)
  const [errors, setErrors] = useState({})
  const [serverError, setServerError] = useState(null)
  const [busy, setBusy] = useState(false)

  const bind = (name) => ({
    value: form[name],
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
    error: errors[name],
  })

  function validate() {
    const found = {}
    if (!editing && !MSSV_REGEX.test(form.mssv.trim())) found.mssv = 'MSSV phải gồm 6 đến 10 chữ số'
    if (!form.full_name.trim()) found.full_name = 'Hãy nhập họ tên'
    if (form.cccd.trim() && !CCCD_REGEX.test(form.cccd.trim())) found.cccd = 'CCCD phải gồm đúng 12 chữ số'
    setErrors(found)
    return Object.keys(found).length === 0
  }

  async function submit(event) {
    event.preventDefault()
    if (!validate()) return
    setBusy(true)
    setServerError(null)

    const { cccd, ...rest } = form
    const body = { ...rest }
    if (cccd.trim()) body.cccd = cccd.trim()
    else if (clearCccd) body.cccd = ''

    try {
      if (editing) {
        delete body.mssv
        await api.put(`/api/students/${student.mssv}`, body)
        toast.success('Đã lưu thay đổi')
      } else {
        await api.post('/api/students', body)
        toast.success('Đã thêm sinh viên')
      }
      await onSaved()
      onClose()
    } catch (caught) {
      setServerError(caught.message)
      setBusy(false)
    }
  }

  return (
    <Modal title={editing ? `Sửa sinh viên ${student.mssv}` : 'Thêm sinh viên'} onClose={onClose}>
      <form onSubmit={submit} noValidate className="grid grid-cols-1 gap-x-4 gap-y-3.5 sm:grid-cols-2">
        <TextField label="MSSV" required disabled={editing} inputMode="numeric" {...bind('mssv')} />
        <TextField label="Họ tên" required {...bind('full_name')} />
        <TextField
          label="Card UID"
          hint="Đúng chuỗi đầu đọc gửi về, xem trong Nhật ký quét. Không phải dãy số in trên thẻ."
          {...bind('card_uid')}
        />
        <div>
          <TextField
            label="CCCD"
            inputMode="numeric"
            autoComplete="off"
            maxLength={12}
            disabled={clearCccd}
            placeholder={student?.cccd_masked ?? '12 chữ số'}
            hint={editing ? 'Để trống nếu không đổi.' : '12 chữ số. Được mã hóa khi lưu.'}
            {...bind('cccd')}
          />
          {student?.cccd_masked && (
            <label className="mt-1 flex items-center gap-1.5 text-xs text-ink-soft">
              <input type="checkbox" checked={clearCccd} onChange={(event) => setClearCccd(event.target.checked)} />
              Xóa CCCD của sinh viên này
            </label>
          )}
        </div>
        <TextField label="Email" type="email" {...bind('email')} />
        <TextField label="Khoa" {...bind('faculty')} />
        <TextField label="Lớp" {...bind('class_name')} />
        <TextField label="Khóa" {...bind('course_year')} />
        <Field label="Trạng thái" hint="Sinh viên bị chặn sẽ không điểm danh được.">
          {(field) => (
            <select
              className={`${inputClass} w-full`}
              {...field}
              value={form.status}
              onChange={(event) => setForm({ ...form, status: event.target.value })}
            >
              <option value="ACTIVE">Hoạt động</option>
              <option value="BLOCKED">Bị chặn</option>
            </select>
          )}
        </Field>
        <div className="sm:col-span-2">
          <ErrorNote>{serverError}</ErrorNote>
        </div>
        <div className="flex justify-end gap-2 sm:col-span-2">
          <Button onClick={onClose}>Hủy</Button>
          <Button type="submit" variant="primary" disabled={busy}>
            {editing ? 'Lưu thay đổi' : 'Thêm sinh viên'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
