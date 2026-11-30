import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { ArrowLeft, Lock } from 'lucide-react'
import { Logo } from '../components/Logo'
import { Field, Spinner } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { apiError } from '../lib/api'

const schema = z.object({
  email: z.string().email('Enter a valid email'),
  password: z.string().min(6, 'Password must be at least 6 characters'),
})

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [error, setError] = useState('')
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(schema), defaultValues: { email: '', password: '' } })

  const onSubmit = async (values) => {
    setError('')
    try {
      await login(values.email, values.password)
      navigate(location.state?.from || '/app', { replace: true })
    } catch (err) {
      setError(apiError(err))
    }
  }

  return (
    <div className="flex min-h-[calc(100vh-4rem)] items-center justify-center px-4 py-12">
      <div className="w-full max-w-md">
        <Link to="/" className="mb-6 inline-flex items-center gap-2 text-sm text-slate-500 hover:text-navy-700">
          <ArrowLeft className="h-4 w-4" /> Back to site
        </Link>
        <div className="card p-7">
          <div className="mb-6 flex flex-col items-center text-center">
            <Logo />
            <h1 className="mt-5 text-xl font-bold text-slate-900">Staff sign in</h1>
            <p className="mt-1 text-sm text-slate-500">
              Administrators and procurement reviewers only.
            </p>
          </div>

          {error && (
            <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <Field label="Work email" error={errors.email?.message} required>
              <input
                className={`input ${errors.email ? 'input-error' : ''}`}
                type="email"
                autoComplete="email"
                placeholder="you@company.com"
                {...register('email')}
              />
            </Field>
            <Field label="Password" error={errors.password?.message} required>
              <input
                className={`input ${errors.password?.message ? 'input-error' : ''}`}
                type="password"
                autoComplete="current-password"
                placeholder="••••••••"
                {...register('password')}
              />
            </Field>
            <button type="submit" className="btn-primary w-full" disabled={isSubmitting}>
              {isSubmitting ? <Spinner className="h-4 w-4" /> : <Lock className="h-4 w-4" />}
              Sign in
            </button>
          </form>

          <p className="mt-6 rounded-lg bg-slate-50 px-3 py-2.5 text-center text-xs leading-relaxed text-slate-500">
            Demo credentials are provisioned by the deployment administrator
            (<span className="font-mono">BOOTSTRAP_ADMIN_EMAIL</span> /{' '}
            <span className="font-mono">BOOTSTRAP_ADMIN_PASSWORD</span>).
          </p>
        </div>
      </div>
    </div>
  )
}
