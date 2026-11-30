import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  BadgeCheck,
  CheckCircle2,
  Clock,
  FileScan,
  FileWarning,
  Mail,
  RefreshCw,
  ShieldAlert,
  Users,
} from 'lucide-react'
import { Badge, EmptyState, ErrorState, PageLoader, StatusBadge } from '../components/ui'
import api, { apiError } from '../lib/api'
import { formatDate, formatDuration, relativeTime, titleCase } from '../lib/format'

const STATUS_COLORS = {
  APPROVED: '#059669',
  PENDING: '#d97706',
  REJECTED: '#dc2626',
  REQUIRES_REVIEW: '#4f46e5',
}

function Kpi({ icon: Icon, label, value, hint, tone = 'navy' }) {
  const tones = {
    navy: 'bg-navy-50 text-navy-700',
    green: 'bg-emerald-50 text-emerald-700',
    amber: 'bg-amber-50 text-amber-700',
    red: 'bg-red-50 text-red-700',
    indigo: 'bg-indigo-50 text-indigo-700',
  }
  return (
    <div className="card p-4">
      <div className="flex items-start justify-between gap-3">
        <div className={`flex h-9 w-9 items-center justify-center rounded-lg ${tones[tone]}`}>
          <Icon className="h-[18px] w-[18px]" />
        </div>
      </div>
      <p className="mt-3 text-2xl font-bold tracking-tight text-slate-900">{value}</p>
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  )
}

function ChartCard({ title, subtitle, children, action }) {
  return (
    <div className="card p-5">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h3 className="section-title">{title}</h3>
          {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </div>
  )
}

export default function Dashboard() {
  const [summary, setSummary] = useState(null)
  const [analytics, setAnalytics] = useState(null)
  const [activity, setActivity] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const [summaryRes, analyticsRes, activityRes] = await Promise.all([
        api.get('/dashboard/summary'),
        api.get('/dashboard/analytics'),
        api.get('/dashboard/recent-activity'),
      ])
      setSummary(summaryRes.data)
      setAnalytics(analyticsRes.data)
      setActivity(activityRes.data)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  if (loading && !summary) return <PageLoader label="Loading live metrics…" />
  if (error) return <ErrorState message={error} onRetry={load} />
  if (!summary) return null

  const { kpis, documents, email } = summary
  const hasData = kpis.total_submissions > 0

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Operations overview</h2>
          <p className="text-sm text-slate-500">
            Every figure below is computed from live submissions, validations and notifications.
          </p>
        </div>
        <button onClick={load} className="btn-secondary" disabled={loading}>
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
        </button>
      </div>

      {!hasData && (
        <EmptyState
          icon={FileScan}
          title="No applications yet"
          description="Register a vendor or run the demo seed to populate the platform with real processing data."
          action={
            <Link to="/register" className="btn-primary">
              Register a vendor
            </Link>
          }
        />
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi icon={Users} label="Total vendors" value={kpis.total_vendors} hint={`${kpis.total_submissions} application(s)`} />
        <Kpi icon={BadgeCheck} label="Approved" value={kpis.approved} tone="green" hint={`${kpis.approval_rate}% approval rate`} />
        <Kpi icon={FileWarning} label="Pending info" value={kpis.pending} tone="amber" hint="Awaiting vendor documents" />
        <Kpi icon={ShieldAlert} label="Requires review" value={kpis.requires_review} tone="indigo" hint={`${kpis.manual_reviews} manual decision(s)`} />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi icon={AlertTriangle} label="Rejected" value={kpis.rejected} tone="red" hint={`${kpis.critical_flags} critical flags`} />
        <Kpi icon={Clock} label="Avg. processing" value={formatDuration(kpis.avg_processing_minutes)} hint="Submission to decision" />
        <Kpi icon={FileScan} label="Documents" value={documents.total} hint={`${documents.unreadable} unreadable · ${documents.low_confidence} low confidence`} />
        <Kpi icon={Mail} label="Emails sent" value={email.sent} tone={email.failed ? 'red' : 'green'} hint={`${email.failed} failed delivery`} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <ChartCard title="Submissions over time" subtitle="Weekly submissions with approved and rejected outcomes">
            {analytics?.submission_trend?.length ? (
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={analytics.submission_trend} margin={{ left: -18, right: 8, top: 8 }} barGap={2}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="week" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} axisLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} axisLine={false} allowDecimals={false} />
                  <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8, border: '1px solid #e2e8f0' }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="submitted" fill="#274a89" radius={[4, 4, 0, 0]} maxBarSize={34} name="Submitted" />
                  <Bar dataKey="approved" fill="#059669" radius={[4, 4, 0, 0]} maxBarSize={34} name="Approved" />
                  <Bar dataKey="rejected" fill="#dc2626" radius={[4, 4, 0, 0]} maxBarSize={34} name="Rejected" />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <p className="py-16 text-center text-sm text-slate-500">No submission history yet.</p>
            )}
          </ChartCard>
        </div>

        <ChartCard title="Decision distribution" subtitle="Current status of all applications">
          {analytics?.approval_vs_rejection?.some((row) => row.value > 0) ? (
            <ResponsiveContainer width="100%" height={260}>
              <PieChart>
                <Pie
                  data={analytics.approval_vs_rejection.filter((row) => row.value > 0)}
                  dataKey="value"
                  nameKey="label"
                  innerRadius={55}
                  outerRadius={85}
                  paddingAngle={2}
                >
                  {analytics.approval_vs_rejection
                    .filter((row) => row.value > 0)
                    .map((row) => (
                      <Cell key={row.label} fill={STATUS_COLORS[row.label.toUpperCase().replace(' ', '_')] || '#94a3b8'} />
                    ))}
                </Pie>
                <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8, border: '1px solid #e2e8f0' }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <p className="py-16 text-center text-sm text-slate-500">No decisions recorded yet.</p>
          )}
        </ChartCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <ChartCard title="Validation hotspots" subtitle="Rules producing failures or review flags">
          {analytics?.rule_hotspots?.length ? (
            <ResponsiveContainer width="100%" height={Math.max(220, analytics.rule_hotspots.slice(0, 6).length * 44)}>
              <BarChart
                data={analytics.rule_hotspots.slice(0, 6)}
                layout="vertical"
                margin={{ left: 8, right: 24, top: 4, bottom: 4 }}
                barCategoryGap={10}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} tickLine={false} axisLine={false} allowDecimals={false} />
                <YAxis
                  type="category"
                  dataKey="rule_name"
                  width={190}
                  tick={{ fontSize: 10, fill: '#475569' }}
                  tickLine={false}
                  axisLine={false}
                  tickFormatter={(value) => {
                    const label = value.replace(/_/g, ' ').toLowerCase()
                    return label.length > 28 ? `${label.slice(0, 27)}…` : label
                  }}
                />
                <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8, border: '1px solid #e2e8f0' }} />
                <Bar dataKey="count" fill="#4f46e5" radius={[0, 4, 4, 0]} maxBarSize={20} name="Occurrences" />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="py-16 text-center text-sm text-slate-500">No failing rules — everything passed.</p>
          )}
        </ChartCard>

        <ChartCard title="Recent activity" subtitle="Latest audited events">
          <ul className="space-y-3">
            {(activity?.activity_feed || []).slice(0, 7).map((event) => (
              <li key={event.id} className="flex gap-3">
                <span className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-500">
                  <Activity className="h-3.5 w-3.5" />
                </span>
                <div className="min-w-0">
                  <p className="text-sm text-slate-800">{event.description}</p>
                  <p className="text-xs text-slate-500">
                    {relativeTime(event.created_at)} · {titleCase(event.event_type)}
                  </p>
                </div>
              </li>
            ))}
            {!activity?.activity_feed?.length && (
              <li className="py-10 text-center text-sm text-slate-500">No activity recorded yet.</li>
            )}
          </ul>
        </ChartCard>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
            <h3 className="section-title">Recently registered</h3>
            <Link to="/app/submissions" className="text-xs font-semibold text-navy-700 hover:underline">
              View all
            </Link>
          </div>
          <ul className="divide-y divide-slate-100">
            {(activity?.recently_registered || []).slice(0, 5).map((item) => (
              <li key={item.id}>
                <Link
                  to={`/app/submissions/${item.id}`}
                  className="flex items-center justify-between gap-3 px-5 py-3 hover:bg-slate-50"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-800">{item.company_name}</p>
                    <p className="text-xs text-slate-500">
                      {item.application_id} · {formatDate(item.submitted_at, false)}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <StatusBadge status={item.status} />
                    <ArrowUpRight className="h-4 w-4 text-slate-400" />
                  </div>
                </Link>
              </li>
            ))}
            {!activity?.recently_registered?.length && (
              <li className="px-5 py-8 text-center text-sm text-slate-500">No applications yet.</li>
            )}
          </ul>
        </div>

        <div className="card">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
            <h3 className="section-title">Recent documents</h3>
            <Link to="/app/processing" className="text-xs font-semibold text-navy-700 hover:underline">
              Processing
            </Link>
          </div>
          <ul className="divide-y divide-slate-100">
            {(activity?.recent_documents || []).slice(0, 5).map((doc) => (
              <li key={doc.id} className="flex items-center justify-between gap-3 px-5 py-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-slate-800">{doc.type_label}</p>
                  <p className="truncate text-xs text-slate-500">
                    {doc.company_name} · {doc.application_id}
                  </p>
                </div>
                <Badge
                  tone={
                    doc.processing_status === 'COMPLETED'
                      ? 'success'
                      : doc.processing_status === 'UNREADABLE'
                        ? 'danger'
                        : 'warning'
                  }
                >
                  {titleCase(doc.processing_status)}
                </Badge>
              </li>
            ))}
            {!activity?.recent_documents?.length && (
              <li className="px-5 py-8 text-center text-sm text-slate-500">No documents uploaded yet.</li>
            )}
          </ul>
        </div>
      </div>
    </div>
  )
}
