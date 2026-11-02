import { useEffect, useId, useRef, useState } from 'react'
import { X } from 'lucide-react'

const BUTTON_VARIANTS = {
  primary: 'bg-tim text-white hover:bg-tim-dark',
  secondary: 'border border-rule-strong bg-sheet text-ink hover:border-tim hover:text-tim',
  danger: 'bg-do text-white hover:bg-do-dark',
  'danger-quiet': 'text-do-dark hover:bg-do-wash',
  quiet: 'text-tim hover:bg-tim-wash',
}

export function Button({ variant = 'secondary', className = '', type = 'button', ...props }) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium whitespace-nowrap disabled:cursor-not-allowed disabled:opacity-50 ${BUTTON_VARIANTS[variant]} ${className}`}
      {...props}
    />
  )
}

export const inputClass =
  'rounded border border-rule-strong bg-sheet px-2.5 py-1.5 text-sm text-ink placeholder:text-ink-soft/70 disabled:bg-paper disabled:text-ink-soft'

export function Field({ label, error, hint, required, children }) {
  const id = useId()
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
        {required && <span className="text-do-dark"> *</span>}
      </label>
      {children({ id, 'aria-describedby': describedBy, 'aria-invalid': error ? true : undefined })}
      {hint && !error && (
        <p id={`${id}-hint`} className="mt-1 text-xs text-ink-soft">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="mt-1 text-xs text-do-dark">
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
    <p role="alert" className="rounded border border-do/30 bg-do-wash px-3 py-2 text-sm text-do-dark">
      {children}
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
      className={`m-auto w-[calc(100%-2rem)] rounded-lg bg-sheet p-0 text-ink shadow-xl ${wide ? 'max-w-3xl' : 'max-w-lg'}`}
    >
      <div className="flex items-center justify-between gap-4 border-b border-rule px-5 py-3">
        <h2 id="modal-title" className="text-base font-semibold">
          {title}
        </h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng"
          className="rounded p-1 text-ink-soft hover:bg-tim-wash hover:text-ink"
        >
          <X aria-hidden="true" className="size-4" />
        </button>
      </div>
      <div className="px-5 py-4">{children}</div>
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
    <nav aria-label="Phân trang" className="mt-3 flex items-center justify-between gap-3 text-sm text-ink-soft">
      <span>
        {first}–{last} trong {total}
      </span>
      <span className="flex gap-2">
        <Button onClick={() => onChange(page - 1)} disabled={page <= 1}>
          Trang trước
        </Button>
        <Button onClick={() => onChange(page + 1)} disabled={page >= lastPage}>
          Trang sau
        </Button>
      </span>
    </nav>
  )
}

export function PageHeader({ title, description, children }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-sm text-ink-soft">{description}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  )
}

export function TableScroll({ children }) {
  return <div className="overflow-x-auto">{children}</div>
}

export function EmptyNote({ children }) {
  return <p className="border-b border-rule py-8 text-center text-sm text-ink-soft">{children}</p>
}

const PILL_STYLES = {
  ok: 'bg-ok-wash text-ok',
  danger: 'bg-do-wash text-do-dark',
  warn: 'bg-warn-wash text-warn',
  neutral: 'bg-rule/60 text-ink-soft',
  tim: 'bg-tim-wash text-tim-dark',
}

export function Pill({ tone = 'neutral', children }) {
  return (
    <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${PILL_STYLES[tone]}`}>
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
    <span className={`text-xs ${status === 'offline' ? 'text-do-dark' : 'text-ink-soft'}`}>{text}</span>
  )
}
