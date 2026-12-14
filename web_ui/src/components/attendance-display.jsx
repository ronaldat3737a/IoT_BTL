import { Check } from 'lucide-react'

export function AttendanceMark({ animated = false }) {
  return (
    <span className={`mx-auto grid size-6 place-items-center rounded-full bg-accent-wash text-accent ${animated ? 'attendance-pop' : ''}`}>
      <Check aria-hidden="true" className="size-3.5" strokeWidth={2.4} />
    </span>
  )
}

export function AttendanceSummary({ present, total }) {
  return (
    <div
      role="img"
      aria-label={`${present} trên ${total} sinh viên đã có mặt`}
      className="shrink-0 rounded-md border border-rule bg-paper px-4 py-3 sm:px-5"
    >
      <p aria-hidden="true" className="text-xs font-medium text-ink-soft">Sinh viên đã có mặt</p>
      <p aria-hidden="true" className="mt-1 text-2xl leading-tight font-bold tracking-tight text-navy">
        {present}<span className="ml-1 text-base font-medium text-ink-soft">/ {total}</span>
      </p>
    </div>
  )
}
