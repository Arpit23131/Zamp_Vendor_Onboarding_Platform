import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, Code2, Lock, Mail, Save, Send } from 'lucide-react'
import {
  Badge,
  EmptyState,
  ErrorState,
  Field,
  Modal,
  PageLoader,
  Spinner,
} from '../components/ui'
import api, { apiError } from '../lib/api'
import { titleCase } from '../lib/format'
import { useToast } from '../context/ToastContext'
import { useAuth } from '../context/AuthContext'

const PLACEHOLDERS = [
  'company_name',
  'application_id',
  'status',
  'tracking_url',
  'support_email',
  'missing_documents',
  'missing_fields',
  'reason',
  'message',
  'next_action',
]

export default function NotificationSettings() {
  const toast = useToast()
  const { isAdmin } = useAuth()
  const [settings, setSettings] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({ support_email: '', frontend_url: '' })
  const [editing, setEditing] = useState(null)
  const [templateForm, setTemplateForm] = useState({ subject_template: '', html_template: '', is_active: true })
  const [busy, setBusy] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get('/settings/notification')
      setSettings(data)
      setForm({ support_email: data.support_email || '', frontend_url: data.frontend_url || '' })
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const saveSettings = async () => {
    setSaving(true)
    try {
      await api.put('/settings/notification', {
        support_email: form.support_email || null,
        frontend_url: form.frontend_url || null,
      })
      toast.success('Notification settings saved')
      await load()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setSaving(false)
    }
  }

  const openTemplate = (template) => {
    setEditing(template)
    setTemplateForm({
      subject_template: template.subject_template || '',
      html_template: template.html_template || '',
      is_active: template.is_active,
    })
  }

  const saveTemplate = async () => {
    if (!editing) return
    setBusy('template')
    try {
      await api.put(`/notifications/templates/${editing.notification_type}`, templateForm)
      toast.success('Template updated')
      setEditing(null)
      await load()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy('')
    }
  }

  if (loading && !settings) return <PageLoader label="Loading notification settings…" />
  if (error) return <ErrorState message={error} onRetry={load} />
  if (!settings) return null

  return (
    <div className="space-y-5">
      <Link to="/app/settings" className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-navy-700">
        <ArrowLeft className="h-4 w-4" /> Back to settings
      </Link>

      <div>
        <h2 className="text-lg font-bold text-slate-900">Notification settings</h2>
        <p className="text-sm text-slate-500">
          Sender identity, support routing and the HTML templates used for vendor communication.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="card p-5 lg:col-span-1">
          <h3 className="section-title flex items-center gap-2"><Mail className="h-4 w-4" /> Delivery provider</h3>
          <dl className="mt-3 space-y-2.5 text-sm">
            <div className="flex items-center justify-between gap-3">
              <dt className="text-slate-500">Provider</dt>
              <dd><Badge tone={settings.dev_mode ? 'warning' : 'success'}>{titleCase(settings.email_provider)}</Badge></dd>
            </div>
            <div>
              <dt className="text-slate-500">From address</dt>
              <dd className="mt-0.5 break-all font-medium text-slate-800">{settings.email_from}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Resend API key</dt>
              <dd className="mt-0.5 text-slate-800">{settings.resend_configured ? 'Configured' : 'Not configured'}</dd>
            </div>
            <div>
              <dt className="text-slate-500">SMTP</dt>
              <dd className="mt-0.5 text-slate-800">{settings.smtp_configured ? 'Configured' : 'Not configured'}</dd>
            </div>
          </dl>
          <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-xs leading-relaxed text-slate-600">
            In development mode emails are rendered and stored in the notification history instead of being sent. Set
            <span className="font-mono"> EMAIL_PROVIDER=resend</span> and a key, or SMTP credentials, to deliver for real.
          </p>
        </div>

        <div className="card p-5 lg:col-span-2">
          <h3 className="section-title">Routing</h3>
          <div className="mt-3 grid gap-4 sm:grid-cols-2">
            <Field label="Support email" hint="Shown in every email footer">
              <input
                className="input"
                value={form.support_email}
                onChange={(event) => setForm({ ...form, support_email: event.target.value })}
                disabled={!isAdmin}
              />
            </Field>
            <Field label="Frontend base URL" hint="Used to build tracking links">
              <input
                className="input"
                value={form.frontend_url}
                onChange={(event) => setForm({ ...form, frontend_url: event.target.value })}
                disabled={!isAdmin}
              />
            </Field>
          </div>
          {isAdmin ? (
            <div className="mt-4 flex items-center justify-end gap-2">
              <button onClick={load} className="btn-secondary" disabled={saving}>Reset</button>
              <button onClick={saveSettings} className="btn-primary" disabled={saving}>
                {saving ? <Spinner className="h-4 w-4" /> : <Save className="h-4 w-4" />} Save settings
              </button>
            </div>
          ) : (
            <p className="mt-4 flex items-center gap-2 text-xs text-slate-500">
              <Lock className="h-3.5 w-3.5" /> Only administrators can change routing.
            </p>
          )}
        </div>
      </div>

      <div className="card">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 px-5 py-3.5">
          <div>
            <h3 className="section-title">Email templates</h3>
            <p className="mt-0.5 text-xs text-slate-500">Placeholders use double braces, e.g. {'{{application_id}}'}.</p>
          </div>
          <Link to="/app/notifications" className="btn-secondary px-3 py-1.5 text-xs">
            <Send className="h-3.5 w-3.5" /> Delivery history
          </Link>
        </div>

        <div className="flex flex-wrap gap-1.5 border-b border-slate-100 px-5 py-3">
          {PLACEHOLDERS.map((placeholder) => (
            <span key={placeholder} className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
              {`{{${placeholder}}}`}
            </span>
          ))}
        </div>

        <div className="divide-y divide-slate-100">
          {(settings.templates || []).map((template) => (
            <div key={template.notification_type} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-semibold text-slate-800">{titleCase(template.notification_type)}</p>
                  <Badge tone={template.is_active ? 'success' : 'neutral'}>
                    {template.is_active ? 'Active' : 'Inactive'}
                  </Badge>
                </div>
                <p className="mt-0.5 truncate text-sm text-slate-600">{template.subject_template}</p>
              </div>
              <button onClick={() => openTemplate(template)} className="btn-secondary px-3 py-1.5 text-xs" disabled={!isAdmin}>
                <Code2 className="h-3.5 w-3.5" /> Edit
              </button>
            </div>
          ))}
          {!settings.templates?.length && (
            <EmptyState title="No templates" description="Templates are seeded on first start." />
          )}
        </div>
      </div>

      <Modal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title={`Edit template · ${titleCase(editing?.notification_type || '')}`}
        description="Subject and HTML body. Unknown placeholders are replaced with an empty string."
        size="lg"
        footer={
          <>
            <button className="btn-secondary" onClick={() => setEditing(null)} disabled={busy === 'template'}>
              Cancel
            </button>
            <button className="btn-primary" onClick={saveTemplate} disabled={busy === 'template'}>
              {busy === 'template' ? <Spinner className="h-4 w-4" /> : <Save className="h-4 w-4" />} Save template
            </button>
          </>
        }
      >
        <div className="space-y-4">
          <Field label="Subject">
            <input
              className="input"
              value={templateForm.subject_template}
              onChange={(event) => setTemplateForm({ ...templateForm, subject_template: event.target.value })}
            />
          </Field>
          <Field label="HTML body">
            <textarea
              className="input font-mono text-xs"
              rows={12}
              value={templateForm.html_template}
              onChange={(event) => setTemplateForm({ ...templateForm, html_template: event.target.value })}
            />
          </Field>
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-slate-300"
              checked={templateForm.is_active}
              onChange={(event) => setTemplateForm({ ...templateForm, is_active: event.target.checked })}
            />
            Active (inactive templates fall back to the built-in design)
          </label>
        </div>
      </Modal>
    </div>
  )
}
