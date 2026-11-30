import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Lock, SlidersHorizontal } from 'lucide-react'
import { Badge, EmptyState, ErrorState, PageLoader } from '../components/ui'
import api, { apiError } from '../lib/api'
import { titleCase } from '../lib/format'
import { useToast } from '../context/ToastContext'
import { useAuth } from '../context/AuthContext'

const SEVERITIES = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']

export default function ValidationRules() {
  const toast = useToast()
  const { isAdmin } = useAuth()
  const [items, setItems] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get('/settings/validation-rules')
      setItems(data.items)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const grouped = useMemo(() => {
    const map = new Map()
    for (const item of items || []) {
      if (!map.has(item.category)) map.set(item.category, [])
      map.get(item.category).push(item)
    }
    return [...map.entries()].sort((a, b) => a[0].localeCompare(b[0]))
  }, [items])

  const update = async (rule, payload, message) => {
    setBusy(rule.rule_name)
    try {
      await api.put(`/settings/validation-rules/${rule.rule_name}`, payload)
      toast.success(message)
      await load()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-5">
      <Link to="/app/settings" className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-navy-700">
        <ArrowLeft className="h-4 w-4" /> Back to settings
      </Link>

      <div>
        <h2 className="text-lg font-bold text-slate-900">Validation rules</h2>
        <p className="text-sm text-slate-500">
          Deterministic checks applied to every submission. Toggling a rule changes future evaluations only — historic
          results remain in the audit trail.
        </p>
      </div>

      {!isAdmin && (
        <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm text-slate-600">
          <Lock className="h-4 w-4" /> Read-only — only administrators can change rule configuration.
        </div>
      )}

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !items ? (
        <PageLoader label="Loading rules…" />
      ) : !items?.length ? (
        <div className="card">
          <EmptyState icon={SlidersHorizontal} title="No rules configured" />
        </div>
      ) : (
        <div className="space-y-4">
          {grouped.map(([category, rules]) => (
            <div key={category} className="card overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-5 py-3">
                <h3 className="text-sm font-semibold text-slate-800">{titleCase(category)}</h3>
                <Badge tone="neutral">{rules.length} rule(s)</Badge>
              </div>
              <div className="divide-y divide-slate-100">
                {rules.map((rule) => (
                  <div key={rule.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-3.5">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-mono text-xs font-semibold text-slate-800">{rule.rule_name}</p>
                        <Badge
                          tone={
                            rule.severity === 'CRITICAL' ? 'danger' : rule.severity === 'HIGH' ? 'warning' : 'neutral'
                          }
                        >
                          {titleCase(rule.severity)}
                        </Badge>
                        <Badge tone={rule.is_enabled ? 'success' : 'neutral'}>
                          {rule.is_enabled ? 'Enabled' : 'Disabled'}
                        </Badge>
                      </div>
                      <p className="mt-1 text-sm text-slate-600">{rule.description}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <select
                        className="input w-32 py-1.5 text-xs"
                        value={rule.severity}
                        disabled={!isAdmin || busy === rule.rule_name}
                        onChange={(event) =>
                          update(rule, { severity: event.target.value }, `${rule.rule_name} severity updated`)
                        }
                      >
                        {SEVERITIES.map((severity) => (
                          <option key={severity} value={severity}>{titleCase(severity)}</option>
                        ))}
                      </select>
                      <button
                        className={rule.is_enabled ? 'btn-secondary px-3 py-1.5 text-xs' : 'btn-primary px-3 py-1.5 text-xs'}
                        disabled={!isAdmin || busy === rule.rule_name}
                        onClick={() =>
                          update(
                            rule,
                            { is_enabled: !rule.is_enabled },
                            `${rule.rule_name} ${rule.is_enabled ? 'disabled' : 'enabled'}`,
                          )
                        }
                      >
                        {rule.is_enabled ? 'Disable' : 'Enable'}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
