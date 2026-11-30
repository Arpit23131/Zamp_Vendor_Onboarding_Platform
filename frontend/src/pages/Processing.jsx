import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, Eye, ListChecks, RefreshCw, ScanText } from 'lucide-react'
import {
  Badge,
  EmptyState,
  ErrorState,
  Modal,
  PageLoader,
  Pagination,
  Spinner,
  StatusBadge,
} from '../components/ui'
import api, { apiError } from '../lib/api'
import { formatDate, titleCase } from '../lib/format'
import { useToast } from '../context/ToastContext'

const WORKFLOW_TONES = {
  COMPLETED: 'success',
  PROCESSING: 'warning',
  DOCUMENTS_UPLOADED: 'info',
  AWAITING_DOCUMENTS: 'neutral',
  FAILED: 'danger',
}

export default function Processing() {
  const toast = useToast()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [page, setPage] = useState(1)
  const [busy, setBusy] = useState('')
  const [status, setStatus] = useState(null)
  const [modalOpen, setModalOpen] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data: payload } = await api.get('/submissions', { params: { page, page_size: 15 } })
      setData(payload)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [page])

  useEffect(() => {
    load()
  }, [load])

  const reprocess = async (submission) => {
    setBusy(submission.id)
    try {
      await api.post(`/submissions/${submission.id}/process`)
      toast.success(`Reprocessed ${submission.application_id}`)
      await load()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy('')
    }
  }

  const openStatus = async (submission) => {
    setBusy(`status-${submission.id}`)
    try {
      const { data: payload } = await api.get(`/submissions/${submission.id}/processing-status`)
      setStatus(payload)
      setModalOpen(true)
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy('')
    }
  }

  const reprocessDocument = async (documentId) => {
    setBusy(documentId)
    try {
      await api.post(`/documents/${documentId}/reprocess`)
      toast.success('Document reprocessed')
      const { data: payload } = await api.get(`/submissions/${status.submission_id}/processing-status`)
      setStatus(payload)
      await load()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-bold text-slate-900">Document processing</h2>
        <p className="text-sm text-slate-500">
          Extraction pipeline status per application — text layer, OCR fallback, classification and field capture.
        </p>
      </div>

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !data ? (
        <PageLoader label="Loading pipeline state…" />
      ) : !data?.items?.length ? (
        <div className="card">
          <EmptyState icon={ScanText} title="Nothing to process" description="Applications appear here once documents are uploaded." />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">Application</th>
                  <th className="table-th">Vendor</th>
                  <th className="table-th">Workflow</th>
                  <th className="table-th">Status</th>
                  <th className="table-th">Documents</th>
                  <th className="table-th">Last processed</th>
                  <th className="table-th text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="table-td">
                      <Link to={`/app/submissions/${item.id}`} className="font-mono text-sm font-semibold text-navy-700 hover:underline">
                        {item.application_id}
                      </Link>
                    </td>
                    <td className="table-td">{item.company_name}</td>
                    <td className="table-td">
                      <Badge tone={WORKFLOW_TONES[item.workflow_state] || 'neutral'}>{titleCase(item.workflow_state)}</Badge>
                    </td>
                    <td className="table-td"><StatusBadge status={item.status} /></td>
                    <td className="table-td">{item.document_count}</td>
                    <td className="table-td text-xs text-slate-500">
                      {item.last_processed_at ? formatDate(item.last_processed_at) : 'Never'}
                    </td>
                    <td className="table-td">
                      <div className="flex justify-end gap-2">
                        <button onClick={() => openStatus(item)} className="btn-secondary px-2.5 py-1.5 text-xs" disabled={busy === `status-${item.id}`}>
                          {busy === `status-${item.id}` ? <Spinner className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />} Inspect
                        </button>
                        <button onClick={() => reprocess(item)} className="btn-primary px-2.5 py-1.5 text-xs" disabled={busy === item.id}>
                          {busy === item.id ? <Spinner className="h-3.5 w-3.5" /> : <RefreshCw className="h-3.5 w-3.5" />} Reprocess
                        </button>
                      </div>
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
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={`Processing status · ${status?.application_id || ''}`}
        description="Per-document extraction results and failure reasons."
        size="lg"
        footer={<button className="btn-secondary" onClick={() => setModalOpen(false)}>Close</button>}
      >
        {status && (
          <div className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <Badge tone={WORKFLOW_TONES[status.workflow_state] || 'neutral'}>{titleCase(status.workflow_state)}</Badge>
              <StatusBadge status={status.status} />
              <Badge tone="neutral">Last processed {status.last_processed_at ? formatDate(status.last_processed_at) : 'never'}</Badge>
            </div>

            <div className="divide-y divide-slate-100 rounded-lg border border-slate-200">
              {status.documents.map((doc) => (
                <div key={doc.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-slate-800">{doc.type_label}</p>
                    <p className="text-xs text-slate-500">
                      {titleCase(doc.processing_status)} · {doc.extraction_method ? titleCase(doc.extraction_method) : 'no method'} ·{' '}
                      {doc.page_count || 0} page(s)
                    </p>
                    {doc.extraction_error && (
                      <p className="mt-1 flex items-start gap-1 text-xs text-red-600">
                        <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" /> {doc.extraction_error}
                      </p>
                    )}
                  </div>
                  <button
                    onClick={() => reprocessDocument(doc.id)}
                    className="btn-secondary px-2.5 py-1.5 text-xs"
                    disabled={busy === doc.id}
                  >
                    {busy === doc.id ? <Spinner className="h-3.5 w-3.5" /> : <RefreshCw className="h-3.5 w-3.5" />} Reprocess
                  </button>
                </div>
              ))}
              {!status.documents.length && (
                <p className="px-4 py-6 text-center text-sm text-slate-500">No documents on this application.</p>
              )}
            </div>
          </div>
        )}
      </Modal>

      <div className="card flex items-start gap-3 p-4">
        <ListChecks className="mt-0.5 h-5 w-5 shrink-0 text-navy-600" />
        <p className="text-sm text-slate-600">
          Reprocessing re-extracts text, re-runs every validation rule, re-checks duplicates and regenerates the
          decision. Notifications are deduplicated per status transition, so reprocessing will not spam the vendor.
        </p>
      </div>
    </div>
  )
}
