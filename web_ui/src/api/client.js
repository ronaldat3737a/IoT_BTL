// Để trống khi dùng dev server: Vite chuyển tiếp /api và /ws tới backend
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

export async function fetchHealth() {
  const response = await fetch(`${API_BASE_URL}/api/health`)
  // /api/health trả 503 kèm JSON khi database lỗi
  if (response.status !== 200 && response.status !== 503) {
    throw new Error(`Máy chủ trả về mã ${response.status}`)
  }
  return response.json()
}
