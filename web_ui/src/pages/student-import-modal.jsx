import { useState } from 'react'
import { api, downloadFile } from '../api/client'
import { Button, ErrorNote, Modal, Pill, TableScroll, inputClass } from '../components/ui'
import { useToast } from '../components/toast'
import { STATUS_LABELS } from '../lib/format'

function Summary({ result }) {
  return (
    <ul className="grid grid-cols-2 gap-3 rounded-md bg-accent-wash px-3 py-3 text-xs text-accent-dark sm:grid-cols-4">
      <li>
        <strong className="font-semibold">{result.created}</strong> thêm mới
      </li>
      <li>
        <strong className="font-semibold">{result.updated}</strong> cập nhật
      </li>
      <li>
        <strong className="font-semibold">{result.error_rows}</strong> dòng lỗi
      </li>
      <li>
        <strong className="font-semibold">{result.warning_rows}</strong> dòng cần xem lại
      </li>
    </ul>
  )
}

function Issues({ issues }) {
  if (issues.length === 0) return null
  return (
    <section className="mt-4">
      <h3 className="panel-heading mb-2">Các dòng cần xem lại</h3>
      <div className="max-h-52 overflow-auto rounded-md border border-rule">
        <table className="data-table">
          <thead>
            <tr>
              <th scope="col">Dòng</th>
              <th scope="col">MSSV</th>
              <th scope="col">Nội dung</th>
            </tr>
          </thead>
          <tbody>
            {issues.map((issue) => (
              <tr key={issue.row}>
                <td>{issue.row}</td>
                <td className="whitespace-nowrap">{issue.mssv}</td>
                <td>
                  {issue.errors.map((message) => (
                    <p key={message} className="text-danger-dark">
                      {message}
                    </p>
                  ))}
                  {issue.warnings.map((message) => (
                    <p key={message} className="text-warn">
                      {message}
                    </p>
                  ))}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function Preview({ rows }) {
  if (rows.length === 0) return null
  return (
    <section className="mt-4">
      <h3 className="panel-heading mb-2">Xem trước ({rows.length} dòng đầu)</h3>
      <div className="max-h-52 overflow-auto rounded-md border border-rule">
        <TableScroll framed={false}>
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">MSSV</th>
                <th scope="col">Họ tên</th>
                <th scope="col">Card UID</th>
                <th scope="col">CCCD</th>
                <th scope="col">Trạng thái</th>
                <th scope="col">Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.row}>
                  <td className="whitespace-nowrap">{row.mssv}</td>
                  <td>{row.full_name}</td>
                  <td className="whitespace-nowrap">{row.card_uid}</td>
                  <td className="whitespace-nowrap">{row.cccd_masked}</td>
                  <td>{STATUS_LABELS[row.status]}</td>
                  <td>
                    <Pill tone={row.action === 'create' ? 'accent' : 'neutral'}>
                      {row.action === 'create' ? 'Thêm mới' : 'Cập nhật'}
                    </Pill>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      </div>
    </section>
  )
}

export default function StudentImportModal({ onClose, onSaved }) {
  const toast = useToast()
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function checkFile(selected) {
    setFile(selected)
    setPreview(null)
    setError(null)
    if (!selected) return
    setBusy(true)
    try {
      setPreview(await api.upload('/api/students/import?dry_run=true', selected))
    } catch (caught) {
      setError(caught.message)
    } finally {
      setBusy(false)
    }
  }

  async function save() {
    setBusy(true)
    setError(null)
    try {
      const result = await api.upload('/api/students/import?dry_run=false', file)
      toast.success(`Đã lưu: ${result.created} thêm mới, ${result.updated} cập nhật`)
      await onSaved()
      onClose()
    } catch (caught) {
      setError(caught.message)
      setBusy(false)
    }
  }

  async function downloadTemplate() {
    setError(null)
    try {
      await downloadFile('/api/students/import-template', 'mau-danh-sach-sinh-vien.xlsx')
    } catch (caught) {
      setError(caught.message)
    }
  }

  const savable = preview ? preview.created + preview.updated : 0

  return (
    <Modal title="Nhập danh sách từ file" onClose={onClose} wide>
      <p className="text-sm text-ink-soft">
        Nhận file .xlsx hoặc .csv. Cột được nhận theo tên tiêu đề như MSSV, Họ tên, Card UID, CCCD, Email, Khoa, Lớp,
        Khóa, Trạng thái, nên thứ tự cột không quan trọng. Bắt buộc có MSSV và Họ tên. Trùng MSSV thì cập nhật, ô để
        trống giữ nguyên dữ liệu cũ.
      </p>
      <p className="mt-2 text-sm">
        <button type="button" onClick={downloadTemplate} className="font-medium text-accent hover:underline">
          Tải file mẫu
        </button>
        <span className="text-ink-soft"> (cột CCCD ở dạng văn bản, để Excel không làm mất số 0 đầu)</span>
      </p>

      <label className="mt-4 block text-sm font-medium" htmlFor="import-file">
        Chọn file
      </label>
      <input
        id="import-file"
        type="file"
        accept=".xlsx,.csv"
        className={`${inputClass} mt-1 w-full`}
        onChange={(event) => checkFile(event.target.files[0] ?? null)}
      />

      {busy && !preview && <p className="mt-3 text-sm text-ink-soft">Đang kiểm tra file...</p>}
      <div className="mt-3">
        <ErrorNote>{error}</ErrorNote>
      </div>

      {preview && (
        <div className="mt-2">
          <Summary result={preview} />
          {preview.ignored_columns.length > 0 && (
            <p className="mt-2 text-xs text-ink-soft">Bỏ qua các cột: {preview.ignored_columns.join(', ')}</p>
          )}
          <Issues issues={preview.issues} />
          <Preview rows={preview.preview} />
        </div>
      )}

      <div className="mt-5 flex justify-end gap-2">
        <Button onClick={onClose}>Hủy</Button>
        <Button variant="primary" disabled={busy || savable === 0} onClick={save}>
          {savable > 0 ? `Lưu ${savable} sinh viên` : 'Lưu vào danh sách'}
        </Button>
      </div>
    </Modal>
  )
}
