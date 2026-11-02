// Để trống khi dùng dev server: Vite chuyển tiếp /api và /ws tới backend
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''
const TOKEN_KEY = 'exam-attendance-token'

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

let memoryToken = null
let onUnauthorized = () => {}

export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler
}

// localStorage có thể bị chặn (cửa sổ riêng tư), khi đó token chỉ giữ trong bộ nhớ
export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) ?? memoryToken
  } catch {
    return memoryToken
  }
}

export function setToken(token) {
  memoryToken = token
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    // Đã có bản trong bộ nhớ
  }
}

function errorMessage(body, status) {
  const detail = body?.detail
  if (typeof detail === 'string') return detail
  // Lỗi kiểm tra dữ liệu của FastAPI là một danh sách
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((item) => String(item.msg).replace(/^Value error, /, '')).join('. ')
  }
  return `Máy chủ trả về lỗi ${status}`
}

async function send(path, { method = 'GET', json, formData } = {}) {
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (json !== undefined) headers['Content-Type'] = 'application/json'

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: json !== undefined ? JSON.stringify(json) : formData,
    })
  } catch {
    throw new ApiError('Không kết nối được máy chủ. Hãy kiểm tra server đã chạy chưa.', 0)
  }

  if (response.status === 401 && token) onUnauthorized()
  return response
}

async function request(path, options) {
  const response = await send(path, options)
  if (response.status === 204) return null
  const body = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(errorMessage(body, response.status), response.status)
  return body
}

export const api = {
  get: (path) => request(path),
  post: (path, json) => request(path, { method: 'POST', json }),
  put: (path, json) => request(path, { method: 'PUT', json }),
  delete: (path) => request(path, { method: 'DELETE' }),
  upload: (path, file) => {
    const formData = new FormData()
    formData.append('file', file)
    return request(path, { method: 'POST', formData })
  },
}

export async function downloadFile(path, filename) {
  const response = await send(path)
  if (!response.ok) throw new ApiError(`Không tải được file (lỗi ${response.status})`, response.status)
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

/** /api/health trả 503 kèm JSON khi database lỗi, nên không coi 503 là lỗi kết nối. */
export async function fetchHealth() {
  const response = await fetch(`${API_BASE_URL}/api/health`)
  if (response.status !== 200 && response.status !== 503) {
    throw new ApiError(`Máy chủ trả về lỗi ${response.status}`, response.status)
  }
  return response.json()
}

export function webSocketUrl(path) {
  const base = API_BASE_URL || window.location.origin
  return `${base.replace(/^http/, 'ws')}${path}`
}

export function toQuery(params) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') query.set(key, value)
  }
  const text = query.toString()
  return text ? `?${text}` : ''
}
