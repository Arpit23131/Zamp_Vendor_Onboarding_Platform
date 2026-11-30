export const STATUS_META = {
  APPROVED: { label: 'Approved', tone: 'success' },
  PENDING: { label: 'Pending', tone: 'warning' },
  REJECTED: { label: 'Rejected', tone: 'danger' },
  REQUIRES_REVIEW: { label: 'Requires review', tone: 'review' },
}

export const RESULT_META = {
  PASS: { label: 'Pass', tone: 'success' },
  FAIL: { label: 'Fail', tone: 'danger' },
  WARNING: { label: 'Warning', tone: 'warning' },
  REVIEW_REQUIRED: { label: 'Review required', tone: 'review' },
  NOT_APPLICABLE: { label: 'Not applicable', tone: 'neutral' },
}

export const DOC_LABELS = {
  PAN: 'PAN Card',
  GST_CERTIFICATE: 'GST Certificate',
  BANK_PROOF: 'Bank Proof',
  REGISTRATION_FORM: 'Registration Form',
  OTHER: 'Other Document',
}

export function formatDate(value, withTime = true) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}),
  })
}

export function relativeTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  const diff = Date.now() - date.getTime()
  const minutes = Math.round(diff / 60000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.round(hours / 24)
  if (days < 30) return `${days}d ago`
  return formatDate(value, false)
}

export function formatDuration(minutes) {
  const value = Number(minutes) || 0
  if (value < 1) return '<1m'
  if (value < 120) return `${Math.round(value)}m`
  const hours = value / 60
  if (hours < 48) return `${hours.toFixed(1)}h`
  return `${Math.round(hours / 24)}d`
}

export function formatBytes(bytes) {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  return `${(bytes / 1024 ** index).toFixed(index === 0 ? 0 : 1)} ${units[index]}`
}

export function titleCase(value) {
  if (!value) return ''
  return String(value)
    .toLowerCase()
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ')
}

export function ruleLabel(ruleName) {
  if (!ruleName) return ''
  return titleCase(ruleName.replace(/^(MATCH|FORMAT|DOC|EXTRACT|FIELD|DUPLICATE)_?/, (m) => `${m}`))
}
