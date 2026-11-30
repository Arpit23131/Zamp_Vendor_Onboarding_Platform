import { useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Bell,
  Briefcase,
  CheckSquare,
  FileSearch,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  ScrollText,
  Settings,
  Users,
  X,
} from 'lucide-react'
import { Logo } from '../components/Logo'
import { useAuth } from '../context/AuthContext'
import { Badge } from '../components/ui'

const NAV = [
  { to: '/app', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/app/vendors', label: 'Vendors', icon: Briefcase },
  { to: '/app/submissions', label: 'Applications', icon: FileSearch },
  { to: '/app/processing', label: 'Document Processing', icon: ListChecks },
  { to: '/app/reviews', label: 'Reviews', icon: CheckSquare },
  { to: '/app/validations', label: 'Validation Insights', icon: ScrollText },
  { to: '/app/audit', label: 'Audit Logs', icon: ScrollText },
  { to: '/app/notifications', label: 'Notifications', icon: Bell },
  { to: '/app/settings', label: 'Settings', icon: Settings },
]

const TITLES = {
  '/app': 'Overview',
  '/app/vendors': 'Vendor management',
  '/app/submissions': 'Applications',
  '/app/processing': 'Document processing',
  '/app/reviews': 'Human review queue',
  '/app/validations': 'Validation insights',
  '/app/audit': 'Audit logs',
  '/app/notifications': 'Email notifications',
  '/app/users': 'User management',
  '/app/settings': 'Settings',
  '/app/settings/validation-rules': 'Validation rules',
  '/app/settings/notifications': 'Notification settings',
}

export default function AdminLayout() {
  const [open, setOpen] = useState(false)
  const { user, logout, isAdmin } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const title =
    TITLES[location.pathname] ||
    (location.pathname.startsWith('/app/submissions/')
      ? 'Application details'
      : location.pathname.startsWith('/app/reviews/')
        ? 'Review application'
        : location.pathname.startsWith('/app/vendors/')
          ? 'Vendor details'
          : 'VendorAboard')

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center justify-between px-5">
        <Logo light />
        <button className="text-navy-200 lg:hidden" onClick={() => setOpen(false)}>
          <X className="h-5 w-5" />
        </button>
      </div>
      <nav className="mt-2 flex-1 space-y-1 overflow-y-auto px-3 pb-4">
        {NAV.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-white/10 text-white'
                    : 'text-navy-200 hover:bg-white/5 hover:text-white'
                }`
              }
            >
              <Icon className="h-[18px] w-[18px]" />
              {item.label}
            </NavLink>
          )
        })}
        {isAdmin && (
          <NavLink
            to="/app/users"
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive ? 'bg-white/10 text-white' : 'text-navy-200 hover:bg-white/5 hover:text-white'
              }`
            }
          >
            <Users className="h-[18px] w-[18px]" />
            User management
          </NavLink>
        )}
      </nav>
      <div className="border-t border-white/10 p-3">
        <div className="flex items-center gap-3 rounded-lg px-2 py-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-navy-700 text-sm font-bold text-white">
            {user?.name?.charAt(0)?.toUpperCase() || 'U'}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-white">{user?.name}</p>
            <p className="truncate text-xs text-navy-300">{user?.role?.toLowerCase()}</p>
          </div>
          <button onClick={handleLogout} title="Sign out" className="text-navy-300 hover:text-white">
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen bg-slate-50">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 bg-navy-900 lg:block">{sidebar}</aside>
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 bg-navy-900">{sidebar}</aside>
        </div>
      )}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur sm:px-6">
          <button className="rounded-md p-2 text-slate-500 hover:bg-slate-100 lg:hidden" onClick={() => setOpen(true)}>
            <Menu className="h-5 w-5" />
          </button>
          <h1 className="flex-1 truncate text-base font-semibold text-slate-900 sm:text-lg">{title}</h1>
          <Badge tone="info" className="hidden sm:inline-flex">
            {user?.role}
          </Badge>
        </header>
        <main className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
