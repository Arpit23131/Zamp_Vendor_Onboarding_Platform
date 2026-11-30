import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, KeyRound, Pencil, Plus, ShieldCheck, UserPlus, Users as UsersIcon, XCircle } from 'lucide-react'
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
import { formatDate, titleCase } from '../lib/format'
import { useToast } from '../context/ToastContext'
import { useAuth } from '../context/AuthContext'

const ROLES = ['ADMIN', 'REVIEWER']

export default function Users() {
  const toast = useToast()
  const { user: me } = useAuth()
  const [users, setUsers] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [busy, setBusy] = useState('')

  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'REVIEWER', can_approve: true })

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get('/users')
      setUsers(data.items)
    } catch (err) {
      setError(apiError(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const createUser = async () => {
    setBusy('create')
    try {
      await api.post('/users', form)
      toast.success('User account created')
      setCreateOpen(false)
      setForm({ name: '', email: '', password: '', role: 'REVIEWER', can_approve: true })
      await load()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy('')
    }
  }

  const updateUser = async (userId, payload, message) => {
    setBusy(userId)
    try {
      await api.put(`/users/${userId}`, payload)
      toast.success(message)
      setEditing(null)
      await load()
    } catch (err) {
      toast.error(apiError(err))
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-900">User management</h2>
          <p className="text-sm text-slate-500">
            Administrators manage platform settings; reviewers process applications. Approval rights are granted per user.
          </p>
        </div>
        <button onClick={() => setCreateOpen(true)} className="btn-primary">
          <UserPlus className="h-4 w-4" /> Add user
        </button>
      </div>

      {error && <ErrorState message={error} onRetry={load} />}

      {loading && !users ? (
        <PageLoader label="Loading users…" />
      ) : !users?.length ? (
        <div className="card">
          <EmptyState icon={UsersIcon} title="No users" description="Create the first reviewer account." />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50">
                <tr>
                  <th className="table-th">User</th>
                  <th className="table-th">Role</th>
                  <th className="table-th">Can approve</th>
                  <th className="table-th">Status</th>
                  <th className="table-th">Last login</th>
                  <th className="table-th">Created</th>
                  <th className="table-th text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((user) => (
                  <tr key={user.id} className="hover:bg-slate-50">
                    <td className="table-td">
                      <div className="flex items-center gap-2.5">
                        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-navy-100 text-xs font-bold text-navy-800">
                          {user.name?.charAt(0)?.toUpperCase()}
                        </span>
                        <div>
                          <p className="font-medium text-slate-800">
                            {user.name} {user.id === me?.id && <span className="text-xs text-slate-400">(you)</span>}
                          </p>
                          <p className="text-xs text-slate-500">{user.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="table-td">
                      <Badge tone={user.role === 'ADMIN' ? 'info' : 'neutral'}>{titleCase(user.role)}</Badge>
                    </td>
                    <td className="table-td">
                      {user.can_approve ? (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Yes
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
                          <XCircle className="h-3.5 w-3.5" /> No
                        </span>
                      )}
                    </td>
                    <td className="table-td">
                      <Badge tone={user.is_active ? 'success' : 'danger'}>{user.is_active ? 'Active' : 'Deactivated'}</Badge>
                    </td>
                    <td className="table-td text-xs text-slate-500">
                      {user.last_login_at ? formatDate(user.last_login_at) : 'Never'}
                    </td>
                    <td className="table-td text-xs text-slate-500">{formatDate(user.created_at, false)}</td>
                    <td className="table-td text-right">
                      <button onClick={() => setEditing(user)} className="btn-secondary px-2.5 py-1.5 text-xs">
                        <Pencil className="h-3.5 w-3.5" /> Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card flex items-start gap-3 p-4">
        <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-navy-600" />
        <p className="text-sm text-slate-600">
          Vendors never receive user accounts. They access only their own application through a signed, time-limited
          tracking token that is bound to a single submission.
        </p>
      </div>

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create user account"
        description="The user can sign in immediately with the password you set."
        footer={
          <>
            <button className="btn-secondary" onClick={() => setCreateOpen(false)} disabled={busy === 'create'}>
              Cancel
            </button>
            <button className="btn-primary" onClick={createUser} disabled={busy === 'create'}>
              {busy === 'create' ? <Spinner className="h-4 w-4" /> : <Plus className="h-4 w-4" />} Create user
            </button>
          </>
        }
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Field label="Full name" required>
              <input className="input" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} />
            </Field>
          </div>
          <Field label="Email" required>
            <input className="input" type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} />
          </Field>
          <Field label="Temporary password" required hint="At least 8 characters">
            <input className="input" type="text" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} />
          </Field>
          <Field label="Role" required>
            <select className="input" value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })}>
              {ROLES.map((role) => (
                <option key={role} value={role}>{titleCase(role)}</option>
              ))}
            </select>
          </Field>
          <label className="flex items-end gap-2 pb-2 text-sm text-slate-700">
            <input
              type="checkbox"
              className="h-4 w-4 rounded border-slate-300"
              checked={form.can_approve}
              onChange={(event) => setForm({ ...form, can_approve: event.target.checked })}
            />
            Can approve or reject applications
          </label>
        </div>
      </Modal>

      <Modal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title={`Edit ${editing?.name || ''}`}
        description="Changes are audited. Deactivating a user blocks sign-in immediately."
        footer={
          <>
            <button className="btn-secondary" onClick={() => setEditing(null)} disabled={busy === editing?.id}>
              Cancel
            </button>
            <button
              className="btn-primary"
              onClick={() =>
                updateUser(
                  editing.id,
                  {
                    name: editing.name,
                    role: editing.role,
                    can_approve: editing.can_approve,
                    is_active: editing.is_active,
                    ...(editing._password ? { password: editing._password } : {}),
                  },
                  'User updated',
                )
              }
              disabled={busy === editing?.id}
            >
              {busy === editing?.id ? <Spinner className="h-4 w-4" /> : <Pencil className="h-4 w-4" />} Save
            </button>
          </>
        }
      >
        {editing && (
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <Field label="Full name">
                <input className="input" value={editing.name} onChange={(event) => setEditing({ ...editing, name: event.target.value })} />
              </Field>
            </div>
            <Field label="Role">
              <select className="input" value={editing.role} onChange={(event) => setEditing({ ...editing, role: event.target.value })}>
                {ROLES.map((role) => (
                  <option key={role} value={role}>{titleCase(role)}</option>
                ))}
              </select>
            </Field>
            <Field label="Reset password" hint="Leave blank to keep current password">
              <div className="relative">
                <KeyRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  className="input pl-9"
                  type="text"
                  value={editing._password || ''}
                  onChange={(event) => setEditing({ ...editing, _password: event.target.value })}
                />
              </div>
            </Field>
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-slate-300"
                checked={editing.can_approve}
                onChange={(event) => setEditing({ ...editing, can_approve: event.target.checked })}
              />
              Can approve / reject
            </label>
            <label className="flex items-center gap-2 text-sm text-slate-700">
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-slate-300"
                checked={editing.is_active}
                onChange={(event) => setEditing({ ...editing, is_active: event.target.checked })}
                disabled={editing.id === me?.id}
              />
              Account active
            </label>
          </div>
        )}
      </Modal>
    </div>
  )
}
