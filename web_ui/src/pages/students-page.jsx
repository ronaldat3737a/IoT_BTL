import { Plus, Upload, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, toQuery } from '../api/client'
import { Button, EmptyNote, ErrorNote, LoadingNote, PageHeader, Pagination, Pill, TableScroll, inputClass } from '../components/ui'
import { useResource } from '../hooks/use-resource'
import { STATUS_LABELS } from '../lib/format'
import StudentDetailModal from './student-detail-modal'
import StudentFormModal from './student-form-modal'
import StudentImportModal from './student-import-modal'

const PAGE_SIZE = 20
const SEARCH_DEBOUNCE_MS = 300

export default function StudentsPage() {
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [modal, setModal] = useState(null)

  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(searchInput)
      setPage(1)
    }, SEARCH_DEBOUNCE_MS)
    return () => clearTimeout(timer)
  }, [searchInput])

  const query = toQuery({ search, status, page, page_size: PAGE_SIZE })
  const { data, error, loading, reload } = useResource(() => api.get(`/api/students${query}`), query)

  const closeModal = () => setModal(null)

  return (
    <>
      <PageHeader title="Sinh viên">
        <Button onClick={() => setModal({ type: 'import' })}><Upload aria-hidden="true" className="size-4" />Nhập từ file</Button>
        <Button variant="primary" onClick={() => setModal({ type: 'create' })}>
          <Plus aria-hidden="true" className="size-4" />
          Thêm sinh viên
        </Button>
      </PageHeader>

      <div className="toolbar surface">
        <input
          type="search"
          aria-label="Tìm sinh viên"
          placeholder="MSSV, họ tên, lớp, Card UID hoặc CCCD"
          className={`${inputClass} min-w-0 max-w-md flex-1 basis-60`}
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
        />
        <select
          aria-label="Lọc theo trạng thái"
          className={`${inputClass} w-auto`}
          value={status}
          onChange={(event) => {
            setStatus(event.target.value)
            setPage(1)
          }}
        >
          <option value="">Mọi trạng thái</option>
          <option value="ACTIVE">Hoạt động</option>
          <option value="BLOCKED">Bị chặn</option>
        </select>
      </div>

      <ErrorNote>{error}</ErrorNote>
      {!data && !error && <LoadingNote />}

      {data && data.items.length === 0 && (
        <EmptyNote framed icon={Users}>
          {search || status
            ? 'Không có sinh viên nào khớp với bộ lọc.'
            : 'Chưa có sinh viên nào. Hãy thêm từng người hoặc nhập danh sách từ file Excel.'}
        </EmptyNote>
      )}

      {data && data.items.length > 0 && (
        <>
          <TableScroll>
            <table className="data-table" aria-busy={loading}>
              <thead>
                <tr>
                  <th scope="col">MSSV</th>
                  <th scope="col">Họ tên</th>
                  <th scope="col">Lớp</th>
                  <th scope="col">Card UID</th>
                  <th scope="col">CCCD</th>
                  <th scope="col">Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((student) => (
                  <tr key={student.id}>
                    <td className="whitespace-nowrap">{student.mssv}</td>
                    <td>
                      <button
                        type="button"
                        className="text-left font-medium text-accent hover:underline"
                        onClick={() => setModal({ type: 'detail', student })}
                      >
                        {student.full_name}
                      </button>
                    </td>
                    <td>{student.class_name}</td>
                    <td className="whitespace-nowrap">{student.card_uid}</td>
                    <td className="whitespace-nowrap">{student.cccd_masked}</td>
                    <td>
                      <Pill tone={student.status === 'BLOCKED' ? 'danger' : 'neutral'}>
                        {STATUS_LABELS[student.status]}
                      </Pill>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableScroll>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />
        </>
      )}

      {modal?.type === 'create' && <StudentFormModal onClose={closeModal} onSaved={reload} />}
      {modal?.type === 'import' && <StudentImportModal onClose={closeModal} onSaved={reload} />}
      {modal?.type === 'edit' && (
        <StudentFormModal student={modal.student} onClose={closeModal} onSaved={reload} />
      )}
      {modal?.type === 'detail' && (
        <StudentDetailModal
          student={modal.student}
          onClose={closeModal}
          onEdit={() => setModal({ type: 'edit', student: modal.student })}
          onDeleted={reload}
        />
      )}
    </>
  )
}
