/** Dấu tick viết tay bằng mực tím. `animated`: vẽ dần khi sinh viên vừa quét xong. */
export function HandTick({ animated = false }) {
  return (
    <svg
      viewBox="0 0 28 24"
      aria-hidden="true"
      className={`mx-auto h-5 w-6 ${animated ? 'tick-draw' : ''}`}
    >
      <path
        d="M4 13 C6 15 8 18 10 20 C13 14 18 8 25 3"
        fill="none"
        stroke="var(--color-tim)"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

/** Sĩ số viết tay, khoanh đỏ như điểm trên bài kiểm tra. */
export function CircledScore({ present, total }) {
  return (
    <div
      role="img"
      aria-label={`${present} trên ${total} sinh viên đã có mặt`}
      className="relative flex h-24 w-44 shrink-0 items-center justify-center"
    >
      <svg viewBox="0 0 176 96" aria-hidden="true" className="absolute inset-0 size-full" preserveAspectRatio="none">
        <path
          d="M138 13 C104 -1 34 3 14 38 C-1 68 50 93 104 88 C150 84 182 52 160 26 C148 12 116 6 88 8"
          fill="none"
          stroke="var(--color-do)"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
      </svg>
      <span className="font-hand text-5xl leading-none text-do-dark">
        {present}/{total}
      </span>
    </div>
  )
}
