import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, Building2, Plus, Search, Users } from 'lucide-react'
import { EmptyState, ErrorState, PageLoader, Pagination, StatusBadge } from '../components/ui'
import api, { apiError } from '../lib/api'
import { formatDate } from '../lib/format'

export default function Vendors() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data: payload } = await api.get('/vendors', {
        params: { page, page_size: 20, search: query || undefined },
      })
      setData(payload)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [page, query])

  useEffect(() => {
    load()
  }, [load])

  const submitSearch = (event) => {
    event.preventDefault()
    setPage(1)
    setQuery(search.trim())
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Vendor directory</h2>
          <p className="text-sm text-slate-500">Every vendor that has registered on the platform.</p>
        </div>
        <Link to="/register" className="btn-primary" target="_blank" rel="noreferrer">
          <Plus className="h-4 w-4" /> Register vendor
        </Link>
      </div>

      <form onSubmit={submitSearch} className="card flex flex-col gap-2 p-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Search by company, contact or email"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>
        <button type="submit" className="btn-secondary">
          Search
        </button>
      </form>

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !data ? (
        <PageLoader label="Loading vendors…" />
      ) : !data?.items?.length ? (
        <div className="card">
          <EmptyState
            icon={Users}
            title="No vendors found"
            description={query ? 'No vendor matches that search.' : 'Vendors appear here after they register.'}
          />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">Company</th>
                  <th className="table-th">Contact</th>
                  <th className="table-th">Location</th>
                  <th className="table-th">Applications</th>
                  <th className="table-th">Latest status</th>
                  <th className="table-th">Registered</th>
                  <th className="table-th" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {data.items.map((vendor) => (
                  <tr key={vendor.id} className="hover:bg-slate-50">
                    <td className="table-td">
                      <Link to={`/app/vendors/${vendor.id}`} className="flex items-center gap-2.5">
                        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
                          <Building2 className="h-4 w-4" />
                        </span>
                        <span>
                          <span className="block font-semibold text-slate-900">{vendor.company_name}</span>
                          <span className="block text-xs text-slate-500">{vendor.trade_name || vendor.business_type}</span>
                        </span>
                      </Link>
                    </td>
                    <td className="table-td">
                      <p className="font-medium text-slate-800">{vendor.contact_person}</p>
                      <p className="text-xs text-slate-500">{vendor.email}</p>
                    </td>
                    <td className="table-td">
                      {vendor.city}, {vendor.state}
                      <p className="text-xs text-slate-500">{vendor.postal_code}</p>
                    </td>
                    <td className="table-td">
                      <span className="font-semibold text-slate-900">{vendor.submission_count}</span>
                      <p className="font-mono text-xs text-slate-500">{vendor.latest_application_id || '—'}</p>
                    </td>
                    <td className="table-td">
                      {vendor.latest_status ? <StatusBadge status={vendor.latest_status} /> : '—'}
                    </td>
                    <td className="table-td text-xs text-slate-500">{formatDate(vendor.created_at, false)}</td>
                    <td className="table-td text-right">
                      <Link to={`/app/vendors/${vendor.id}`} className="inline-flex text-navy-600 hover:text-navy-900">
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
