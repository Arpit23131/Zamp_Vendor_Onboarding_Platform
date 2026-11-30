import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, Download, FileSearch, Filter, Search } from 'lucide-react'
import { EmptyState, ErrorState, PageLoader, Pagination, StatusBadge, Tabs } from '../components/ui'
import api, { apiError } from '../lib/api'
import { formatDate, relativeTime } from '../lib/format'
import { useToast } from '../context/ToastContext'

const STATUS_TABS = [
  { key: '', label: 'All' },
  { key: 'APPROVED', label: 'Approved' },
  { key: 'PENDING', label: 'Pending' },
  { key: 'REQUIRES_REVIEW', label: 'Requires review' },
  { key: 'REJECTED', label: 'Rejected' },
]

function toCsv(rows) {
  const headers = ['Application', 'Company', 'Contact', 'Email', 'Status', 'Documents', 'Submitted']
  const escape = (value) => `"${String(value ?? '').replace(/"/g, '""')}"`
  return [
    headers.join(','),
    ...rows.map((row) =>
      [row.application_id, row.company_name, row.contact_person, row.email, row.status, row.document_count, row.submitted_at]
        .map(escape)
        .join(','),
    ),
  ].join('\n')
}

export default function Submissions() {
  const toast = useToast()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [sort, setSort] = useState('submitted_at')
  const [order, setOrder] = useState('desc')
  const [page, setPage] = useState(1)
  const [showFilters, setShowFilters] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data: payload } = await api.get('/submissions', {
        params: {
          page,
          page_size: 20,
          status: status || undefined,
          search: query || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          sort,
          order,
        },
      })
      setData(payload)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [page, status, query, dateFrom, dateTo, sort, order])

  useEffect(() => {
    load()
  }, [load])

  const applySearch = (event) => {
    event.preventDefault()
    setPage(1)
    setQuery(search.trim())
  }

  const changeStatus = (key) => {
    setStatus(key)
    setPage(1)
  }

  const exportCsv = () => {
    if (!data?.items?.length) {
      toast.info('Nothing to export')
      return
    }
    const blob = new Blob([toCsv(data.items)], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `vendoraboard-applications-${new Date().toISOString().slice(0, 10)}.csv`
    link.click()
    URL.revokeObjectURL(url)
    toast.success('Exported current page to CSV')
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Applications</h2>
          <p className="text-sm text-slate-500">All vendor submissions and their automated decisions.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setShowFilters((value) => !value)} className="btn-secondary">
            <Filter className="h-4 w-4" /> Filters
          </button>
          <button onClick={exportCsv} className="btn-secondary">
            <Download className="h-4 w-4" /> Export CSV
          </button>
        </div>
      </div>

      <div className="card p-3">
        <Tabs tabs={STATUS_TABS} active={status} onChange={changeStatus} />
        <form onSubmit={applySearch} className="mt-3 flex flex-col gap-2 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              className="input pl-9"
              placeholder="Search application ID, company or email"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
          <button type="submit" className="btn-secondary">Search</button>
        </form>

        {showFilters && (
          <div className="mt-3 grid gap-3 border-t border-slate-200 pt-3 sm:grid-cols-2 lg:grid-cols-4">
            <label className="text-xs font-medium text-slate-600">
              From
              <input type="date" className="input mt-1" value={dateFrom} onChange={(event) => { setDateFrom(event.target.value); setPage(1) }} />
            </label>
            <label className="text-xs font-medium text-slate-600">
              To
              <input type="date" className="input mt-1" value={dateTo} onChange={(event) => { setDateTo(event.target.value); setPage(1) }} />
            </label>
            <label className="text-xs font-medium text-slate-600">
              Sort by
              <select className="input mt-1" value={sort} onChange={(event) => setSort(event.target.value)}>
                <option value="submitted_at">Submitted date</option>
                <option value="updated_at">Last updated</option>
                <option value="company_name">Company name</option>
                <option value="status">Status</option>
              </select>
            </label>
            <label className="text-xs font-medium text-slate-600">
              Direction
              <select className="input mt-1" value={order} onChange={(event) => setOrder(event.target.value)}>
                <option value="desc">Descending</option>
                <option value="asc">Ascending</option>
              </select>
            </label>
          </div>
        )}
      </div>

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !data ? (
        <PageLoader label="Loading applications…" />
      ) : !data?.items?.length ? (
        <div className="card">
          <EmptyState
            icon={FileSearch}
            title="No applications"
            description="Nothing matches the current filters."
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
                  <th className="table-th">Docs</th>
                  <th className="table-th">Version</th>
                  <th className="table-th">Submitted</th>
                  <th className="table-th">Updated</th>
                  <th className="table-th" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {data.items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="table-td">
                      <Link to={`/app/submissions/${item.id}`} className="font-mono text-sm font-semibold text-navy-700 hover:underline">
                        {item.application_id}
                      </Link>
                      <p className="max-w-xs truncate text-xs text-slate-500">{item.decision_summary || '—'}</p>
                    </td>
                    <td className="table-td">
                      <p className="font-medium text-slate-800">{item.company_name}</p>
                      <p className="text-xs text-slate-500">{item.email}</p>
                    </td>
                    <td className="table-td"><StatusBadge status={item.status} /></td>
                    <td className="table-td">{item.document_count}</td>
                    <td className="table-td">v{item.submission_version}</td>
                    <td className="table-td text-xs text-slate-500">{formatDate(item.submitted_at)}</td>
                    <td className="table-td text-xs text-slate-500">{relativeTime(item.updated_at)}</td>
                    <td className="table-td text-right">
                      <Link to={`/app/submissions/${item.id}`} className="inline-flex text-navy-600 hover:text-navy-900">
                        <ArrowUpRight className="h-4 w-4" />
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
