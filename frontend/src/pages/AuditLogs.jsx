import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Download, History, Search } from 'lucide-react'
import { Badge, EmptyState, ErrorState, PageLoader, Pagination } from '../components/ui'
import api, { apiError } from '../lib/api'
import { formatDate, titleCase } from '../lib/format'
import { useToast } from '../context/ToastContext'

const ACTOR_TYPES = ['USER', 'VENDOR', 'SYSTEM', 'API']

export default function AuditLogs() {
  const toast = useToast()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [page, setPage] = useState(1)
  const [eventType, setEventType] = useState('')
  const [actorType, setActorType] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data: payload } = await api.get('/audit-logs', {
        params: {
          page,
          page_size: 50,
          event_type: eventType || undefined,
          actor_type: actorType || undefined,
        },
      })
      setData(payload)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [page, eventType, actorType])

  useEffect(() => {
    load()
  }, [load])

  const exportCsv = () => {
    if (!data?.items?.length) {
      toast.info('Nothing to export')
      return
    }
    const headers = ['Timestamp', 'Event', 'Actor type', 'Actor', 'Application', 'Description']
    const escape = (value) => `"${String(value ?? '').replace(/"/g, '""')}"`
    const csv = [
      headers.join(','),
      ...data.items.map((item) =>
        [item.created_at, item.event_type, item.actor_type, item.actor_label, item.application_id, item.description]
          .map(escape)
          .join(','),
      ),
    ].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `vendoraboard-audit-${new Date().toISOString().slice(0, 10)}.csv`
    link.click()
    URL.revokeObjectURL(url)
    toast.success('Audit page exported')
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Audit logs</h2>
          <p className="text-sm text-slate-500">
            Append-only record of every workflow, decision, override, upload and notification.
          </p>
        </div>
        <button onClick={exportCsv} className="btn-secondary">
          <Download className="h-4 w-4" /> Export CSV
        </button>
      </div>

      <div className="card flex flex-col gap-2 p-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <select
            className="input pl-9"
            value={eventType}
            onChange={(event) => {
              setEventType(event.target.value)
              setPage(1)
            }}
          >
            <option value="">All event types</option>
            {(data?.event_types || []).map((type) => (
              <option key={type} value={type}>{titleCase(type)}</option>
            ))}
          </select>
        </div>
        <select
          className="input sm:w-56"
          value={actorType}
          onChange={(event) => {
            setActorType(event.target.value)
            setPage(1)
          }}
        >
          <option value="">All actors</option>
          {ACTOR_TYPES.map((type) => (
            <option key={type} value={type}>{titleCase(type)}</option>
          ))}
        </select>
      </div>

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !data ? (
        <PageLoader label="Loading audit trail…" />
      ) : !data?.items?.length ? (
        <div className="card">
          <EmptyState icon={History} title="No audit events" description="Activity will be recorded here automatically." />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">Timestamp</th>
                  <th className="table-th">Event</th>
                  <th className="table-th">Actor</th>
                  <th className="table-th">Application</th>
                  <th className="table-th">Description</th>
                  <th className="table-th">Change</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((item) => (
                  <tr key={item.id} className="align-top hover:bg-slate-50">
                    <td className="table-td whitespace-nowrap text-xs text-slate-500">{formatDate(item.created_at)}</td>
                    <td className="table-td">
                      <Badge tone="neutral">{titleCase(item.event_type)}</Badge>
                    </td>
                    <td className="table-td">
                      <p className="text-sm text-slate-800">{item.actor_label || '—'}</p>
                      <p className="text-xs text-slate-500">{titleCase(item.actor_type)}</p>
                    </td>
                    <td className="table-td">
                      {item.application_id ? (
                        <Link
                          to={`/app/submissions/${item.submission_id}/audit`}
                          className="font-mono text-xs font-semibold text-navy-700 hover:underline"
                        >
                          {item.application_id}
                        </Link>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                    <td className="table-td max-w-lg">
                      <p className="text-sm text-slate-700">{item.description}</p>
                    </td>
                    <td className="table-td whitespace-nowrap font-mono text-[11px] text-slate-500">
                      {item.old_value || item.new_value ? (
                        <>
                          {item.old_value ?? '—'} → {item.new_value ?? '—'}
                        </>
                      ) : (
                        '—'
                      )}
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
