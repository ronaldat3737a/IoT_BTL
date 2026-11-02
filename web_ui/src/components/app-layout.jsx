import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../contexts/auth-context'
import ServerStatusBadge from './server-status-badge'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Tổng quan' },
  { to: '/exam-rooms', label: 'Phòng thi' },
  { to: '/students', label: 'Sinh viên' },
  { to: '/devices', label: 'Thiết bị' },
  { to: '/scan-logs', label: 'Nhật ký quét' },
]

function navLinkClass({ isActive }) {
  const base = 'shrink-0 border-b-2 px-1 py-3 text-sm font-medium'
  return isActive
    ? `${base} border-tim text-tim`
    : `${base} border-transparent text-ink-soft hover:border-rule-strong hover:text-ink`
}

export default function AppLayout() {
  const { user, logout } = useAuth()

  return (
    <div className="min-h-screen">
      <header className="border-b border-rule-strong bg-sheet">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 pt-3">
            <span className="font-semibold text-tim">Điểm danh phòng thi</span>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <ServerStatusBadge />
              <span className="text-xs text-ink-soft">{user.full_name}</span>
              <button type="button" onClick={logout} className="text-xs font-medium text-tim hover:underline">
                Đăng xuất
              </button>
            </div>
          </div>
          <nav aria-label="Điều hướng chính" className="flex gap-5 overflow-x-auto">
            {NAV_ITEMS.map(({ to, label }) => (
              <NavLink key={to} to={to} className={navLinkClass}>
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        <Outlet />
      </main>
    </div>
  )
}
