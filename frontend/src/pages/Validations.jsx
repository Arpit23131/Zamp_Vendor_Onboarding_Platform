import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Search, ShieldCheck, TrendingUp } from 'lucide-react'
import {
  Badge,
  EmptyState,
  ErrorState,
  PageLoader,
  Pagination,
  ResultBadge,
  Tabs,
} from '../components/ui'
import api, { apiError } from '../lib/api'
import { formatDate, titleCase } from '../lib/format'

const RESULT_TABS = [
  { key: '', label: 'All' },
  { key: 'FAIL', label: 'Failures' },
  { key: 'REVIEW_REQUIRED', label: 'Review' },
  { key: 'WARNING', label: 'Warnings' },
  { key: 'PASS', label: 'Passed' },
]

export default function Validations() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [result, setResult] = useState('')
  const [category, setCategory] = useState('')
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data: payload } = await api.get('/validations', {
        params: {
          page,
          page_size: 25,
          result: result || undefined,
          category: category || undefined,
          search: query || undefined,
        },
      })
      setData(payload)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [page, result, category, query])

  useEffect(() => {
    load()
  }, [load])

  const summary = data?.summary || {}

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold text-slate-900">Validation insights</h2>
        <p className="text-sm text-slate-500">
          Every rule outcome across all applications. Each row stores the expected value, the observed value and an explanation.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {[
          ['Passed', summary.PASS, 'text-emerald-700'],
          ['Failed', summary.FAIL, 'text-red-700'],
          ['Review required', summary.REVIEW_REQUIRED, 'text-indigo-700'],
          ['Warnings', summary.WARNING, 'text-amber-700'],
          ['Not applicable', summary.NOT_APPLICABLE, 'text-slate-600'],
        ].map(([label, value, tone]) => (
          <div key={label} className="card p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
            <p className={`mt-1 text-2xl font-bold ${tone}`}>{value ?? 0}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.6fr_1fr]">
        <div className="card p-3">
          <Tabs
            tabs={RESULT_TABS}
            active={result}
            onChange={(key) => {
              setResult(key)
              setPage(1)
            }}
          />
          <div className="mt-3 flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                className="input pl-9"
                placeholder="Search rule, explanation or company"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') {
                    setQuery(search.trim())
                    setPage(1)
                  }
                }}
              />
            </div>
            <select
              className="input sm:w-48"
              value={category}
              onChange={(event) => {
                setCategory(event.target.value)
                setPage(1)
              }}
            >
              <option value="">All categories</option>
              {(data?.categories || []).map((item) => (
                <option key={item} value={item}>{titleCase(item)}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="card p-4">
          <h3 className="section-title flex items-center gap-2">
            <TrendingUp className="h-4 w-4" /> Top failing rules
          </h3>
          <ul className="mt-3 space-y-2">
            {(data?.top_failures || []).map((item) => (
              <li key={`${item.rule_name}-${item.category}`} className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate font-mono text-[11px] text-slate-700">{item.rule_name}</p>
                  <p className="text-[11px] text-slate-500">{titleCase(item.category)}</p>
                </div>
                <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                  {item.count}
                </span>
              </li>
            ))}
            {!data?.top_failures?.length && <li className="text-sm text-slate-500">No failing rules recorded.</li>}
          </ul>
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !data ? (
        <PageLoader label="Loading validation history…" />
      ) : !data?.items?.length ? (
        <div className="card">
          <EmptyState icon={ShieldCheck} title="No validation results" description="Run processing on an application to populate rule outcomes." />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">Result</th>
                  <th className="table-th">Rule</th>
                  <th className="table-th">Application</th>
                  <th className="table-th">Explanation</th>
                  <th className="table-th">Severity</th>
                  <th className="table-th">Evaluated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="table-td"><ResultBadge result={item.result} /></td>
                    <td className="table-td">
                      <p className="font-mono text-[11px] text-slate-700">{item.rule_name}</p>
                      <p className="text-[11px] text-slate-500">{titleCase(item.validation_category)}</p>
                    </td>
                    <td className="table-td">
                      <Link to={`/app/submissions/${item.submission_id}/validation`} className="font-mono text-xs font-semibold text-navy-700 hover:underline">
                        {item.application_id}
                      </Link>
                      <p className="max-w-[160px] truncate text-xs text-slate-500">{item.company_name}</p>
                    </td>
                    <td className="table-td max-w-md">
                      <p className="text-sm text-slate-700">{item.explanation}</p>
                      {(item.expected_value || item.actual_value) && (
                        <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                          expected {item.expected_value ?? '—'} · actual {item.actual_value ?? '—'}
                        </p>
                      )}
                    </td>
                    <td className="table-td">
                      <Badge tone={item.severity === 'CRITICAL' ? 'danger' : item.severity === 'HIGH' ? 'warning' : 'neutral'}>
                        {titleCase(item.severity)}
                      </Badge>
                    </td>
                    <td className="table-td text-xs text-slate-500">{formatDate(item.created_at)}</td>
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
