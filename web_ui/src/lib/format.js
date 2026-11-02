const TIME_ZONE = 'Asia/Ho_Chi_Minh'

const timeFormat = new Intl.DateTimeFormat('vi-VN', {
  timeZone: TIME_ZONE,
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: false,
})
const dateFormat = new Intl.DateTimeFormat('vi-VN', {
  timeZone: TIME_ZONE,
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
})
const longDateFormat = new Intl.DateTimeFormat('vi-VN', {
  timeZone: TIME_ZONE,
  weekday: 'long',
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
})

export function formatTime(iso) {
  return iso ? timeFormat.format(new Date(iso)) : ''
}

export function formatDateTime(iso) {
  if (!iso) return ''
  const date = new Date(iso)
  return `${dateFormat.format(date)} ${timeFormat.format(date)}`
}

/** Ngày thi từ API dạng "2026-11-03", không có múi giờ nên không đổi qua Date. */
export function formatExamDate(value) {
  const [year, month, day] = value.split('-')
  return `${day}/${month}/${year}`
}

export function formatLongToday() {
  return longDateFormat.format(new Date())
}

/** "08:00:00" thành "08:00" */
export function formatClock(value) {
  return value ? value.slice(0, 5) : ''
}

export function todayIso() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: TIME_ZONE }).format(new Date())
}

export const SCAN_TYPE_LABELS = { rfid: 'Thẻ', qr: 'QR thẻ sinh viên', cccd: 'CCCD' }

export const REASON_LABELS = {
  'Not found': 'Không tìm thấy sinh viên',
  'Not in room': 'Không thuộc phòng này',
  'Room closed': 'Phòng đang đóng',
  'Device not assigned': 'Thiết bị chưa gán phòng',
  'Student blocked': 'Sinh viên bị chặn',
  'Server error': 'Lỗi máy chủ',
}

export const STATUS_LABELS = { ACTIVE: 'Hoạt động', BLOCKED: 'Bị chặn' }
