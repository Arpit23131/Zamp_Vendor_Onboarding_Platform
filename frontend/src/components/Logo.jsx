import { Link } from 'react-router-dom'

export function Logo({ light = false, size = 'md' }) {
  const dims = size === 'sm' ? 'h-8 w-8' : 'h-9 w-9'
  return (
    <Link to="/" className="flex items-center gap-2.5">
      <span
        className={`flex ${dims} items-center justify-center rounded-lg bg-navy-900 text-white shadow-card`}
      >
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.2">
          <path d="M4 20V7l8-4 8 4v13" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M9 20v-6h6v6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
      <span className={`text-lg font-extrabold tracking-tight ${light ? 'text-white' : 'text-navy-900'}`}>
        Vendor<span className={light ? 'text-navy-200' : 'text-navy-500'}>Aboard</span>
      </span>
    </Link>
  )
}
