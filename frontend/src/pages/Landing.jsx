import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BadgeCheck,
  BrainCircuit,
  CheckCircle2,
  FileScan,
  Fingerprint,
  GitBranch,
  Mail,
  ScanText,
  ShieldCheck,
  Sparkles,
  Workflow,
} from 'lucide-react'

const FEATURES = [
  {
    icon: FileScan,
    title: 'Real document processing',
    text: 'PDF text extraction with PyMuPDF, OCR fallback for scans, document classification and structured field extraction with confidence scores.',
  },
  {
    icon: GitBranch,
    title: 'Cross-document validation',
    text: 'Deterministic rules compare the form, PAN, GST certificate and bank proof — with fuzzy name matching and explainable outcomes.',
  },
  {
    icon: Fingerprint,
    title: 'Duplicate detection',
    text: 'Keyed fingerprints on PAN, GSTIN and bank accounts plus normalised name similarity catch vendors that already exist.',
  },
  {
    icon: Workflow,
    title: 'Explainable decisions',
    text: 'APPROVED, PENDING, REJECTED and REQUIRES_REVIEW are derived from stored evidence, never from a black box.',
  },
  {
    icon: Mail,
    title: 'Vendor communication',
    text: 'Branded HTML emails for submission, missing information, review and final status — with delivery history and retries.',
  },
  {
    icon: ShieldCheck,
    title: 'Secure by design',
    text: 'Encrypted identifiers at rest, masked displays, authenticated document access, token-based tracking and full audit trails.',
  },
]

const STEPS = [
  { title: 'Vendor registers', text: 'Multi-step form with PAN, GST, bank details and supporting documents.' },
  { title: 'Documents are read', text: 'Classification, text extraction, OCR and field extraction with confidence.' },
  { title: 'Rules execute', text: 'Format, completeness and cross-document checks produce PASS / FAIL / REVIEW.' },
  { title: 'Decision is issued', text: 'A deterministic engine explains the outcome and notifies the vendor.' },
  { title: 'Humans decide edge cases', text: 'Reviewers correct fields, request documents and override with justification.' },
]

export default function Landing() {
  return (
    <div>
      <section className="relative overflow-hidden bg-navy-950 text-white">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_20%_-10%,rgba(84,124,192,0.35),transparent_55%),radial-gradient(circle_at_85%_10%,rgba(37,99,235,0.25),transparent_50%)]" />
        <div className="relative mx-auto max-w-6xl px-4 py-20 sm:px-6 sm:py-28">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-medium text-navy-100">
            <Sparkles className="h-3.5 w-3.5" />
            AI-assisted extraction · deterministic decisions
          </div>
          <h1 className="mt-6 max-w-3xl text-4xl font-extrabold leading-[1.1] tracking-tight sm:text-5xl lg:text-6xl">
            Vendor onboarding that verifies itself.
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-relaxed text-navy-100 sm:text-lg">
            VendorAboard collects registrations, reads PAN, GST and bank documents, validates every
            field across documents, flags duplicates and issues an explainable approval decision —
            with a human in the loop whenever it matters.
          </p>
          <div className="mt-9 flex flex-wrap gap-3">
            <Link to="/register" className="btn bg-white px-5 py-2.5 text-navy-900 hover:bg-navy-50">
              Register as a vendor
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link to="/track" className="btn border border-white/25 px-5 py-2.5 text-white hover:bg-white/10">
              Track an application
            </Link>
            <Link to="/login" className="btn px-5 py-2.5 text-navy-200 hover:text-white">
              Staff sign in
            </Link>
          </div>

          <div className="mt-14 grid grid-cols-2 gap-6 border-t border-white/10 pt-8 sm:grid-cols-4">
            {[
              ['4', 'decision states'],
              ['20+', 'validation rules'],
              ['100%', 'auditable actions'],
              ['0', 'hardcoded metrics'],
            ].map(([value, label]) => (
              <div key={label}>
                <p className="text-2xl font-bold sm:text-3xl">{value}</p>
                <p className="mt-1 text-xs uppercase tracking-wider text-navy-300">{label}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
            Built as an automation system, not a dashboard mock-up.
          </h2>
          <p className="mt-3 text-slate-600">
            Every submission runs a real pipeline: files are stored, parsed, validated against
            business rules, scored, decided and communicated.
          </p>
        </div>
        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feature) => {
            const Icon = feature.icon
            return (
              <div key={feature.title} className="card p-5">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-navy-50 text-navy-700">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-sm font-semibold text-slate-900">{feature.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{feature.text}</p>
              </div>
            )
          })}
        </div>
      </section>

      <section className="border-y border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <div className="grid gap-10 lg:grid-cols-[1fr_1.1fr] lg:items-center">
            <div>
              <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
                From submission to decision in one workflow
              </h2>
              <p className="mt-3 text-slate-600">
                Each stage writes to the database and the audit trail, so reviewers can see exactly
                what happened and why.
              </p>
              <ul className="mt-6 space-y-3 text-sm text-slate-700">
                {[
                  'Mandatory documents tracked per application',
                  'Low-confidence extraction escalated, never guessed',
                  'Missing information requests without a new application',
                  'Manual overrides require a written justification',
                ].map((item) => (
                  <li key={item} className="flex gap-2.5">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                    {item}
                  </li>
                ))}
              </ul>
            </div>
            <ol className="space-y-3">
              {STEPS.map((step, index) => (
                <li key={step.title} className="flex gap-4 rounded-xl border border-slate-200 bg-slate-50/60 p-4">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-navy-900 text-sm font-bold text-white">
                    {index + 1}
                  </span>
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{step.title}</p>
                    <p className="mt-0.5 text-sm text-slate-600">{step.text}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { icon: BadgeCheck, title: 'Missing documents', text: 'Application becomes PENDING with the exact gap listed and emailed.' },
            { icon: ScanText, title: 'Inconsistent data', text: 'Name and identifier mismatches raise REQUIRES_REVIEW with both values shown.' },
            { icon: Fingerprint, title: 'Duplicate vendors', text: 'Existing vendor references are surfaced to reviewers, never auto-approved.' },
            { icon: BrainCircuit, title: 'Unreadable scans', text: 'Low-confidence OCR is flagged and a clearer copy is requested.' },
          ].map((item) => {
            const Icon = item.icon
            return (
              <div key={item.title} className="rounded-xl border border-slate-200 bg-white p-5 shadow-card">
                <Icon className="h-5 w-5 text-navy-600" />
                <p className="mt-3 text-sm font-semibold text-slate-900">{item.title}</p>
                <p className="mt-1 text-sm text-slate-600">{item.text}</p>
              </div>
            )
          })}
        </div>

        <div className="mt-12 flex flex-col items-start justify-between gap-4 rounded-2xl bg-navy-900 p-8 text-white sm:flex-row sm:items-center">
          <div>
            <h2 className="text-xl font-bold sm:text-2xl">Ready to onboard your first vendor?</h2>
            <p className="mt-1 text-sm text-navy-200">
              Registration takes a few minutes. Documents are processed immediately.
            </p>
          </div>
          <Link to="/register" className="btn bg-white px-5 py-2.5 text-navy-900 hover:bg-navy-50">
            Start registration
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>
    </div>
  )
}
