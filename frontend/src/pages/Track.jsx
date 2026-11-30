import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Clock,
  FileWarning,
  RefreshCw,
  Search,
  Upload,
} from 'lucide-react'
import { EmptyState, Field, PageLoader, Spinner, StatusBadge } from '../components/ui'
import api, { apiError } from '../lib/api'
import { DOC_LABELS, formatDate, titleCase } from '../lib/format'
import { useToast } from '../context/ToastContext'

const UPLOADABLE = ['PAN', 'GST_CERTIFICATE', 'BANK_PROOF', 'REGISTRATION_FORM', 'OTHER']

export default function Track() {
  const { applicationId } = useParams()
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const toast = useToast()

  const [form, setForm] = useState({ application_id: applicationId || '', token: searchParams.get('token') || '' })
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [uploadingType, setUploadingType] = useState('')
  const [resubmitting, setResubmitting] = useState(false)
  const fileRefs = useRef({})

  const load = useCallback(
    async (id, token) => {
      setLoading(true)
      setError('')
      try {
        const { data: payload } = await api.get(`/submissions/track/${encodeURIComponent(id)}`, {
          params: { token },
        })
        setData(payload)
        sessionStorage.setItem(`va_track_${id}`, token)
      } catch (err) {
        setError(apiError(err))
        setData(null)
      } finally {
        setLoading(false)
      }
    },
    [],
  )

  useEffect(() => {
    if (applicationId) {
      const token = searchParams.get('token') || sessionStorage.getItem(`va_track_${applicationId}`)
      if (token) {
        setForm({ application_id: applicationId, token })
        load(applicationId, token)
      } else {
        setForm((current) => ({ ...current, application_id: applicationId }))
        setError('Paste the tracking token from your confirmation email to continue.')
      }
    }
  }, [applicationId, searchParams, load])

  const submit = async (event) => {
    event.preventDefault()
    if (!form.application_id.trim() || !form.token.trim()) {
      setError('Both the application ID and tracking token are required.')
      return
    }
    navigate(`/track/${form.application_id.trim()}?token=${encodeURIComponent(form.token.trim())}`, {
      replace: true,
    })
    await load(form.application_id.trim(), form.token.trim())
  }

  const uploadMissing = async (type, fileList) => {
    const file = fileList?.[0]
    if (!file || !data) return
    setUploadingType(type)
    try {
      const formData = new FormData()
      formData.append('document_type', type)
      formData.append('files', file)
      await api.post(`/submissions/${data.submission_id}/documents`, formData, {
        params: { token: form.token },
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      toast.success(`${DOC_LABELS[type] || type} uploaded`)
      await load(data.application_id, form.token)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setUploadingType('')
    }
  }

  const resubmit = async () => {
    setResubmitting(true)
    try {
      const { data: result } = await api.post(
        `/submissions/${data.submission_id}/submit`,
        {},
        { params: { token: form.token } },
      )
      toast.success(`Application reprocessed — status ${titleCase(result.status)}`)
      await load(data.application_id, form.token)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setResubmitting(false)
    }
  }

  if (loading && !data) return <PageLoader label="Fetching your application…" />

  if (!data) {
    return (
      <div className="mx-auto max-w-xl px-4 py-14 sm:px-6">
        <div className="card p-6 sm:p-8">
          <div className="mb-6 flex items-center gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
              <Search className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-lg font-bold text-slate-900">Track your application</h1>
              <p className="text-sm text-slate-500">Enter the details from your confirmation email.</p>
            </div>
          </div>

          {error && (
            <div className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              {error}
            </div>
          )}

          <form onSubmit={submit} className="space-y-4">
            <Field label="Application ID" required>
              <input
                className="input font-mono"
                value={form.application_id}
                onChange={(event) => setForm({ ...form, application_id: event.target.value })}
                placeholder="VA-2026-0001"
              />
            </Field>
            <Field label="Tracking token" required hint="Long token included in your status email link.">
              <input
                className="input font-mono text-xs"
                value={form.token}
                onChange={(event) => setForm({ ...form, token: event.target.value })}
                placeholder="Paste the token from your email"
              />
            </Field>
            <button type="submit" className="btn-primary w-full">
              View application <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-slate-500">
            Lost your link? Contact support and quote your application ID.
          </p>
        </div>
      </div>
    )
  }

  const canSupply = data.status === 'PENDING' && (data.missing_documents.length > 0 || data.information_requests.length > 0)

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <div className="card overflow-hidden">
        <div className="flex flex-col gap-4 border-b border-slate-200 px-5 py-5 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Application</p>
            <h1 className="mt-0.5 flex items-center gap-2 text-lg font-bold text-slate-900">
              <span className="font-mono">{data.application_id}</span>
              <StatusBadge status={data.status} />
            </h1>
            <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-600">
              <Building2 className="h-4 w-4" /> {data.company_name}
            </p>
          </div>
          <div className="flex gap-2">
            <button onClick={() => load(data.application_id, form.token)} className="btn-secondary" disabled={loading}>
              {loading ? <Spinner className="h-4 w-4" /> : <RefreshCw className="h-4 w-4" />} Refresh
            </button>
            <button
              onClick={() => {
                setData(null)
                setForm({ application_id: '', token: '' })
                navigate('/track')
              }}
              className="btn-ghost"
            >
              Exit
            </button>
          </div>
        </div>

        <div className="grid gap-6 px-5 py-5 lg:grid-cols-[1.2fr_1fr]">
          <div className="space-y-5">
            <section>
              <h2 className="section-title">Current status</h2>
              <p className="mt-2 rounded-lg bg-slate-50 px-4 py-3 text-sm leading-relaxed text-slate-700">
                {data.decision_summary || 'Verification is in progress.'}
              </p>
              <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
                <div>
                  <dt className="text-xs text-slate-500">Submitted</dt>
                  <dd className="mt-0.5 font-medium text-slate-800">{formatDate(data.submitted_at)}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Contact</dt>
                  <dd className="mt-0.5 font-medium text-slate-800">{data.contact_person || '—'}</dd>
                </div>
              </dl>
            </section>

            {data.missing_documents.length > 0 && (
              <section className="rounded-lg border border-amber-200 bg-amber-50 p-4">
                <p className="flex items-center gap-2 text-sm font-semibold text-amber-900">
                  <FileWarning className="h-4 w-4" /> Documents required
                </p>
                <ul className="mt-2 space-y-2">
                  {data.missing_documents.map((doc) => (
                    <li key={doc.type} className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-white/70 px-3 py-2">
                      <span className="text-sm font-medium text-amber-900">{doc.label}</span>
                      <label className="btn-secondary cursor-pointer px-2.5 py-1 text-xs">
                        {uploadingType === doc.type ? <Spinner className="h-3.5 w-3.5" /> : <Upload className="h-3.5 w-3.5" />}
                        Upload
                        <input
                          type="file"
                          className="hidden"
                          accept=".pdf,.jpg,.jpeg,.png"
                          onChange={(event) => uploadMissing(doc.type, event.target.files)}
                        />
                      </label>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {data.missing_fields.length > 0 && (
              <section className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3">
                <p className="text-sm font-semibold text-amber-900">Information required</p>
                <ul className="mt-1 list-inside list-disc text-sm text-amber-800">
                  {data.missing_fields.map((field) => (
                    <li key={field}>{field}</li>
                  ))}
                </ul>
              </section>
            )}

            {canSupply && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-navy-200 bg-navy-50 px-4 py-3">
                <p className="text-sm text-navy-900">
                  Uploaded everything requested? Re-run automated verification.
                </p>
                <button onClick={resubmit} className="btn-primary" disabled={resubmitting}>
                  {resubmitting ? <Spinner className="h-4 w-4" /> : <CheckCircle2 className="h-4 w-4" />}
                  Resubmit application
                </button>
              </div>
            )}

            <section>
              <h2 className="section-title">Documents</h2>
              <ul className="mt-2 divide-y divide-slate-100 rounded-lg border border-slate-200">
                {data.documents.length === 0 && (
                  <li className="px-4 py-6 text-center text-sm text-slate-500">No documents uploaded yet.</li>
                )}
                {data.documents.map((doc) => (
                  <li key={doc.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-800">{doc.type_label}</p>
                      <p className="truncate text-xs text-slate-500">{doc.original_filename}</p>
                    </div>
                    <span className="shrink-0 text-xs text-slate-500">
                      {doc.processing_status === 'COMPLETED' ? 'Verified' : titleCase(doc.processing_status)}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          </div>

          <div className="space-y-5">
            <section>
              <h2 className="section-title flex items-center gap-2">
                <Clock className="h-4 w-4" /> Activity timeline
              </h2>
              <ol className="mt-3 space-y-3 border-l border-slate-200 pl-4">
                {data.timeline.length === 0 && <li className="text-sm text-slate-500">No activity yet.</li>}
                {data.timeline.map((event, index) => (
                  <li key={`${event.event_type}-${index}`} className="relative">
                    <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-navy-500 ring-2 ring-white" />
                    <p className="text-sm text-slate-800">{event.description}</p>
                    <p className="text-xs text-slate-500">{formatDate(event.created_at)}</p>
                  </li>
                ))}
              </ol>
            </section>

            {data.information_requests.length > 0 && (
              <section>
                <h2 className="section-title">Information requests</h2>
                <ul className="mt-2 space-y-2">
                  {data.information_requests.map((request) => (
                    <li key={request.id} className="rounded-lg border border-slate-200 px-3 py-2.5">
                      <p className="text-sm text-slate-700">{request.message}</p>
                      <p className="mt-1 text-xs text-slate-500">
                        {formatDate(request.created_at)} · {titleCase(request.status)}
                      </p>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            <section className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Sensitive identifiers</p>
              <dl className="mt-2 space-y-1.5 text-sm">
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-500">PAN</dt>
                  <dd className="font-mono text-slate-800">{data.vendor_view.pan_number}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-500">GSTIN</dt>
                  <dd className="font-mono text-slate-800">{data.vendor_view.gstin}</dd>
                </div>
                <div className="flex justify-between gap-3">
                  <dt className="text-slate-500">Account</dt>
                  <dd className="font-mono text-slate-800">{data.vendor_view.bank_account_number}</dd>
                </div>
              </dl>
              <p className="mt-2 text-[11px] text-slate-500">Values are masked in every view, including this one.</p>
            </section>
          </div>
        </div>
      </div>

      <div className="mt-4 text-center">
        <Link to="/" className="text-sm text-slate-500 hover:text-navy-700">
          Back to home
        </Link>
      </div>
    </div>
  )
}
