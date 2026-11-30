import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bell, Eye, Mail, RefreshCw, Send } from 'lucide-react'
import {
  Badge,
  EmptyState,
  ErrorState,
  Modal,
  PageLoader,
  Pagination,
  Spinner,
  Tabs,
} from '../components/ui'
import api, { apiError } from '../lib/api'
import { formatDate, titleCase } from '../lib/format'
import { useToast } from '../context/ToastContext'
import { useAuth } from '../context/AuthContext'

const STATUS_TABS = [
  { key: '', label: 'All' },
  { key: 'SENT', label: 'Sent' },
  { key: 'FAILED', label: 'Failed' },
  { key: 'QUEUED', label: 'Queued' },
]

export default function Notifications() {
  const toast = useToast()
  const { isAdmin } = useAuth()
  const [data, setData] = useState(null)
  const [templates, setTemplates] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [busy, setBusy] = useState('')
  const [preview, setPreview] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [listRes, templateRes] = await Promise.all([
        api.get('/notifications', { params: { page, page_size: 30, status: status || undefined } }),
        api.get('/notifications/templates'),
      ])
      setData(listRes.data)
      setTemplates(templateRes.data)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [page, status])

  useEffect(() => {
    load()
  }, [load])

  const retryFailed = async () => {
    setBusy('retry')
    try {
      const { data: result } = await api.post('/notifications/retry')
      toast.success(`${result.retried_and_delivered} failed notification(s) delivered`)
      await load()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy('')
    }
  }

  const previewEmail = async (id) => {
    try {
      const { data: payload } = await api.get(`/notifications/${id}/preview`)
      setPreview(payload)
    } catch (err) {
      toast.error(apiError(err))
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Email notifications</h2>
          <p className="text-sm text-slate-500">
            Every vendor email is recorded with its provider response, attempt count and error message.
          </p>
        </div>
        <div className="flex gap-2">
          {isAdmin && (
            <button onClick={retryFailed} className="btn-secondary" disabled={busy === 'retry'}>
              {busy === 'retry' ? <Spinner className="h-4 w-4" /> : <RefreshCw className="h-4 w-4" />} Retry failed
            </button>
          )}
          <Link to="/app/settings/notifications" className="btn-primary">
            <Send className="h-4 w-4" /> Settings & templates
          </Link>
        </div>
      </div>

      {templates && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="card p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Provider</p>
            <p className="mt-1 text-lg font-bold text-slate-900">{titleCase(templates.provider.email_provider)}</p>
            <p className="text-xs text-slate-500">
              {templates.provider.dev_mode ? 'Captured locally' : templates.provider.resend_configured ? 'Resend configured' : templates.provider.smtp_configured ? 'SMTP configured' : 'Not configured'}
            </p>
          </div>
          <div className="card p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">From address</p>
            <p className="mt-1 truncate text-sm font-semibold text-slate-900">{templates.provider.email_from}</p>
            <p className="text-xs text-slate-500">Support: {templates.provider.support_email}</p>
          </div>
          <div className="card p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Total sent</p>
            <p className="mt-1 text-lg font-bold text-slate-900">{data?.total ?? 0}</p>
            <p className="text-xs text-slate-500">matching current filter</p>
          </div>
          <div className="card p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Templates</p>
            <p className="mt-1 text-lg font-bold text-slate-900">{templates.items.length}</p>
            <p className="text-xs text-slate-500">editable in settings</p>
          </div>
        </div>
      )}

      <div className="card p-3">
        <Tabs
          tabs={STATUS_TABS}
          active={status}
          onChange={(key) => {
            setStatus(key)
            setPage(1)
          }}
        />
      </div>

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !data ? (
        <PageLoader label="Loading notification history…" />
      ) : !data?.items?.length ? (
        <div className="card">
          <EmptyState icon={Bell} title="No notifications" description="Emails appear here when the workflow dispatches them." />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">Status</th>
                  <th className="table-th">Type</th>
                  <th className="table-th">Recipient</th>
                  <th className="table-th">Subject</th>
                  <th className="table-th">Application</th>
                  <th className="table-th">Attempts</th>
                  <th className="table-th">Created</th>
                  <th className="table-th" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="table-td">
                      <Badge tone={item.delivery_status === 'SENT' ? 'success' : item.delivery_status === 'FAILED' ? 'danger' : 'warning'}>
                        {titleCase(item.delivery_status)}
                      </Badge>
                    </td>
                    <td className="table-td text-xs text-slate-600">{titleCase(item.notification_type)}</td>
                    <td className="table-td text-sm">{item.recipient_email}</td>
                    <td className="table-td max-w-xs">
                      <p className="truncate text-sm text-slate-700">{item.subject}</p>
                      {item.error_message && <p className="truncate text-xs text-red-600">{item.error_message}</p>}
                    </td>
                    <td className="table-td">
                      {item.application_id ? (
                        <Link to={`/app/submissions/${item.submission_id}/notifications`} className="font-mono text-xs font-semibold text-navy-700 hover:underline">
                          {item.application_id}
                        </Link>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="table-td">{item.attempts}</td>
                    <td className="table-td whitespace-nowrap text-xs text-slate-500">{formatDate(item.created_at)}</td>
                    <td className="table-td text-right">
                      <button onClick={() => previewEmail(item.id)} className="btn-secondary px-2.5 py-1.5 text-xs">
                        <Eye className="h-3.5 w-3.5" /> Preview
                      </button>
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

      <Modal
        open={Boolean(preview)}
        onClose={() => setPreview(null)}
        title={preview?.subject || 'Email preview'}
        description={preview ? `To ${preview.recipient_email} · ${titleCase(preview.delivery_status)}` : ''}
        size="lg"
        footer={<button className="btn-secondary" onClick={() => setPreview(null)}>Close</button>}
      >
        {preview && (
          <div className="space-y-3">
            <div className="flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
              <Mail className="h-3.5 w-3.5" /> Rendered HTML as delivered
            </div>
            <iframe title="Email preview" className="h-[50vh] w-full rounded-lg border border-slate-200" srcDoc={preview.html} sandbox="" />
          </div>
        )}
      </Modal>
    </div>
  )
}
