import { useEffect, useId, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, CircleAlert, FolderOpen, LoaderCircle, Radio, X } from 'lucide-react'

const BUTTON_VARIANTS = {
  primary: 'border border-accent bg-accent text-white hover:border-accent-dark hover:bg-accent-dark',
  secondary: 'border border-rule-strong bg-sheet text-ink hover:border-accent hover:text-accent',
  danger: 'bg-danger text-white hover:bg-danger-dark',
  'danger-quiet': 'text-danger-dark hover:bg-danger-wash',
  quiet: 'text-accent hover:bg-accent-wash',
}

export function Button({ variant = 'secondary', className = '', type = 'button', ...props }) {
  return (
    <button
      type={type}
      className={`inline-flex min-h-9 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-[.8125rem] font-medium whitespace-nowrap transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${BUTTON_VARIANTS[variant]} ${className}`}
      {...props}
    />
  )
}

export const inputClass = 'input-control'

export function Field({ label, error, hint, required, children }) {
  const id = useId()
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-[.8125rem] font-semibold">
        {label}
        {required && <span className="text-danger-dark"> *</span>}
      </label>
      {children({ id, 'aria-describedby': describedBy, 'aria-invalid': error ? true : undefined })}
      {hint && !error && (
        <p id={`${id}-hint`} className="mt-1 text-xs text-ink-soft">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="mt-1 text-xs text-danger-dark">
          {error}
        </p>
      )}
    </div>
  )
}

export function TextField({ label, error, hint, required, ...inputProps }) {
  return (
    <Field label={label} error={error} hint={hint} required={required}>
      {(field) => <input className={`${inputClass} w-full`} required={required} {...field} {...inputProps} />}
    </Field>
  )
}

export function ErrorNote({ children }) {
  if (!children) return null
  return (
    <p role="alert" className="my-2 flex items-start gap-2 rounded-md border border-danger/20 bg-danger-wash px-3 py-2.5 text-sm text-danger-dark">
      <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <span>{children}</span>
    </p>
  )
}

/** Hộp thoại dùng thẻ <dialog> gốc: tự giữ focus bên trong và đóng được bằng phím Esc. */
export function Modal({ title, onClose, children, wide = false }) {
  const dialog = useRef(null)

  useEffect(() => {
    // StrictMode chạy effect hai lần. Không gọi close() khi dọn, vì sự kiện close sẽ đóng luôn hộp thoại.
    if (!dialog.current.open) dialog.current.showModal()
  }, [])

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="modal-title"
      className={`app-dialog m-auto w-[calc(100%-2rem)] bg-sheet p-0 text-ink ${wide ? 'max-w-3xl' : 'max-w-lg'}`}
    >
      <div className="flex items-center justify-between gap-4 border-b border-rule bg-paper px-4 py-3.5 sm:px-6">
        <h2 id="modal-title" className="text-base font-semibold">
          {title}
        </h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng hộp thoại"
          className="grid size-8 shrink-0 place-items-center rounded-md text-ink-soft hover:bg-accent-wash hover:text-ink"
        >
          <X aria-hidden="true" className="size-4" />
        </button>
      </div>
      <div className="px-4 py-5 sm:px-6">{children}</div>
    </dialog>
  )
}

export function ConfirmModal({ title, message, confirmLabel, onConfirm, onClose }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  async function confirm() {
    setBusy(true)
    setError(null)
    try {
      await onConfirm()
      onClose()
    } catch (caught) {
      setError(caught.message)
      setBusy(false)
    }
  }

  return (
    <Modal title={title} onClose={onClose}>
      <p className="text-sm">{message}</p>
      <div className="mt-3">
        <ErrorNote>{error}</ErrorNote>
      </div>
      <div className="mt-4 flex justify-end gap-2">
        <Button onClick={onClose}>Hủy</Button>
        <Button variant="danger" onClick={confirm} disabled={busy}>
          {confirmLabel}
        </Button>
      </div>
    </Modal>
  )
}

export function Pagination({ page, pageSize, total, onChange }) {
  const lastPage = Math.max(1, Math.ceil(total / pageSize))
  if (total === 0) return null
  const first = (page - 1) * pageSize + 1
  const last = Math.min(page * pageSize, total)
  return (
    <nav aria-label="Phân trang" className="mt-3 flex flex-wrap items-center justify-between gap-3 text-xs text-ink-soft">
      <span>
        {first}–{last} trong {total}
      </span>
      <span className="flex gap-2">
        <Button onClick={() => onChange(page - 1)} disabled={page <= 1}>
          <ChevronLeft aria-hidden="true" className="size-3.5" />
          Trang trước
        </Button>
        <Button onClick={() => onChange(page + 1)} disabled={page >= lastPage}>
          Trang sau
          <ChevronRight aria-hidden="true" className="size-3.5" />
        </Button>
      </span>
    </nav>
  )
}

export function PageHeader({ title, description, children }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="page-title">{title}</h1>
        {description && <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-soft">{description}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  )
}

export function TableScroll({ children, framed = true }) {
  return <div className={framed ? 'table-scroll surface' : 'table-scroll'}>{children}</div>
}

export function LoadingNote({ children = 'Đang tải...' }) {
  return (
    <p role="status" className="surface flex items-center gap-2 px-4 py-5 text-sm text-ink-soft">
      <LoaderCircle aria-hidden="true" className="size-4 text-accent motion-safe:animate-spin" />
      {children}
    </p>
  )
}

export function EmptyNote({ children, framed = false, icon: Icon = FolderOpen }) {
  return (
    <div className={framed ? 'empty-note surface' : 'empty-note'}>
      <Icon aria-hidden="true" className="size-5 text-accent" />
      <p>{children}</p>
    </div>
  )
}

const PILL_STYLES = {
  ok: 'bg-ok-wash text-ok',
  danger: 'bg-danger-wash text-danger-dark',
  warn: 'bg-warn-wash text-warn',
  neutral: 'bg-rule/60 text-ink-soft',
  accent: 'bg-accent-wash text-accent-dark',
}

export function Pill({ tone = 'neutral', children }) {
  return (
    <span className={`inline-block rounded-sm px-2 py-1 text-xs font-medium whitespace-nowrap ${PILL_STYLES[tone]}`}>
      {children}
    </span>
  )
}

export function OnlineDot({ online }) {
  return (
    <span className={`inline-flex items-center gap-1.5 text-sm ${online ? 'text-ok' : 'text-ink-soft'}`}>
      <span
        aria-hidden="true"
        className={`size-2 rounded-full ${online ? 'bg-ok' : 'border border-ink-soft bg-transparent'}`}
      />
      {online ? 'Online' : 'Offline'}
    </span>
  )
}

export function LiveIndicator({ status }) {
  const text = {
    live: 'Đang cập nhật trực tiếp',
    connecting: 'Đang kết nối...',
    offline: 'Mất kết nối trực tiếp, đang thử lại',
  }[status]
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-medium ${
      status === 'offline' ? 'bg-danger-wash text-danger-dark' : 'bg-accent-wash text-accent-dark'
    }`}>
      <Radio aria-hidden="true" className="size-3.5 shrink-0" />
      {text}
    </span>
  )
}
