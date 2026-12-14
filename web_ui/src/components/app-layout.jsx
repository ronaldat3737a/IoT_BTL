import { ClipboardCheck, ClipboardList, Cpu, LayoutDashboard, LogOut, ScanLine, Users } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../contexts/auth-context'
import ServerStatusBadge from './server-status-badge'
import { Button } from './ui'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Tổng quan', icon: LayoutDashboard },
  { to: '/exam-rooms', label: 'Phòng thi', icon: ClipboardList },
  { to: '/students', label: 'Sinh viên', icon: Users },
  { to: '/devices', label: 'Thiết bị', icon: Cpu },
  { to: '/scan-logs', label: 'Nhật ký quét', icon: ScanLine },
]

export default function AppLayout() {
  const { user, logout } = useAuth()

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark"><ClipboardCheck aria-hidden="true" className="size-5" /></span>
          <span>Điểm danh<span className="brand-caption"> phòng thi</span></span>
        </div>
        <nav aria-label="Điều hướng chính" className="side-nav">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className="side-link">
              <Icon aria-hidden="true" className="size-4 shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0">
        <header className="topbar">
          <div className="app-content flex min-h-14 flex-wrap items-center justify-between gap-x-2 gap-y-1 py-2.5 sm:gap-x-4">
            <ServerStatusBadge />
            <div className="flex min-w-0 items-center gap-2 sm:gap-4">
              <span className="min-w-0 truncate text-xs font-medium text-ink">{user.full_name}</span>
              <Button variant="quiet" className="px-1.5 sm:px-3" onClick={logout}>
                <LogOut aria-hidden="true" className="size-3.5" />
                Đăng xuất
              </Button>
            </div>
          </div>
        </header>
        <main className="app-content workspace">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
