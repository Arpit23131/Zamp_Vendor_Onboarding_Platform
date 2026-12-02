import { useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Building2,
  Check,
  CheckCircle2,
  CreditCard,
  FileText,
  Loader2,
  Receipt,
  Trash2,
  Upload,
  User,
} from 'lucide-react'
import { Field, Spinner } from '../components/ui'
import api, { apiError } from '../lib/api'
import { DOC_LABELS } from '../lib/format'

const PAN_RE = /^[A-Z]{5}[0-9]{4}[A-Z]$/
const GSTIN_RE = /^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]$/
const IFSC_RE = /^[A-Z]{4}0[A-Z0-9]{6}$/

const GST_STATE_CODES = new Set([
  '01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '11', '12', '13', '14', '15',
  '16', '17', '18', '19', '20', '21', '22', '23', '24', '25', '26', '27', '28', '29', '30',
  '31', '32', '33', '34', '35', '36', '37', '38', '97', '99',
])

/** Explains precisely what is wrong with a GSTIN instead of "must be valid". */
function gstinProblem(rawValue, rawPan) {
  const value = (rawValue || '').toUpperCase().trim()
  const pan = (rawPan || '').toUpperCase().trim()
  if (!value) return 'GSTIN is required for GST-registered vendors'
  if (value.length !== 15) {
    return `GSTIN must be exactly 15 characters — this one has ${value.length}`
  }
  if (!GST_STATE_CODES.has(value.slice(0, 2))) {
    return `${value.slice(0, 2)} is not a valid GST state code (e.g. 07 for Delhi, 27 for Maharashtra)`
  }
  if (!/^[A-Z]{5}[0-9]{4}[A-Z]$/.test(value.slice(2, 12))) {
    return 'Characters 3–12 must be a valid PAN: 5 letters, 4 digits, 1 letter'
  }
  if (PAN_RE.test(pan) && value.slice(2, 12) !== pan) {
    return `Positions 3–12 must be your PAN ${pan} — this GSTIN has ${value.slice(2, 12)}`
  }
  if (value[13] !== 'Z') {
    return `Character 14 must be the letter Z — this GSTIN has ${value[13]}`
  }
  if (!GSTIN_RE.test(value)) {
    return 'GSTIN must look like 07ABCDE1234F1Z5 (2 digits, PAN, entity code, Z, check digit)'
  }
  return null
}

const schema = z.object({
  company_name: z.string().min(2, 'Company name is required'),
  trade_name: z.string().optional(),
  business_type: z.string().min(2, 'Select a business type'),
  registration_number: z.string().optional(),
  registered_address: z.string().min(5, 'Registered address is required'),
  country: z.string().min(2, 'Country is required'),
  state: z.string().min(2, 'State is required'),
  city: z.string().min(2, 'City is required'),
  postal_code: z.string().min(3, 'Postal code is required'),
  website: z.string().optional(),
  contact_person: z.string().min(2, 'Contact person is required'),
  designation: z.string().min(2, 'Designation is required'),
  email: z.string().email('Enter a valid email'),
  phone: z.string().min(7, 'Enter a valid phone number'),
  pan_number: z
    .string()
    .regex(PAN_RE, 'PAN must be 10 characters: 5 letters, 4 digits, 1 letter (e.g. ABCDE1234F)'),
  gst_registered: z.boolean(),
  gstin: z.string().optional(),
  gst_declaration: z.string().optional(),
  account_holder_name: z.string().min(2, 'Account holder name is required'),
  bank_name: z.string().min(2, 'Bank name is required'),
  bank_account_number: z.string().regex(/^[0-9]{6,34}$/, 'Enter 6-34 digits'),
  ifsc_code: z.string().regex(IFSC_RE, 'IFSC must look like HDFC0001234'),
  account_type: z.string().min(2, 'Select an account type'),
}).superRefine((values, ctx) => {
  if (values.gst_registered) {
    if (!values.gstin) {
      ctx.addIssue({ code: 'custom', path: ['gstin'], message: 'GSTIN is required for GST-registered vendors' })
    } else {
      const problem = gstinProblem(values.gstin, values.pan_number)
      if (problem) {
        ctx.addIssue({ code: 'custom', path: ['gstin'], message: problem })
      }
    }
  } else if (!values.gst_declaration?.trim()) {
    ctx.addIssue({
      code: 'custom',
      path: ['gst_declaration'],
      message: 'Add a short declaration explaining why the vendor is not GST-registered',
    })
  }
})

const STEPS = [
  { key: 'company', title: 'Company', icon: Building2, fields: ['company_name', 'trade_name', 'business_type', 'registration_number', 'registered_address', 'country', 'state', 'city', 'postal_code', 'website'] },
  { key: 'contact', title: 'Contact', icon: User, fields: ['contact_person', 'designation', 'email', 'phone'] },
  { key: 'tax', title: 'Tax', icon: Receipt, fields: ['pan_number', 'gst_registered', 'gstin', 'gst_declaration'] },
  { key: 'bank', title: 'Bank', icon: CreditCard, fields: ['account_holder_name', 'bank_name', 'bank_account_number', 'ifsc_code', 'account_type'] },
  { key: 'documents', title: 'Documents', icon: FileText, fields: [] },
]

const DOC_SLOTS = [
  { type: 'PAN', required: true, hint: 'Clear copy of the PAN card (PDF, JPG or PNG).' },
  { type: 'GST_CERTIFICATE', required: false, hint: 'GST registration certificate. Required unless the vendor is GST-unregistered.' },
  { type: 'BANK_PROOF', required: true, hint: 'Cancelled cheque or bank statement showing account number and IFSC.' },
  { type: 'REGISTRATION_FORM', required: false, hint: 'Signed vendor registration form, if available.' },
  { type: 'OTHER', required: false, hint: 'Any additional supporting document.' },
]

const ACCEPTED = ['application/pdf', 'image/jpeg', 'image/png']
const MAX_BYTES = 15 * 1024 * 1024

export default function Register() {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [files, setFiles] = useState({})
  const [fileErrors, setFileErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)
  const [progress, setProgress] = useState({})
  const [submitError, setSubmitError] = useState('')
  const [phase, setPhase] = useState('')

  const {
    register,
    handleSubmit,
    trigger,
    watch,
    setValue,
    formState: { errors },
  } = useForm({
    resolver: zodResolver(schema),
    mode: 'onTouched',
    defaultValues: {
      country: 'India',
      gst_registered: true,
      account_type: 'CURRENT',
      business_type: 'Private Limited Company',
      gstin: '',
      gst_declaration: '',
    },
  })

  const gstRegistered = watch('gst_registered')
  const panValue = (watch('pan_number') || '').toUpperCase()
  const gstinHint = PAN_RE.test(panValue)
    ? `e.g. 07${panValue}1Z5 — positions 3–12 must be your PAN`
    : '15 characters: 2 digits + PAN + entity code + Z + check digit'

  const requiredTypes = useMemo(() => {
    const list = ['PAN', 'BANK_PROOF']
    if (gstRegistered) list.push('GST_CERTIFICATE')
    return list
  }, [gstRegistered])

  const addFile = (type, fileList) => {
    const file = fileList?.[0]
    if (!file) return
    if (!ACCEPTED.includes(file.type)) {
      setFileErrors((current) => ({ ...current, [type]: 'Only PDF, JPG and PNG files are accepted' }))
      return
    }
    if (file.size > MAX_BYTES) {
      setFileErrors((current) => ({ ...current, [type]: 'File exceeds the 15 MB limit' }))
      return
    }
    setFileErrors((current) => ({ ...current, [type]: null }))
    setFiles((current) => ({ ...current, [type]: file }))
  }

  const next = async () => {
    const fields = STEPS[step].fields
    const valid = fields.length ? await trigger(fields) : true
    if (!valid) return
    setStep((current) => Math.min(current + 1, STEPS.length - 1))
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const back = () => {
    setStep((current) => Math.max(current - 1, 0))
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const uploadFile = async (submissionId, token, type, file) => {
    const formData = new FormData()
    formData.append('document_type', type)
    formData.append('files', file)
    await api.post(`/submissions/${submissionId}/documents`, formData, {
      params: { token },
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (event) => {
        if (event.total) {
          const percent = Math.round((event.loaded * 100) / event.total)
          setProgress((current) => ({ ...current, [type]: percent }))
        }
      },
    })
    setProgress((current) => ({ ...current, [type]: 100 }))
  }

  const onSubmit = async (values) => {
    setSubmitError('')
    const missing = requiredTypes.filter((type) => !files[type])
    if (missing.length) {
      setFileErrors((current) => ({
        ...current,
        ...Object.fromEntries(missing.map((type) => [type, 'This document is required'])),
      }))
      setSubmitError(`Please attach: ${missing.map((t) => DOC_LABELS[t]).join(', ')}`)
      return
    }

    setSubmitting(true)
    try {
      setPhase('Creating your application…')
      const payload = {
        ...values,
        pan_number: values.pan_number.toUpperCase(),
        gstin: values.gst_registered ? values.gstin.toUpperCase() : null,
        ifsc_code: values.ifsc_code.toUpperCase(),
        website: values.website || null,
        trade_name: values.trade_name || null,
        registration_number: values.registration_number || null,
        gst_declaration: values.gst_registered ? null : values.gst_declaration,
      }
      const { data: application } = await api.post('/vendors/register', payload)

      setPhase('Uploading documents…')
      for (const [type, file] of Object.entries(files)) {
        if (!file) continue
        await uploadFile(application.submission_id, application.tracking_token, type, file)
      }

      setPhase('Running automated verification…')
      const { data: result } = await api.post(
        `/submissions/${application.submission_id}/submit`,
        {},
        { params: { token: application.tracking_token } },
      )

      sessionStorage.setItem(
        'va_last_application',
        JSON.stringify({
          application_id: application.application_id,
          submission_id: application.submission_id,
          tracking_token: application.tracking_token,
          tracking_url: application.tracking_url,
          status: result.status,
          company_name: values.company_name,
          email: values.email,
          email_delivery: result.decision?.notifications ?? [],
        }),
      )
      navigate('/register/success')
    } catch (err) {
      setSubmitError(apiError(err))
    } finally {
      setSubmitting(false)
      setPhase('')
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
      <div className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Vendor registration</h1>
        <p className="mt-1 text-sm text-slate-600">
          Provide your company details and upload the statutory documents. Verification starts as soon
          as you submit.
        </p>
      </div>

      <ol className="mb-8 grid grid-cols-5 gap-2">
        {STEPS.map((item, index) => {
          const Icon = item.icon
          const state = index === step ? 'current' : index < step ? 'done' : 'todo'
          return (
            <li key={item.key} className="flex flex-col items-center gap-1.5 text-center">
              <span
                className={`flex h-9 w-9 items-center justify-center rounded-full border text-sm font-semibold ${
                  state === 'current'
                    ? 'border-navy-900 bg-navy-900 text-white'
                    : state === 'done'
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                      : 'border-slate-200 bg-white text-slate-400'
                }`}
              >
                {state === 'done' ? <Check className="h-4 w-4" /> : <Icon className="h-4 w-4" />}
              </span>
              <span
                className={`text-[11px] font-medium sm:text-xs ${
                  state === 'current' ? 'text-navy-900' : 'text-slate-500'
                }`}
              >
                {item.title}
              </span>
            </li>
          )
        })}
      </ol>

      {submitError && (
        <div className="mb-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{submitError}</span>
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="card p-5 sm:p-7">
        {step === 0 && (
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <Field label="Legal company name" error={errors.company_name?.message} required>
                <input className={`input ${errors.company_name ? 'input-error' : ''}`} {...register('company_name')} placeholder="Acme Components Pvt Ltd" />
              </Field>
            </div>
            <Field label="Trade name" error={errors.trade_name?.message} hint="Optional">
              <input className="input" {...register('trade_name')} placeholder="Acme Components" />
            </Field>
            <Field label="Business type" error={errors.business_type?.message} required>
              <select className="input" {...register('business_type')}>
                {['Private Limited Company', 'Public Limited Company', 'Partnership', 'LLP', 'Proprietorship', 'Other'].map((option) => (
                  <option key={option}>{option}</option>
                ))}
              </select>
            </Field>
            <Field label="Company registration number" error={errors.registration_number?.message} hint="Optional">
              <input className="input" {...register('registration_number')} placeholder="U74999DL2019PTC123456" />
            </Field>
            <Field label="Website" error={errors.website?.message} hint="Optional">
              <input className="input" {...register('website')} placeholder="https://company.example" />
            </Field>
            <div className="sm:col-span-2">
              <Field label="Registered address" error={errors.registered_address?.message} required>
                <textarea className={`input ${errors.registered_address ? 'input-error' : ''}`} rows={2} {...register('registered_address')} placeholder="Street, area, landmark" />
              </Field>
            </div>
            <Field label="Country" error={errors.country?.message} required>
              <input className="input" {...register('country')} />
            </Field>
            <Field label="State" error={errors.state?.message} required>
              <input className="input" {...register('state')} placeholder="Delhi" />
            </Field>
            <Field label="City" error={errors.city?.message} required>
              <input className="input" {...register('city')} placeholder="New Delhi" />
            </Field>
            <Field label="Postal code" error={errors.postal_code?.message} required>
              <input className="input" {...register('postal_code')} placeholder="110019" />
            </Field>
          </div>
        )}

        {step === 1 && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Contact person" error={errors.contact_person?.message} required>
              <input className={`input ${errors.contact_person ? 'input-error' : ''}`} {...register('contact_person')} placeholder="Ananya Sharma" />
            </Field>
            <Field label="Designation" error={errors.designation?.message} required>
              <input className={`input ${errors.designation ? 'input-error' : ''}`} {...register('designation')} placeholder="Finance Manager" />
            </Field>
            <Field label="Email address" error={errors.email?.message} required hint="Status notifications are sent to this address">
              <input className={`input ${errors.email ? 'input-error' : ''}`} type="email" {...register('email')} placeholder="accounts@company.example" />
            </Field>
            <Field label="Phone number" error={errors.phone?.message} required>
              <input className={`input ${errors.phone ? 'input-error' : ''}`} {...register('phone')} placeholder="+91 98100 12345" />
            </Field>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="PAN number" error={errors.pan_number?.message} required hint="10 characters, e.g. ABCDE1234F">
                <input
                  className={`input uppercase ${errors.pan_number ? 'input-error' : ''}`}
                  {...register('pan_number', {
                    setValueAs: (value) => (value || '').toUpperCase().replace(/\s+/g, ''),
                  })}
                  placeholder="ABCDE1234F"
                  maxLength={10}
                />
              </Field>
              <Field label="GSTIN" error={errors.gstin?.message} required={gstRegistered} hint={gstinHint}>
                <input
                  className={`input uppercase ${errors.gstin ? 'input-error' : ''}`}
                  {...register('gstin', {
                    setValueAs: (value) => (value || '').toUpperCase().replace(/\s+/g, ''),
                  })}
                  placeholder="07ABCDE1234F1Z5"
                  maxLength={15}
                  disabled={!gstRegistered}
                />
              </Field>
            </div>

            <label className="flex items-start gap-3 rounded-lg border border-slate-200 bg-slate-50 px-4 py-3">
              <input
                type="checkbox"
                className="mt-0.5 h-4 w-4 rounded border-slate-300"
                checked={!gstRegistered}
                onChange={(event) => {
                  const notRegistered = event.target.checked
                  setValue('gst_registered', !notRegistered, { shouldValidate: true })
                  if (notRegistered) {
                    setValue('gstin', '', { shouldValidate: false })
                  }
                }}
              />
              <span className="text-sm text-slate-700">
                <span className="font-medium">This vendor is not registered for GST</span>
                <span className="mt-0.5 block text-xs text-slate-500">
                  A declaration is required. GST certificate will not be mandatory.
                </span>
              </span>
            </label>

            {!gstRegistered && (
              <Field label="GST-unregistered declaration" error={errors.gst_declaration?.message} required>
                <textarea
                  className={`input ${errors.gst_declaration ? 'input-error' : ''}`}
                  rows={3}
                  {...register('gst_declaration')}
                  placeholder="We confirm that our turnover is below the GST registration threshold and we are not registered for GST."
                />
              </Field>
            )}
          </div>
        )}

        {step === 3 && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Account holder name" error={errors.account_holder_name?.message} required>
              <input className={`input ${errors.account_holder_name ? 'input-error' : ''}`} {...register('account_holder_name')} placeholder="Acme Components Pvt Ltd" />
            </Field>
            <Field label="Bank name" error={errors.bank_name?.message} required>
              <input className={`input ${errors.bank_name ? 'input-error' : ''}`} {...register('bank_name')} placeholder="HDFC Bank" />
            </Field>
            <Field label="Bank account number" error={errors.bank_account_number?.message} required>
              <input
                className={`input ${errors.bank_account_number ? 'input-error' : ''}`}
                {...register('bank_account_number', {
                  setValueAs: (value) => (value || '').replace(/[\s-]/g, ''),
                })}
                placeholder="123450987654"
              />
            </Field>
            <Field label="IFSC code" error={errors.ifsc_code?.message} required hint="Format: HDFC0001234">
              <input
                className={`input uppercase ${errors.ifsc_code ? 'input-error' : ''}`}
                {...register('ifsc_code', {
                  setValueAs: (value) => (value || '').toUpperCase().replace(/\s+/g, ''),
                })}
                placeholder="HDFC0001234"
                maxLength={11}
              />
            </Field>
            <Field label="Account type" error={errors.account_type?.message} required>
              <select className="input" {...register('account_type')}>
                {['CURRENT', 'SAVINGS', 'CASH CREDIT', 'OVERDRAFT'].map((option) => (
                  <option key={option}>{option}</option>
                ))}
              </select>
            </Field>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">
              Upload clear scans. PDF, JPG and PNG up to 15 MB each. Documents are stored securely and
              are only accessible to authorized staff.
            </p>
            {DOC_SLOTS.map((slot) => {
              const file = files[slot.type]
              const required = slot.type === 'GST_CERTIFICATE' ? gstRegistered : slot.required
              const inputId = `file-${slot.type}`
              const error = fileErrors[slot.type]
              return (
                <div key={slot.type} className="rounded-lg border border-slate-200 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-slate-800">
                        {DOC_LABELS[slot.type]} {required && <span className="text-red-500">*</span>}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500">{slot.hint}</p>
                    </div>
                    {file ? (
                      <div className="flex items-center gap-2">
                        <span className="flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          {file.name}
                        </span>
                        <button
                          type="button"
                          className="text-slate-400 hover:text-red-600"
                          onClick={() => setFiles((current) => ({ ...current, [slot.type]: null }))}
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    ) : (
                      <label htmlFor={inputId} className="btn-secondary cursor-pointer px-3 py-1.5 text-xs">
                        <Upload className="h-3.5 w-3.5" /> Choose file
                      </label>
                    )}
                  </div>
                  <input
                    id={inputId}
                    type="file"
                    className="hidden"
                    accept=".pdf,.jpg,.jpeg,.png"
                    onChange={(event) => addFile(slot.type, event.target.files)}
                  />
                  {error && <p className="mt-2 text-xs font-medium text-red-600">{error}</p>}
                  {progress[slot.type] != null && (
                    <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                      <div className="h-full rounded-full bg-navy-600 transition-all" style={{ width: `${progress[slot.type]}%` }} />
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}

        <div className="mt-7 flex items-center justify-between gap-3 border-t border-slate-200 pt-5">
          <button type="button" className="btn-secondary" onClick={back} disabled={step === 0 || submitting}>
            <ArrowLeft className="h-4 w-4" /> Back
          </button>
          <div className="flex items-center gap-3">
            {submitting && (
              <span className="flex items-center gap-2 text-xs text-slate-500">
                <Loader2 className="h-3.5 w-3.5 animate-spin" /> {phase}
              </span>
            )}
            {step < STEPS.length - 1 ? (
              <button type="button" className="btn-primary" onClick={next}>
                Continue <ArrowRight className="h-4 w-4" />
              </button>
            ) : (
              <button type="submit" className="btn-primary" disabled={submitting}>
                {submitting ? <Spinner className="h-4 w-4" /> : <Check className="h-4 w-4" />}
                Submit application
              </button>
            )}
          </div>
        </div>
      </form>
    </div>
  )
}
