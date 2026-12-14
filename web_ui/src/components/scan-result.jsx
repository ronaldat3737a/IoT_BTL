import { Check, X } from 'lucide-react'
import { REASON_LABELS } from '../lib/format'

/** Kết quả quét luôn có cả biểu tượng và chữ, không chỉ dựa vào màu. */
export default function ScanResult({ result, reason }) {
  if (result === 'accepted') {
    return (
      <span className="inline-flex items-center gap-1 text-sm text-accent-dark">
        <Check aria-hidden="true" className="size-3.5" />
        Chấp nhận
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 text-sm text-danger-dark">
      <X aria-hidden="true" className="size-3.5 shrink-0" />
      {REASON_LABELS[reason] ?? reason ?? 'Từ chối'}
    </span>
  )
}
