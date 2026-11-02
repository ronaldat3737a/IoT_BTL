import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './components/app-layout'
import PlaceholderPage from './pages/placeholder-page'

// Khung điều hướng. Mỗi trang được làm thật ở các giai đoạn sau (xem PLAN.md).
export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<PlaceholderPage title="Đăng nhập" />} />
      <Route element={<AppLayout />}>
        <Route path="/dashboard" element={<PlaceholderPage title="Tổng quan" />} />
        <Route path="/students" element={<PlaceholderPage title="Sinh viên" />} />
        <Route path="/exam-rooms" element={<PlaceholderPage title="Phòng thi" />} />
        <Route path="/exam-rooms/:roomId" element={<PlaceholderPage title="Chi tiết phòng thi" />} />
        <Route path="/devices" element={<PlaceholderPage title="Thiết bị" />} />
        <Route path="/scan-logs" element={<PlaceholderPage title="Nhật ký quét" />} />
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}
