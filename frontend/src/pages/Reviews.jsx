import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, CheckSquare, Clock, Inbox, ShieldAlert } from 'lucide-react'
import {
  Badge,
  EmptyState,
  ErrorState,
  PageLoader,
  Pagination,
  StatusBadge,
  Tabs,
} from '../components/ui'
import api, { apiError } from '../lib/api'
import { formatDate, relativeTime } from '../lib/format'

const TABS = [
  { key: 'REQUIRES_REVIEW', label: 'Requires review' },
  { key: 'PENDING', label: 'Awaiting vendor' },
  { key: '', label: 'All applications' },
]

export default function Reviews() {
  const [status, setStatus] = useState('REQUIRES_REVIEW')
  const [data, setData] = useState(null)
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [page, setPage] = useState(1)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [listRes, summaryRes] = await Promise.all([
        api.get('/submissions', {
          params: { page, page_size: 20, status: status || undefined, sort: 'updated_at', order: 'asc' },
        }),
        api.get('/dashboard/summary'),
      ])
      setData(listRes.data)
      setSummary(summaryRes.data.kpis)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [page, status])

  useEffect(() => {
    load()
  }, [load])

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold text-slate-900">Human review queue</h2>
        <p className="text-sm text-slate-500">
          Applications the deterministic engine escalated. Oldest untouched applications are listed first.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="card flex items-center gap-3 p-4">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-700">
            <ShieldAlert className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xl font-bold text-slate-900">{summary?.requires_review ?? '—'}</p>
            <p className="text-xs text-slate-500">Requires review</p>
          </div>
        </div>
        <div className="card flex items-center gap-3 p-4">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-50 text-amber-700">
            <Clock className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xl font-bold text-slate-900">{summary?.pending ?? '—'}</p>
            <p className="text-xs text-slate-500">Awaiting vendor information</p>
          </div>
        </div>
        <div className="card flex items-center gap-3 p-4">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
            <CheckSquare className="h-5 w-5" />
          </span>
          <div>
            <p className="text-xl font-bold text-slate-900">{summary?.manual_reviews ?? '—'}</p>
            <p className="text-xs text-slate-500">Manual decisions recorded</p>
          </div>
        </div>
      </div>

      <div className="card p-3">
        <Tabs
          tabs={TABS}
          active={status}
          onChange={(key) => {
            setStatus(key)
            setPage(1)
          }}
        />
      </div>

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !data ? (
        <PageLoader label="Loading review queue…" />
      ) : !data?.items?.length ? (
        <div className="card">
          <EmptyState
            icon={Inbox}
            title="Queue is clear"
            description="No applications currently need attention in this view."
          />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">Application</th>
                  <th className="table-th">Vendor</th>
                  <th className="table-th">Status</th>
                  <th className="table-th">Why it needs attention</th>
                  <th className="table-th">Missing</th>
                  <th className="table-th">Waiting since</th>
                  <th className="table-th text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="table-td">
                      <p className="font-mono text-sm font-semibold text-navy-700">{item.application_id}</p>
                      <p className="text-xs text-slate-500">v{item.submission_version}</p>
                    </td>
                    <td className="table-td">
                      <p className="font-medium text-slate-800">{item.company_name}</p>
                      <p className="text-xs text-slate-500">{item.contact_person}</p>
                    </td>
                    <td className="table-td"><StatusBadge status={item.status} /></td>
                    <td className="table-td max-w-md">
                      <p className="line-clamp-2 text-sm text-slate-700">{item.decision_summary || '—'}</p>
                    </td>
                    <td className="table-td">
                      <div className="flex flex-wrap gap-1">
                        {(item.missing_documents || []).slice(0, 3).map((doc) => (
                          <Badge key={doc} tone="warning">{doc.replace(/_/g, ' ').toLowerCase()}</Badge>
                        ))}
                        {!(item.missing_documents || []).length && <span className="text-xs text-slate-400">None</span>}
                      </div>
                    </td>
                    <td className="table-td text-xs text-slate-500">
                      {relativeTime(item.updated_at)}
                      <p>{formatDate(item.updated_at, false)}</p>
                    </td>
                    <td className="table-td text-right">
                      <Link to={`/app/submissions/${item.id}`} className="btn-primary px-3 py-1.5 text-xs">
                        Review <ArrowUpRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="border-t border-slate-200 px-4 py-3">
            <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />
          </div>
        </div>
      )}
    </div>
  )
}
