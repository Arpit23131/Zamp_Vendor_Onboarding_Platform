import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Bell,
  CheckCircle2,
  Database,
  Mail,
  Server,
  Settings as SettingsIcon,
  ShieldCheck,
  SlidersHorizontal,
  UserCog,
  XCircle,
} from 'lucide-react'
import { Badge, PageLoader } from '../components/ui'
import api from '../lib/api'
import { titleCase } from '../lib/format'
import { useAuth } from '../context/AuthContext'

export default function Settings() {
  const { user, isAdmin } = useAuth()
  const [health, setHealth] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api
      .get('/health')
      .then(({ data }) => setHealth(data))
      .catch(() => setHealth({ status: 'unreachable' }))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold text-slate-900">Settings</h2>
        <p className="text-sm text-slate-500">Platform configuration, validation rules and email delivery.</p>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Link
          to="/app/settings/validation-rules"
          className="card group flex items-start gap-4 p-5 transition-colors hover:border-navy-300"
        >
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
            <SlidersHorizontal className="h-5 w-5" />
          </span>
          <div className="flex-1">
            <h3 className="text-sm font-semibold text-slate-900">Validation rules</h3>
            <p className="mt-1 text-sm text-slate-600">
              Enable or disable deterministic checks and change their severity. Disabled rules are recorded as not
              applicable.
            </p>
          </div>
          <ArrowRight className="mt-1 h-4 w-4 text-slate-400 group-hover:text-navy-600" />
        </Link>

        <Link
          to="/app/settings/notifications"
          className="card group flex items-start gap-4 p-5 transition-colors hover:border-navy-300"
        >
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
            <Bell className="h-5 w-5" />
          </span>
          <div className="flex-1">
            <h3 className="text-sm font-semibold text-slate-900">Notification settings</h3>
            <p className="mt-1 text-sm text-slate-600">
              Configure the sender identity, support address and editable HTML templates for every status transition.
            </p>
          </div>
          <ArrowRight className="mt-1 h-4 w-4 text-slate-400 group-hover:text-navy-600" />
        </Link>

        {isAdmin && (
          <Link to="/app/users" className="card group flex items-start gap-4 p-5 transition-colors hover:border-navy-300">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
              <UserCog className="h-5 w-5" />
            </span>
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-slate-900">User management</h3>
              <p className="mt-1 text-sm text-slate-600">
                Create reviewer accounts, grant approval rights and deactivate access.
              </p>
            </div>
            <ArrowRight className="mt-1 h-4 w-4 text-slate-400 group-hover:text-navy-600" />
          </Link>
        )}

        <div className="card p-5">
          <div className="flex items-start gap-4">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
              <SettingsIcon className="h-5 w-5" />
            </span>
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-slate-900">Signed in as</h3>
              <p className="mt-1 text-sm text-slate-600">{user?.name}</p>
              <p className="text-xs text-slate-500">{user?.email}</p>
              <div className="mt-2 flex gap-2">
                <Badge tone="info">{titleCase(user?.role)}</Badge>
                {user?.can_approve && <Badge tone="success">Approval rights</Badge>}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <h3 className="section-title flex items-center gap-2">
            <Server className="h-4 w-4" /> System status
          </h3>
          {health && (
            <Badge tone={health.status === 'ok' ? 'success' : health.status === 'degraded' ? 'warning' : 'danger'}>
              {titleCase(health.status)}
            </Badge>
          )}
        </div>
        {loading ? (
          <PageLoader label="Checking services…" />
        ) : (
          <div className="grid gap-4 p-5 sm:grid-cols-2 lg:grid-cols-3">
            {[
              { icon: Database, label: 'Database', value: titleCase(health?.database || 'unknown'), ok: health?.database === 'ok' },
              { icon: Mail, label: 'Email provider', value: titleCase(health?.email_provider || 'unknown'), ok: health?.email_provider !== 'unconfigured' },
              { icon: ShieldCheck, label: 'OCR pipeline', value: health?.ocr_enabled ? 'Enabled' : 'Disabled', ok: Boolean(health?.ocr_enabled) },
              { icon: SlidersHorizontal, label: 'LLM assistance', value: health?.llm_enabled ? 'Enabled (optional)' : 'Disabled', ok: true },
              { icon: Server, label: 'Environment', value: titleCase(health?.environment || 'unknown'), ok: true },
              { icon: CheckCircle2, label: 'API version', value: health?.version || '—', ok: true },
            ].map((item) => {
              const Icon = item.icon
              return (
                <div key={item.label} className="flex items-center gap-3 rounded-lg border border-slate-200 px-3.5 py-3">
                  <Icon className={`h-4 w-4 ${item.ok ? 'text-emerald-600' : 'text-amber-600'}`} />
                  <div>
                    <p className="text-xs text-slate-500">{item.label}</p>
                    <p className="text-sm font-medium text-slate-800">{item.value}</p>
                  </div>
                  {item.ok ? (
                    <CheckCircle2 className="ml-auto h-4 w-4 text-emerald-500" />
                  ) : (
                    <XCircle className="ml-auto h-4 w-4 text-amber-500" />
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
