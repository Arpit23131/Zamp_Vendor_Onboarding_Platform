import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowLeft,
  Bell,
  CheckCircle2,
  ClipboardList,
  Download,
  FileText,
  History,
  MessageSquare,
  RefreshCw,
  ScanText,
  Send,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
  Wrench,
  XCircle,
} from 'lucide-react'
import {
  Badge,
  EmptyState,
  ErrorState,
  Field,
  Modal,
  PageLoader,
  ResultBadge,
  Spinner,
  StatusBadge,
  Tabs,
} from '../components/ui'
import api, { apiError } from '../lib/api'
import { DOC_LABELS, formatBytes, formatDate, titleCase } from '../lib/format'
import { useToast } from '../context/ToastContext'

const DOC_TYPES = ['PAN', 'GST_CERTIFICATE', 'BANK_PROOF', 'REGISTRATION_FORM', 'OTHER']
const NOTIFICATION_TYPES = [
  ['APPLICATION_SUBMITTED', 'Submission received'],
  ['APPLICATION_APPROVED', 'Approved'],
  ['ADDITIONAL_INFORMATION_REQUIRED', 'Additional information required'],
  ['APPLICATION_REJECTED', 'Rejected'],
  ['APPLICATION_REQUIRES_REVIEW', 'Under review'],
  ['ADDITIONAL_INFORMATION_RECEIVED', 'Information received'],
  ['APPLICATION_REPROCESSED', 'Reprocessed'],
]

function Section({ title, description, children, action }) {
  return (
    <div className="card">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 px-5 py-3.5">
        <div>
          <h3 className="section-title">{title}</h3>
          {description && <p className="mt-0.5 text-xs text-slate-500">{description}</p>}
        </div>
        {action}
      </div>
      <div className="p-5">{children}</div>
    </div>
  )
}

export default function SubmissionDetail() {
  const { submissionId, tab = 'overview' } = useParams()
  const navigate = useNavigate()
  const toast = useToast()

  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [actionModal, setActionModal] = useState(null)
  const [reason, setReason] = useState('')
  const [override, setOverride] = useState(false)
  const [requestDocs, setRequestDocs] = useState([])
  const [requestFields, setRequestFields] = useState('')
  const [comment, setComment] = useState('')
  const [internal, setInternal] = useState(true)
  const [fieldModal, setFieldModal] = useState(null)
  const [fieldValue, setFieldValue] = useState('')
  const [fieldReason, setFieldReason] = useState('')
  const [notificationType, setNotificationType] = useState(NOTIFICATION_TYPES[0][0])
  const [notificationMessage, setNotificationMessage] = useState('')
  const [preview, setPreview] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get(`/submissions/${submissionId}`)
      setDetail(data)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [submissionId])

  useEffect(() => {
    load()
  }, [load])

  const submission = detail?.submission
  const current = detail?.current_decision

  const counts = useMemo(() => {
    const validations = detail?.validations || []
    return {
      fail: validations.filter((v) => v.result === 'FAIL').length,
      review: validations.filter((v) => v.result === 'REVIEW_REQUIRED').length,
      warn: validations.filter((v) => v.result === 'WARNING').length,
      pass: validations.filter((v) => v.result === 'PASS').length,
    }
  }, [detail])

  const setTab = (key) => navigate(`/app/submissions/${submissionId}/${key}`, { replace: true })

  const run = async (key, fn, successMessage) => {
    setBusy(key)
    try {
      await fn()
      if (successMessage) toast.success(successMessage)
      await load()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy('')
    }
  }

  const reprocess = () =>
    run('process', () => api.post(`/submissions/${submissionId}/process`), 'Workflow re-ran on the latest documents')

  const submitAction = async () => {
    if (actionModal === 'request') {
      if (reason.trim().length < 5) {
        toast.error('Describe what you need from the vendor')
        return
      }
      await run(
        'action',
        () =>
          api.post(`/submissions/${submissionId}/request-information`, {
            message: reason.trim(),
            documents: requestDocs,
            fields: requestFields
              .split(',')
              .map((value) => value.trim())
              .filter(Boolean),
          }),
        'Information request sent to the vendor',
      )
    } else {
      if (reason.trim().length < 5) {
        toast.error('A justification of at least 5 characters is required')
        return
      }
      await run(
        'action',
        () =>
          api.post(`/submissions/${submissionId}/${actionModal}`, {
            reason: reason.trim(),
            override,
          }),
        actionModal === 'approve' ? 'Application approved' : 'Application rejected',
      )
    }
    setActionModal(null)
    setReason('')
    setOverride(false)
    setRequestDocs([])
    setRequestFields('')
  }

  const addComment = async (event) => {
    event.preventDefault()
    if (!comment.trim()) return
    await run('comment', async () => {
      await api.post(`/submissions/${submissionId}/review`, {
        comment: comment.trim(),
        is_internal: internal,
      })
      setComment('')
    }, 'Comment added')
  }

  const correctField = async () => {
    if (!fieldModal) return
    await run('field', async () => {
      await api.put(
        `/extracted-fields/${fieldModal.id}/correct`,
        { corrected_value: fieldValue, reason: fieldReason || null },
        { params: { rerun: true } },
      )
      setFieldModal(null)
      setFieldValue('')
      setFieldReason('')
    }, 'Field corrected and workflow re-ran')
  }

  const sendNotification = async () => {
    await run(
      'notify',
      () =>
        api.post(`/submissions/${submissionId}/send-notification`, {
          notification_type: notificationType,
          message: notificationMessage || null,
        }),
      'Notification queued',
    )
    setNotificationMessage('')
  }

  const downloadDocument = async (document) => {
    try {
      const response = await api.get(`/documents/${document.id}/file`, { responseType: 'blob' })
      const url = URL.createObjectURL(response.data)
      window.open(url, '_blank', 'noopener')
      setTimeout(() => URL.revokeObjectURL(url), 60000)
    } catch (err) {
      toast.error(apiError(err))
    }
  }

  const previewNotification = async (id) => {
    try {
      const { data } = await api.get(`/notifications/${id}/preview`)
      setPreview(data)
    } catch (err) {
      toast.error(apiError(err))
    }
  }

  if (loading && !detail) return <PageLoader label="Loading application…" />
  if (error) return <ErrorState message={error} onRetry={load} />
  if (!detail) return null

  const locked = ['APPROVED', 'REJECTED'].includes(submission.status)

  const tabs = [
    { key: 'overview', label: 'Overview', icon: ClipboardList },
    { key: 'documents', label: 'Documents', icon: FileText, count: detail.documents.length },
    { key: 'validation', label: 'Validation', icon: ShieldCheck, count: counts.fail + counts.review },
    { key: 'decision', label: 'Decision', icon: CheckCircle2 },
    { key: 'comments', label: 'Comments', icon: MessageSquare, count: detail.comments.length },
    { key: 'audit', label: 'Audit', icon: History },
    { key: 'notifications', label: 'Emails', icon: Bell, count: detail.notifications.length },
  ]

  return (
    <div className="space-y-5">
      <button onClick={() => navigate('/app/submissions')} className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-navy-700">
        <ArrowLeft className="h-4 w-4" /> Back to applications
      </button>

      <div className="card p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-mono text-lg font-bold text-slate-900">{submission.application_id}</h2>
              <StatusBadge status={submission.status} />
              <Badge tone="neutral">v{submission.submission_version}</Badge>
              {current?.decision_source === 'MANUAL' && <Badge tone="info">Manual decision</Badge>}
            </div>
            <p className="mt-1 text-sm font-medium text-slate-700">{submission.company_name}</p>
            <p className="text-xs text-slate-500">
              {submission.email} · submitted {formatDate(submission.submitted_at)}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={reprocess} className="btn-secondary" disabled={busy === 'process'}>
              {busy === 'process' ? <Spinner className="h-4 w-4" /> : <RefreshCw className="h-4 w-4" />} Reprocess
            </button>
            <button
              onClick={() => setActionModal('request')}
              className="btn-secondary"
              disabled={locked}
            >
              <Send className="h-4 w-4" /> Request info
            </button>
            <button onClick={() => setActionModal('reject')} className="btn-danger" disabled={locked}>
              <ThumbsDown className="h-4 w-4" /> Reject
            </button>
            <button onClick={() => setActionModal('approve')} className="btn-success" disabled={locked}>
              <ThumbsUp className="h-4 w-4" /> Approve
            </button>
          </div>
        </div>

        {submission.decision_summary && (
          <p className="mt-4 rounded-lg bg-slate-50 px-4 py-2.5 text-sm text-slate-700">{submission.decision_summary}</p>
        )}
      </div>

      <div className="card px-3 pt-1">
        <Tabs tabs={tabs} active={tab} onChange={setTab} />
      </div>

      {tab === 'overview' && (
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <Section title="Automated decision" description="Derived from stored validation evidence">
              {current ? (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <StatusBadge status={current.new_status} />
                    <span className="text-xs text-slate-500">
                      {current.decision_source === 'MANUAL'
                        ? `Decided by ${current.decided_by_name || 'a reviewer'}`
                        : 'Automated decision engine'}
                      {' · '}
                      {formatDate(current.created_at)}
                    </span>
                  </div>
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Reasons</p>
                    <ul className="mt-1.5 space-y-1.5">
                      {(current.decision_reason || []).map((item, index) => (
                        <li key={index} className="flex gap-2 text-sm text-slate-700">
                          <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-navy-500" />
                          {item}
                        </li>
                      ))}
                      {!current.decision_reason?.length && <li className="text-sm text-slate-500">No reasons recorded.</li>}
                    </ul>
                  </div>
                  {current.next_action && (
                    <div className="rounded-lg border border-navy-100 bg-navy-50 px-3.5 py-2.5 text-sm text-navy-900">
                      <span className="font-semibold">Next action: </span>
                      {current.next_action}
                    </div>
                  )}
                </div>
              ) : (
                <EmptyState title="No decision yet" description="Run processing to generate a decision." />
              )}
            </Section>

            <Section title="Missing information" description="What is blocking a final decision">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Documents</p>
                  {submission.missing_documents?.length ? (
                    <ul className="mt-1.5 space-y-1">
                      {submission.missing_documents.map((type) => (
                        <li key={type} className="flex items-center gap-2 text-sm text-amber-800">
                          <AlertTriangle className="h-3.5 w-3.5" /> {DOC_LABELS[type] || type}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-1.5 text-sm text-emerald-700">All mandatory documents present</p>
                  )}
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Fields</p>
                  {submission.missing_fields?.length ? (
                    <ul className="mt-1.5 space-y-1">
                      {submission.missing_fields.map((field) => (
                        <li key={field} className="flex items-center gap-2 text-sm text-amber-800">
                          <AlertTriangle className="h-3.5 w-3.5" /> {field}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-1.5 text-sm text-emerald-700">All required fields captured</p>
                  )}
                </div>
              </div>
            </Section>

            <Section title="Vendor details">
              <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
                {[
                  ['Company', detail.vendor.company_name],
                  ['Trade name', detail.vendor.trade_name || '—'],
                  ['Business type', detail.vendor.business_type],
                  ['Contact person', `${detail.vendor.contact_person} (${detail.vendor.designation})`],
                  ['Email', detail.vendor.email],
                  ['Phone', detail.vendor.phone],
                  ['PAN', detail.vendor.pan_number],
                  ['GSTIN', detail.vendor.gstin || 'Not registered'],
                  ['Bank', detail.vendor.bank_name],
                  ['Account holder', detail.vendor.account_holder_name],
                  ['Account number', detail.vendor.bank_account_number],
                  ['IFSC', detail.vendor.ifsc_code],
                  ['Registered address', detail.vendor.registered_address],
                  ['Location', `${detail.vendor.city}, ${detail.vendor.state} ${detail.vendor.postal_code}`],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt className="text-xs text-slate-500">{label}</dt>
                    <dd className="mt-0.5 font-medium text-slate-800">{value}</dd>
                  </div>
                ))}
              </dl>
            </Section>
          </div>

          <div className="space-y-4">
            <Section title="Validation summary">
              <div className="grid grid-cols-2 gap-2">
                {[
                  ['Passed', counts.pass, 'success'],
                  ['Review', counts.review, 'review'],
                  ['Failed', counts.fail, 'danger'],
                  ['Warnings', counts.warn, 'warning'],
                ].map(([label, value, tone]) => (
                  <div key={label} className="rounded-lg border border-slate-200 px-3 py-2.5">
                    <p className="text-xs text-slate-500">{label}</p>
                    <p className="mt-0.5 text-xl font-bold text-slate-900">{value}</p>
                    <Badge tone={tone}>{label}</Badge>
                  </div>
                ))}
              </div>
            </Section>

            <Section title="Information requests" description="Sent to the vendor">
              {detail.information_requests.length ? (
                <ul className="space-y-3">
                  {detail.information_requests.map((request) => (
                    <li key={request.id} className="rounded-lg border border-slate-200 p-3">
                      <p className="text-sm text-slate-700">{request.message}</p>
                      {request.requested_documents.length > 0 && (
                        <p className="mt-1 text-xs text-slate-500">
                          Documents: {request.requested_documents.map((d) => DOC_LABELS[d] || d).join(', ')}
                        </p>
                      )}
                      <p className="mt-1 text-xs text-slate-500">
                        {formatDate(request.created_at)} · {titleCase(request.status)}
                      </p>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-500">No information requests raised.</p>
              )}
            </Section>
          </div>
        </div>
      )}

      {tab === 'documents' && (
        <div className="space-y-4">
          {detail.documents.map((document) => (
            <div key={document.id} className="card">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 px-5 py-3.5">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-slate-900">{document.type_label}</h3>
                    <Badge
                      tone={
                        document.processing_status === 'COMPLETED'
                          ? 'success'
                          : document.processing_status === 'UNREADABLE'
                            ? 'danger'
                            : 'warning'
                      }
                    >
                      {titleCase(document.processing_status)}
                    </Badge>
                    {document.detected_type && document.detected_type !== document.document_type && (
                      <Badge tone="info">Detected: {DOC_LABELS[document.detected_type] || document.detected_type}</Badge>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    {document.original_filename} · {formatBytes(document.file_size)} ·{' '}
                    {document.extraction_method ? titleCase(document.extraction_method) : 'Not processed'} ·{' '}
                    {document.page_count || 0} page(s)
                  </p>
                </div>
                <button onClick={() => downloadDocument(document)} className="btn-secondary">
                  <Download className="h-4 w-4" /> Open file
                </button>
              </div>

              {document.extraction_error && (
                <div className="mx-5 mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
                  <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  {document.extraction_error}
                </div>
              )}

              <div className="p-5">
                {document.extracted_fields.length ? (
                  <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-slate-200">
                      <thead>
                        <tr>
                          <th className="table-th">Field</th>
                          <th className="table-th">Value</th>
                          <th className="table-th">Confidence</th>
                          <th className="table-th">Method</th>
                          <th className="table-th" />
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {document.extracted_fields.map((field) => (
                          <tr key={field.id}>
                            <td className="table-td font-medium text-slate-800">{field.field_label}</td>
                            <td className="table-td">
                              <span className="font-mono text-xs">{field.value ?? '—'}</span>
                              {field.is_manually_corrected && (
                                <Badge tone="info" className="ml-2">Corrected</Badge>
                              )}
                              {field.original_value && field.original_value !== field.value && (
                                <p className="text-[11px] text-slate-400">Original: {field.original_value}</p>
                              )}
                            </td>
                            <td className="table-td">
                              <div className="flex items-center gap-2">
                                <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-100">
                                  <div
                                    className={`h-full rounded-full ${
                                      field.confidence_score >= 0.85
                                        ? 'bg-emerald-500'
                                        : field.confidence_score >= 0.6
                                          ? 'bg-amber-500'
                                          : 'bg-red-500'
                                    }`}
                                    style={{ width: `${Math.round(field.confidence_score * 100)}%` }}
                                  />
                                </div>
                                <span className="text-xs text-slate-500">{Math.round(field.confidence_score * 100)}%</span>
                              </div>
                            </td>
                            <td className="table-td text-xs text-slate-500">{titleCase(field.extraction_method)}</td>
                            <td className="table-td text-right">
                              <button
                                onClick={() => {
                                  setFieldModal(field)
                                  setFieldValue(field.value || '')
                                  setFieldReason('')
                                }}
                                className="inline-flex items-center gap-1 text-xs font-semibold text-navy-600 hover:text-navy-900"
                              >
                                <Wrench className="h-3.5 w-3.5" /> Correct
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="text-sm text-slate-500">No structured fields were extracted from this document.</p>
                )}
              </div>
            </div>
          ))}

          {!detail.documents.length && (
            <div className="card">
              <EmptyState icon={FileText} title="No documents" description="This application has no current documents." />
            </div>
          )}

          <Section title="Upload replacement" description="Replacing a document supersedes the previous version">
            <UploadReplacement submissionId={submissionId} onDone={load} />
          </Section>
        </div>
      )}

      {tab === 'validation' && (
        <div className="space-y-4">
          {detail.validations.map((validation) => (
            <div key={validation.id} className="card p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <ResultBadge result={validation.result} />
                    <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      {titleCase(validation.validation_category)}
                    </span>
                    <Badge tone={validation.severity === 'CRITICAL' ? 'danger' : validation.severity === 'HIGH' ? 'warning' : 'neutral'}>
                      {titleCase(validation.severity)}
                    </Badge>
                  </div>
                  <p className="mt-2 font-mono text-xs text-slate-500">{validation.rule_name}</p>
                  <p className="mt-1 text-sm text-slate-800">{validation.explanation}</p>
                  {(validation.expected_value || validation.actual_value) && (
                    <div className="mt-2 flex flex-wrap gap-4 text-xs">
                      <span className="text-slate-500">
                        Expected: <span className="font-mono text-slate-800">{validation.expected_value ?? '—'}</span>
                      </span>
                      <span className="text-slate-500">
                        Actual: <span className="font-mono text-slate-800">{validation.actual_value ?? '—'}</span>
                      </span>
                    </div>
                  )}
                  {validation.recommended_action && (
                    <p className="mt-2 rounded-md bg-slate-50 px-3 py-1.5 text-xs text-slate-600">
                      Recommended: {validation.recommended_action}
                    </p>
                  )}
                </div>
              </div>
            </div>
          ))}
          {!detail.validations.length && (
            <div className="card">
              <EmptyState icon={ScanText} title="No validations yet" description="Run processing to evaluate the rules." />
            </div>
          )}
        </div>
      )}

      {tab === 'decision' && (
        <div className="space-y-4">
          {detail.decisions.map((decision, index) => (
            <div key={decision.id} className="card p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <StatusBadge status={decision.new_status} />
                  <span className="text-xs text-slate-500">
                    {decision.previous_status ? `${titleCase(decision.previous_status)} → ` : ''}
                    {titleCase(decision.new_status)}
                  </span>
                  {index === 0 && <Badge tone="info">Current</Badge>}
                </div>
                <p className="text-xs text-slate-500">
                  {decision.decision_source === 'MANUAL'
                    ? `Manual · ${decision.decided_by_name || 'reviewer'}`
                    : 'Automated'}{' '}
                  · {formatDate(decision.created_at)}
                </p>
              </div>

              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Reasons</p>
                  <ul className="mt-1 space-y-1 text-sm text-slate-700">
                    {(decision.decision_reason || []).map((item, i) => (
                      <li key={i} className="flex gap-2"><span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-slate-400" />{item}</li>
                    ))}
                    {!decision.decision_reason?.length && <li className="text-slate-500">None</li>}
                  </ul>
                </div>
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Failed checks</p>
                  <ul className="mt-1 space-y-1 text-sm text-slate-700">
                    {(decision.failed_checks || []).map((item, i) => (
                      <li key={i} className="font-mono text-xs">{item}</li>
                    ))}
                    {!decision.failed_checks?.length && <li className="text-slate-500">None</li>}
                  </ul>
                </div>
              </div>

              {decision.duplicate_matches?.length > 0 && (
                <div className="mt-4 rounded-lg border border-indigo-200 bg-indigo-50 px-3.5 py-2.5">
                  <p className="text-xs font-semibold uppercase tracking-wide text-indigo-700">Duplicate matches</p>
                  <ul className="mt-1 space-y-1 text-sm text-indigo-900">
                    {decision.duplicate_matches.map((match, i) => (
                      <li key={i}>
                        {typeof match === 'string'
                          ? match
                          : `${match.company_name || match.existing_company || 'Existing vendor'} — ${match.match_reason || match.reason || ''}`}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ))}
          {!detail.decisions.length && (
            <div className="card">
              <EmptyState icon={CheckCircle2} title="No decisions" description="This application has not been decided yet." />
            </div>
          )}
        </div>
      )}

      {tab === 'comments' && (
        <div className="space-y-4">
          <Section title="Add a review comment" description="Internal comments are never shown to the vendor">
            <form onSubmit={addComment} className="space-y-3">
              <textarea
                className="input"
                rows={3}
                placeholder="Document your verification steps…"
                value={comment}
                onChange={(event) => setComment(event.target.value)}
              />
              <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="flex items-center gap-2 text-sm text-slate-600">
                  <input type="checkbox" checked={internal} onChange={(event) => setInternal(event.target.checked)} className="h-4 w-4 rounded border-slate-300" />
                  Internal only
                </label>
                <button type="submit" className="btn-primary" disabled={busy === 'comment' || !comment.trim()}>
                  {busy === 'comment' ? <Spinner className="h-4 w-4" /> : <MessageSquare className="h-4 w-4" />}
                  Add comment
                </button>
              </div>
            </form>
          </Section>

          <div className="card divide-y divide-slate-100">
            {detail.comments.map((item) => (
              <div key={item.id} className="px-5 py-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-slate-800">{item.reviewer_name || 'System'}</span>
                  <Badge tone={item.is_internal ? 'neutral' : 'info'}>
                    {item.is_internal ? 'Internal' : 'Vendor visible'}
                  </Badge>
                  <Badge tone="neutral">{titleCase(item.comment_type)}</Badge>
                  <span className="text-xs text-slate-500">{formatDate(item.created_at)}</span>
                </div>
                <p className="mt-1.5 whitespace-pre-wrap text-sm text-slate-700">{item.comment}</p>
              </div>
            ))}
            {!detail.comments.length && <EmptyState icon={MessageSquare} title="No comments" description="Review notes will appear here." />}
          </div>
        </div>
      )}

      {tab === 'audit' && (
        <div className="card divide-y divide-slate-100">
          {detail.audit_logs.map((log) => (
            <div key={log.id} className="flex gap-3 px-5 py-3.5">
              <span className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-500">
                <History className="h-3.5 w-3.5" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="neutral">{titleCase(log.event_type)}</Badge>
                  <span className="text-xs text-slate-500">
                    {log.actor_label || log.actor_type} · {formatDate(log.created_at)}
                  </span>
                </div>
                <p className="mt-1 text-sm text-slate-700">{log.description}</p>
                {(log.old_value || log.new_value) && (
                  <p className="mt-0.5 font-mono text-xs text-slate-500">
                    {log.old_value ?? '—'} → {log.new_value ?? '—'}
                  </p>
                )}
              </div>
            </div>
          ))}
          {!detail.audit_logs.length && <EmptyState icon={History} title="No audit events" />}
        </div>
      )}

      {tab === 'notifications' && (
        <div className="space-y-4">
          <Section title="Send a notification" description="Delivered through the configured email provider">
            <div className="grid gap-3 sm:grid-cols-[220px_1fr_auto]">
              <select className="input" value={notificationType} onChange={(event) => setNotificationType(event.target.value)}>
                {NOTIFICATION_TYPES.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
              <input
                className="input"
                placeholder="Optional message appended to the email"
                value={notificationMessage}
                onChange={(event) => setNotificationMessage(event.target.value)}
              />
              <button onClick={sendNotification} className="btn-primary" disabled={busy === 'notify'}>
                {busy === 'notify' ? <Spinner className="h-4 w-4" /> : <Send className="h-4 w-4" />} Send
              </button>
            </div>
          </Section>

          <div className="card divide-y divide-slate-100">
            {detail.notifications.map((item) => (
              <div key={item.id} className="flex flex-wrap items-start justify-between gap-3 px-5 py-3.5">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={item.delivery_status === 'SENT' ? 'success' : item.delivery_status === 'FAILED' ? 'danger' : 'warning'}>
                      {titleCase(item.delivery_status)}
                    </Badge>
                    <span className="text-sm font-medium text-slate-800">{titleCase(item.notification_type)}</span>
                    <span className="text-xs text-slate-500">{item.provider}</span>
                  </div>
                  <p className="mt-1 truncate text-sm text-slate-700">{item.subject}</p>
                  <p className="text-xs text-slate-500">
                    To {item.recipient_email} · {formatDate(item.created_at)} · attempt {item.attempts}
                  </p>
                  {item.error_message && <p className="mt-1 text-xs text-red-600">{item.error_message}</p>}
                </div>
                <button onClick={() => previewNotification(item.id)} className="btn-secondary shrink-0 px-3 py-1.5 text-xs">
                  Preview
                </button>
              </div>
            ))}
            {!detail.notifications.length && <EmptyState icon={Bell} title="No emails" description="Notifications appear here after dispatch." />}
          </div>
        </div>
      )}

      {/* Action modal */}
      <Modal
        open={Boolean(actionModal)}
        onClose={() => setActionModal(null)}
        title={
          actionModal === 'approve'
            ? 'Approve application'
            : actionModal === 'reject'
              ? 'Reject application'
              : 'Request additional information'
        }
        description={
          actionModal === 'request'
            ? 'The vendor receives an email with a secure link to supply the missing items.'
            : 'A written justification is mandatory and stored in the audit trail.'
        }
        footer={
          <>
            <button className="btn-secondary" onClick={() => setActionModal(null)} disabled={busy === 'action'}>
              Cancel
            </button>
            <button
              className={actionModal === 'reject' ? 'btn-danger' : actionModal === 'request' ? 'btn-primary' : 'btn-success'}
              onClick={submitAction}
              disabled={busy === 'action'}
            >
              {busy === 'action' ? <Spinner className="h-4 w-4" /> : null}
              {actionModal === 'approve' ? 'Approve' : actionModal === 'reject' ? 'Reject' : 'Send request'}
            </button>
          </>
        }
      >
        <div className="space-y-4">
          {actionModal === 'request' && (
            <>
              <Field label="Documents required">
                <div className="grid gap-1.5 sm:grid-cols-2">
                  {DOC_TYPES.map((type) => (
                    <label key={type} className="flex items-center gap-2 text-sm text-slate-700">
                      <input
                        type="checkbox"
                        className="h-4 w-4 rounded border-slate-300"
                        checked={requestDocs.includes(type)}
                        onChange={(event) =>
                          setRequestDocs((current) =>
                            event.target.checked ? [...current, type] : current.filter((item) => item !== type),
                          )
                        }
                      />
                      {DOC_LABELS[type]}
                    </label>
                  ))}
                </div>
              </Field>
              <Field label="Fields to clarify" hint="Comma separated, e.g. Bank Account Number">
                <input className="input" value={requestFields} onChange={(event) => setRequestFields(event.target.value)} />
              </Field>
            </>
          )}

          <Field label={actionModal === 'request' ? 'Message to vendor' : 'Justification'} required>
            <textarea
              className="input"
              rows={4}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              placeholder={
                actionModal === 'request'
                  ? 'Please upload a cancelled cheque for the current account.'
                  : 'Explain the evidence you reviewed and why this decision is correct.'
              }
            />
          </Field>

          {actionModal !== 'request' && counts.fail + counts.review > 0 && (
            <label className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm text-amber-900">
              <input type="checkbox" className="mt-0.5 h-4 w-4 rounded border-amber-400" checked={override} onChange={(event) => setOverride(event.target.checked)} />
              <span>
                Override unresolved critical/high validation issues
                <span className="mt-0.5 block text-xs text-amber-800">
                  {counts.fail} failure(s) and {counts.review} review flag(s) remain open. This override is audited.
                </span>
              </span>
            </label>
          )}
        </div>
      </Modal>

      {/* Field correction modal */}
      <Modal
        open={Boolean(fieldModal)}
        onClose={() => setFieldModal(null)}
        title={`Correct ${fieldModal?.field_label || 'field'}`}
        description="Corrections are encrypted where sensitive and trigger a workflow re-run."
        footer={
          <>
            <button className="btn-secondary" onClick={() => setFieldModal(null)} disabled={busy === 'field'}>
              Cancel
            </button>
            <button className="btn-primary" onClick={correctField} disabled={busy === 'field'}>
              {busy === 'field' ? <Spinner className="h-4 w-4" /> : <Wrench className="h-4 w-4" />} Apply correction
            </button>
          </>
        }
      >
        <div className="space-y-4">
          <Field label="Current value">
            <input className="input bg-slate-50 font-mono text-xs" readOnly value={fieldModal?.value || ''} />
          </Field>
          <Field label="Corrected value" required>
            <input className="input font-mono" value={fieldValue} onChange={(event) => setFieldValue(event.target.value)} />
          </Field>
          <Field label="Reason" hint="Recorded in the audit log">
            <input className="input" value={fieldReason} onChange={(event) => setFieldReason(event.target.value)} placeholder="OCR dropped a character" />
          </Field>
        </div>
      </Modal>

      {/* Email preview modal */}
      <Modal
        open={Boolean(preview)}
        onClose={() => setPreview(null)}
        title={preview?.subject || 'Email preview'}
        description={preview ? `To ${preview.recipient_email} · ${titleCase(preview.delivery_status)}` : ''}
        size="lg"
        footer={<button className="btn-secondary" onClick={() => setPreview(null)}>Close</button>}
      >
        {preview && (
          <iframe
            title="Email preview"
            className="h-[50vh] w-full rounded-lg border border-slate-200"
            srcDoc={preview.html}
            sandbox=""
          />
        )}
      </Modal>
    </div>
  )
}

function UploadReplacement({ submissionId, onDone }) {
  const toast = useToast()
  const [type, setType] = useState('PAN')
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)

  const upload = async () => {
    if (!file) return
    setUploading(true)
    try {
      const formData = new FormData()
      formData.append('document_type', type)
      formData.append('files', file)
      await api.post(`/submissions/${submissionId}/documents`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      toast.success('Replacement uploaded and processed')
      setFile(null)
      await onDone()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="grid gap-3 sm:grid-cols-[200px_1fr_auto]">
      <select className="input" value={type} onChange={(event) => setType(event.target.value)}>
        {DOC_TYPES.map((value) => (
          <option key={value} value={value}>{DOC_LABELS[value]}</option>
        ))}
      </select>
      <input
        type="file"
        accept=".pdf,.jpg,.jpeg,.png"
        className="input file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-1.5 file:text-xs file:font-semibold"
        onChange={(event) => setFile(event.target.files?.[0] || null)}
      />
      <button onClick={upload} className="btn-primary" disabled={!file || uploading}>
        {uploading ? <Spinner className="h-4 w-4" /> : <FileText className="h-4 w-4" />} Upload
      </button>
    </div>
  )
}
