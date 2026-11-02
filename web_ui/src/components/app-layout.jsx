import { CalendarCheck, Cpu, DoorOpen, History, LayoutDashboard, Users } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'
import ServerStatusBadge from './server-status-badge'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Tổng quan', icon: LayoutDashboard },
  { to: '/students', label: 'Sinh viên', icon: Users },
  { to: '/exam-rooms', label: 'Phòng thi', icon: DoorOpen },
  { to: '/devices', label: 'Thiết bị', icon: Cpu },
  { to: '/scan-logs', label: 'Nhật ký quét', icon: History },
]

function navLinkClass({ isActive }) {
  const base = 'flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium'
  return isActive
    ? `${base} bg-indigo-600 text-white`
    : `${base} text-slate-700 hover:bg-slate-200 dark:text-slate-200 dark:hover:bg-slate-800`
}

export default function AppLayout() {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 md:flex dark:bg-slate-950 dark:text-slate-100">
      <aside className="border-b border-slate-200 bg-white p-4 md:w-60 md:shrink-0 md:border-r md:border-b-0 dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4 flex items-center gap-2 font-semibold">
          <CalendarCheck aria-hidden="true" className="size-5 text-indigo-600" />
          Điểm danh phòng thi
        </div>
        <nav aria-label="Điều hướng chính" className="flex gap-1 overflow-x-auto md:flex-col">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className={navLinkClass}>
              <Icon aria-hidden="true" className="size-4" />
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="flex justify-end border-b border-slate-200 bg-white px-6 py-3 dark:border-slate-800 dark:bg-slate-900">
          <ServerStatusBadge />
        </header>
        <main className="p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
