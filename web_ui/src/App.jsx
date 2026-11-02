import { Navigate, Route, Routes } from 'react-router-dom'
import AppLayout from './components/app-layout'
import { useAuth } from './contexts/auth-context'
import DashboardPage from './pages/dashboard-page'
import DevicesPage from './pages/devices-page'
import ExamRoomsPage from './pages/exam-rooms-page'
import LoginPage from './pages/login-page'
import RoomDetailPage from './pages/room-detail-page'
import ScanLogsPage from './pages/scan-logs-page'
import StudentsPage from './pages/students-page'

function RequireLogin({ children }) {
  const { user, checking } = useAuth()
  if (checking) {
    return <p className="p-8 text-sm text-ink-soft">Đang kiểm tra đăng nhập...</p>
  }
  return user ? children : <Navigate to="/login" replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireLogin>
            <AppLayout />
          </RequireLogin>
        }
      >
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/students" element={<StudentsPage />} />
        <Route path="/exam-rooms" element={<ExamRoomsPage />} />
        <Route path="/exam-rooms/:roomId" element={<RoomDetailPage />} />
        <Route path="/devices" element={<DevicesPage />} />
        <Route path="/scan-logs" element={<ScanLogsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  )
}
