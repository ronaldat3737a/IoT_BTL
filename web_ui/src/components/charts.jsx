import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Rectangle,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

// Đã kiểm tra bằng validate_palette.js: đạt độ tương phản và phân biệt với người mù màu.
// Màu đi theo ý nghĩa: chấp nhận luôn là tím, từ chối luôn là đỏ.
const COLOR_ACCEPTED = '#4a2fbd'
const COLOR_DENIED = '#c62828'
const COLOR_NEUTRAL = '#5c5880'
const COLOR_GRID = '#dcdef3'
const COLOR_SURFACE = '#f7f7fd'
const TICK = { fill: '#5c5880', fontSize: 12 }
const MAX_BAR_PX = 24
const ROW_HEIGHT_PX = 36

function TooltipBox({ title, rows }) {
  return (
    <div className="rounded-md border border-rule-strong bg-sheet px-3 py-2 text-sm shadow-md">
      {title && <p className="mb-1 text-xs text-ink-soft">{title}</p>}
      {rows.map((row) => (
        <p key={row.label} className="flex items-center gap-2">
          <span aria-hidden="true" className="h-0.5 w-3" style={{ backgroundColor: row.color }} />
          <span className="font-semibold">{row.value}</span>
          <span className="text-ink-soft">{row.label}</span>
        </p>
      ))}
    </div>
  )
}

function HourlyTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  const { accepted, denied } = payload[0].payload
  return (
    <TooltipBox
      title={label}
      rows={[
        { label: 'Chấp nhận', value: accepted, color: COLOR_ACCEPTED },
        { label: 'Từ chối', value: denied, color: COLOR_DENIED },
      ]}
    />
  )
}

/** Đoạn chấp nhận chỉ bo góc khi nằm trên cùng, tức là giờ đó không có lượt từ chối. */
function AcceptedSegment(props) {
  return <Rectangle {...props} radius={props.payload.denied > 0 ? 0 : [4, 4, 0, 0]} />
}

/** Thêm các giờ không có lượt quét, để trục thời gian không bị dồn lại. */
export function fillMissingHours(rows) {
  if (rows.length === 0) return []
  const byHour = new Map(rows.map((row) => [Number.parseInt(row.hour, 10), row]))
  const hours = [...byHour.keys()]
  const filled = []
  for (let hour = Math.min(...hours); hour <= Math.max(...hours); hour += 1) {
    filled.push(byHour.get(hour) ?? { hour: `${String(hour).padStart(2, '0')}:00`, accepted: 0, denied: 0 })
  }
  return filled
}

export function HourlyScansChart({ rows }) {
  const data = fillMissingHours(rows)
  return (
    <figure>
      <figcaption className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-soft">
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden="true" className="size-2.5 rounded-sm" style={{ backgroundColor: COLOR_ACCEPTED }} />
          Chấp nhận
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden="true" className="size-2.5 rounded-sm" style={{ backgroundColor: COLOR_DENIED }} />
          Từ chối
        </span>
      </figcaption>
      <ResponsiveContainer width="100%" height={220}>
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={COLOR_GRID} />
          <XAxis dataKey="hour" tick={TICK} tickLine={false} axisLine={{ stroke: COLOR_GRID }} />
          <YAxis allowDecimals={false} tick={TICK} tickLine={false} axisLine={false} width={32} />
          <Tooltip cursor={{ fill: COLOR_GRID, fillOpacity: 0.35 }} content={<HourlyTooltip />} isAnimationActive={false} />
          <Bar
            dataKey="accepted"
            stackId="scans"
            fill={COLOR_ACCEPTED}
            stroke={COLOR_SURFACE}
            strokeWidth={2}
            maxBarSize={MAX_BAR_PX}
            shape={AcceptedSegment}
            isAnimationActive={false}
          />
          <Bar
            dataKey="denied"
            stackId="scans"
            fill={COLOR_DENIED}
            stroke={COLOR_SURFACE}
            strokeWidth={2}
            maxBarSize={MAX_BAR_PX}
            radius={[4, 4, 0, 0]}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-xs text-tim">Xem dạng bảng</summary>
        <table className="ruled mt-2">
          <thead>
            <tr>
              <th scope="col">Giờ</th>
              <th scope="col">Chấp nhận</th>
              <th scope="col">Từ chối</th>
            </tr>
          </thead>
          <tbody>
            {data.map((row) => (
              <tr key={row.hour}>
                <td>{row.hour}</td>
                <td>{row.accepted}</td>
                <td>{row.denied}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  )
}

function CategoryTooltip({ active, payload, color }) {
  if (!active || !payload?.length) return null
  const { label, count } = payload[0].payload
  return <TooltipBox rows={[{ label, value: count, color }]} />
}

/** Một chuỗi số liệu: một màu, không cần chú giải, giá trị ghi ngay ở đầu thanh. */
export function CategoryBars({ rows, color = COLOR_NEUTRAL }) {
  return (
    <ResponsiveContainer width="100%" height={rows.length * ROW_HEIGHT_PX + 8}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 32, bottom: 4, left: 0 }}>
        <XAxis type="number" hide allowDecimals={false} />
        <YAxis type="category" dataKey="label" tick={TICK} tickLine={false} axisLine={false} width={190} />
        <Tooltip cursor={false} content={<CategoryTooltip color={color} />} isAnimationActive={false} />
        <Bar
          dataKey="count"
          fill={color}
          maxBarSize={18}
          radius={[0, 4, 4, 0]}
          activeBar={{ fillOpacity: 0.8 }}
          isAnimationActive={false}
        >
          <LabelList dataKey="count" position="right" fill="#211b4d" fontSize={13} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export const DENIED_COLOR = COLOR_DENIED
