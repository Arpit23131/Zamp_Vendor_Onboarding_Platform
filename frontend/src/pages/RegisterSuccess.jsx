import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, Copy, ExternalLink, Mail, ShieldCheck } from 'lucide-react'
import { StatusBadge } from '../components/ui'
import { useToast } from '../context/ToastContext'

export default function RegisterSuccess() {
  const navigate = useNavigate()
  const toast = useToast()
  const [data, setData] = useState(null)

  useEffect(() => {
    const raw = sessionStorage.getItem('va_last_application')
    if (!raw) {
      navigate('/register', { replace: true })
      return
    }
    setData(JSON.parse(raw))
  }, [navigate])

  if (!data) return null

  const trackingPath = `/track/${data.application_id}?token=${encodeURIComponent(data.tracking_token)}`
  const absoluteUrl = `${window.location.origin}${trackingPath}`
  const delivery = data.email_delivery ?? []
  const failed = delivery.filter((item) => item.status === 'FAILED')

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(absoluteUrl)
      toast.success('Tracking link copied to clipboard')
    } catch {
      toast.error('Could not copy. Select the link manually.')
    }
  }

  return (
    <div className="mx-auto max-w-2xl px-4 py-14 sm:px-6">
      <div className="card overflow-hidden">
        <div className="bg-emerald-50 px-6 py-8 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-600 text-white">
            <CheckCircle2 className="h-7 w-7" />
          </div>
          <h1 className="mt-4 text-xl font-bold text-slate-900">Application submitted</h1>
          <p className="mt-1 text-sm text-slate-600">
            Automated verification ran immediately. The current decision is shown below.
          </p>
          <div className="mt-4 flex items-center justify-center gap-2">
            <span className="font-mono text-sm font-semibold text-slate-800">{data.application_id}</span>
            <StatusBadge status={data.status} />
          </div>
        </div>

        <div className="space-y-5 px-6 py-6">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Company</p>
            <p className="mt-0.5 text-sm font-medium text-slate-900">{data.company_name}</p>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
            <p className="flex items-center gap-2 text-sm font-semibold text-slate-800">
              <ShieldCheck className="h-4 w-4 text-navy-600" />
              Your private tracking link
            </p>
            <p className="mt-1 text-xs text-slate-600">
              This link is the only way to view or update your application. It expires and should not
              be shared.
            </p>
            <div className="mt-3 flex flex-col gap-2 sm:flex-row">
              <input readOnly value={absoluteUrl} className="input flex-1 font-mono text-xs" />
              <button onClick={copy} className="btn-secondary shrink-0">
                <Copy className="h-4 w-4" /> Copy
              </button>
            </div>
          </div>

          {failed.length > 0 && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-medium">
                  The confirmation email could not be delivered to {data.email}.
                </p>
                {failed[0].error && (
                  <p className="mt-1 break-words text-xs text-amber-800">{failed[0].error}</p>
                )}
                <p className="mt-1 text-xs">
                  Your tracking link above is still valid — it gives exactly the access the email
                  would have provided.
                </p>
              </div>
            </div>
          )}

          <div className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">
            <Mail className="mt-0.5 h-4 w-4 shrink-0" />
            <p>
              The confirmation email is addressed to <strong>{data.email}</strong> and its delivery
              status is recorded in the platform's notification history.
            </p>
          </div>

          <div className="flex flex-col gap-2 sm:flex-row">
            <Link to={trackingPath} className="btn-primary flex-1">
              <ExternalLink className="h-4 w-4" /> View application status
            </Link>
            <Link to="/" className="btn-secondary flex-1">
              Back to home
            </Link>
          </div>
        </div>
      </div>
    </div>
  )
}
