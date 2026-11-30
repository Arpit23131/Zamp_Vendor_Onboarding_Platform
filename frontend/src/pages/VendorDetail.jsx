import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Building2,
  CreditCard,
  Mail,
  MapPin,
  Pencil,
  Phone,
  Receipt,
  Save,
  X,
} from 'lucide-react'
import { ErrorState, Field, PageLoader, Spinner, StatusBadge } from '../components/ui'
import api, { apiError } from '../lib/api'
import { formatDate } from '../lib/format'
import { useToast } from '../context/ToastContext'
import { useAuth } from '../context/AuthContext'

const EDITABLE = [
  ['company_name', 'Legal company name'],
  ['trade_name', 'Trade name'],
  ['contact_person', 'Contact person'],
  ['designation', 'Designation'],
  ['email', 'Email'],
  ['phone', 'Phone'],
  ['registered_address', 'Registered address'],
  ['city', 'City'],
  ['state', 'State'],
  ['postal_code', 'Postal code'],
  ['pan_number', 'PAN number'],
  ['gstin', 'GSTIN'],
  ['account_holder_name', 'Account holder'],
  ['bank_name', 'Bank name'],
  ['bank_account_number', 'Bank account number'],
  ['ifsc_code', 'IFSC code'],
  ['account_type', 'Account type'],
]

export default function VendorDetail() {
  const { vendorId } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const { isAdmin } = useAuth()
  const [vendor, setVendor] = useState(null)
  const [submissions, setSubmissions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState({})
  const [saving, setSaving] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [vendorRes, submissionsRes] = await Promise.all([
        api.get(`/vendors/${vendorId}`),
        api.get('/submissions', { params: { vendor_id: vendorId, page_size: 50 } }),
      ])
      setVendor(vendorRes.data)
      setSubmissions(submissionsRes.data.items)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [vendorId])

  useEffect(() => {
    load()
  }, [load])

  const startEdit = () => {
    setForm(
      Object.fromEntries(
        EDITABLE.map(([key]) => [key, vendor[key] ?? '']),
      ),
    )
    setEditing(true)
  }

  const save = async () => {
    setSaving(true)
    try {
      const payload = Object.fromEntries(
        Object.entries(form).filter(([, value]) => value !== '' && value != null),
      )
      const { data } = await api.put(`/vendors/${vendorId}`, payload)
      setVendor(data)
      setEditing(false)
      toast.success('Vendor details updated')
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving(false)
    }
  }

  if (loading && !vendor) return <PageLoader label="Loading vendor…" />
  if (error) return <ErrorState message={error} onRetry={load} />
  if (!vendor) return null

  return (
    <div className="space-y-5">
      <button onClick={() => navigate('/app/vendors')} className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-navy-700">
        <ArrowLeft className="h-4 w-4" /> Back to vendors
      </button>

      <div className="card p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-4">
            <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-navy-900 text-white">
              <Building2 className="h-6 w-6" />
            </span>
            <div>
              <h2 className="text-lg font-bold text-slate-900">{vendor.company_name}</h2>
              <p className="text-sm text-slate-500">
                {vendor.trade_name ? `${vendor.trade_name} · ` : ''}
                {vendor.business_type}
              </p>
              <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-600">
                <span className="inline-flex items-center gap-1.5"><Mail className="h-3.5 w-3.5" />{vendor.email}</span>
                <span className="inline-flex items-center gap-1.5"><Phone className="h-3.5 w-3.5" />{vendor.phone}</span>
                <span className="inline-flex items-center gap-1.5"><MapPin className="h-3.5 w-3.5" />{vendor.city}, {vendor.state}</span>
              </div>
            </div>
          </div>
          {isAdmin || true ? (
            <button onClick={editing ? () => setEditing(false) : startEdit} className="btn-secondary">
              {editing ? <X className="h-4 w-4" /> : <Pencil className="h-4 w-4" />}
              {editing ? 'Cancel' : 'Edit details'}
            </button>
          ) : null}
        </div>
      </div>

      {editing && (
        <div className="card p-5">
          <h3 className="section-title mb-4">Edit vendor</h3>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {EDITABLE.map(([key, label]) => (
              <Field key={key} label={label}>
                <input
                  className="input"
                  value={form[key] ?? ''}
                  onChange={(event) => setForm({ ...form, [key]: event.target.value })}
                />
              </Field>
            ))}
          </div>
          <div className="mt-4 flex justify-end gap-2">
            <button className="btn-secondary" onClick={() => setEditing(false)} disabled={saving}>
              Cancel
            </button>
            <button className="btn-primary" onClick={save} disabled={saving}>
              {saving ? <Spinner className="h-4 w-4" /> : <Save className="h-4 w-4" />} Save changes
            </button>
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Every change is written to the audit log with the previous and new values.
          </p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="card p-5">
          <h3 className="section-title flex items-center gap-2"><Receipt className="h-4 w-4" /> Tax details</h3>
          <dl className="mt-3 space-y-2 text-sm">
            <div className="flex justify-between gap-3"><dt className="text-slate-500">PAN</dt><dd className="font-mono">{vendor.pan_number}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-slate-500">GSTIN</dt><dd className="font-mono">{vendor.gstin || 'Not registered'}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-slate-500">Registration no.</dt><dd>{vendor.registration_number || '—'}</dd></div>
          </dl>
        </div>
        <div className="card p-5">
          <h3 className="section-title flex items-center gap-2"><CreditCard className="h-4 w-4" /> Bank details</h3>
          <dl className="mt-3 space-y-2 text-sm">
            <div className="flex justify-between gap-3"><dt className="text-slate-500">Holder</dt><dd className="text-right">{vendor.account_holder_name}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-slate-500">Bank</dt><dd>{vendor.bank_name}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-slate-500">Account</dt><dd className="font-mono">{vendor.bank_account_number}</dd></div>
            <div className="flex justify-between gap-3"><dt className="text-slate-500">IFSC</dt><dd className="font-mono">{vendor.ifsc_code}</dd></div>
          </dl>
        </div>
        <div className="card p-5">
          <h3 className="section-title flex items-center gap-2"><MapPin className="h-4 w-4" /> Registered address</h3>
          <p className="mt-3 text-sm leading-relaxed text-slate-700">{vendor.registered_address}</p>
          <p className="mt-1 text-sm text-slate-600">{vendor.city}, {vendor.state} {vendor.postal_code}</p>
          <p className="text-sm text-slate-600">{vendor.country}</p>
          {vendor.website && (
            <a href={vendor.website} target="_blank" rel="noreferrer" className="mt-2 inline-block text-sm text-navy-600 hover:underline">
              {vendor.website}
            </a>
          )}
          <p className="mt-3 text-xs text-slate-500">Registered {formatDate(vendor.created_at, false)}</p>
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3.5">
          <h3 className="section-title">Applications</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200">
            <thead className="bg-slate-50">
              <tr>
                <th className="table-th">Application</th>
                <th className="table-th">Status</th>
                <th className="table-th">Version</th>
                <th className="table-th">Submitted</th>
                <th className="table-th">Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {submissions.map((item) => (
                <tr key={item.id} className="hover:bg-slate-50">
                  <td className="table-td">
                    <Link to={`/app/submissions/${item.id}`} className="font-mono text-sm font-semibold text-navy-700 hover:underline">
                      {item.application_id}
                    </Link>
                  </td>
                  <td className="table-td"><StatusBadge status={item.status} /></td>
                  <td className="table-td">v{item.submission_version}</td>
                  <td className="table-td text-xs text-slate-500">{formatDate(item.submitted_at)}</td>
                  <td className="table-td max-w-md">
                    <p className="truncate text-sm text-slate-600">{item.decision_summary || '—'}</p>
                  </td>
                </tr>
              ))}
              {!submissions.length && (
                <tr>
                  <td colSpan={5} className="px-5 py-8 text-center text-sm text-slate-500">
                    No applications for this vendor yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
