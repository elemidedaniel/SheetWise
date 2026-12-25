const nf0 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })
const nf2 = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })

export function formatNumber(value, { decimals } = {}) {
  if (value === null || value === undefined || value === '') return '-'
  if (typeof value !== 'number') return String(value)
  if (!Number.isFinite(value)) return '-'
  if (decimals === 0) return nf0.format(value)
  if (Number.isInteger(value)) return nf0.format(value)
  if (Math.abs(value) < 1 && value !== 0) return value.toFixed(4).replace(/0+$/, '').replace(/\.$/, '')
  return nf2.format(value)
}

export function formatCompact(value) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return String(value ?? '')
  return Math.abs(value) >= 10000 ? compact.format(value) : formatNumber(value)
}

export function formatCell(value) {
  if (value === null || value === undefined) return ''
  if (typeof value === 'number') return formatNumber(value)
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  return String(value)
}

// Key figures: show the label's unit (%) next to the value.
export function formatFigure(label, value) {
  if (typeof value === 'number' && /\(%\)/.test(label)) return `${formatNumber(value)}%`
  return formatCell(value)
}

export function stripUnit(label) {
  return label.replace(/\s*\(%\)\s*$/, '')
}

export function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return '-'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function formatDate(iso, { time = false } = {}) {
  if (!iso) return '-'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return String(iso)
  const opts = { year: 'numeric', month: 'short', day: 'numeric' }
  if (time) Object.assign(opts, { hour: '2-digit', minute: '2-digit' })
  return d.toLocaleString(undefined, opts)
}

export function timeAgo(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const s = Math.round((Date.now() - d.getTime()) / 1000)
  if (s < 60) return 'just now'
  const m = Math.round(s / 60)
  if (m < 60) return `${m} min ago`
  const h = Math.round(m / 60)
  if (h < 24) return `${h} h ago`
  const days = Math.round(h / 24)
  if (days < 7) return `${days} d ago`
  return formatDate(iso)
}

export function pluralize(n, word, plural) {
  return `${formatNumber(n)} ${n === 1 ? word : plural || `${word}s`}`
}

export function initials(name = '') {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((p) => p[0].toUpperCase())
      .join('') || '?'
  )
}
