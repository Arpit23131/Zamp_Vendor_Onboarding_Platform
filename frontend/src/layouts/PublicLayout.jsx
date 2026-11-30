import { Link, Outlet } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import { Logo } from '../components/Logo'

export default function PublicLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-white">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Logo />
          <nav className="flex items-center gap-1 sm:gap-2">
            <Link to="/track" className="btn-ghost text-sm">
              Track application
            </Link>
            <Link to="/login" className="btn-secondary hidden sm:inline-flex">
              Staff sign in
            </Link>
            <Link to="/register" className="btn-primary">
              Register vendor
              <ArrowRight className="h-4 w-4" />
            </Link>
          </nav>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-slate-50">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-8 text-sm text-slate-500 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>© {new Date().getFullYear()} VendorAboard. Vendor onboarding automation.</p>
          <div className="flex flex-wrap gap-4">
            <Link to="/register" className="hover:text-navy-700">Register</Link>
            <Link to="/track" className="hover:text-navy-700">Track</Link>
            <Link to="/login" className="hover:text-navy-700">Staff login</Link>
          </div>
        </div>
      </footer>
    </div>
  )
}
