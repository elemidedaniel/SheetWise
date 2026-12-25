import { AlertTriangle, Loader2 } from 'lucide-react'
import { Button } from './Button'

const BADGE = {
  zinc: 'bg-zinc-100 text-zinc-700 ring-zinc-200',
  brand: 'bg-brand-50 text-brand-700 ring-brand-200',
  green: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  amber: 'bg-amber-50 text-amber-800 ring-amber-200',
  red: 'bg-red-50 text-red-700 ring-red-200',
  blue: 'bg-sky-50 text-sky-700 ring-sky-200',
}

export function Badge({ color = 'zinc', children, className = '' }) {
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded px-1.5 py-0.5 text-2xs font-medium ring-1 ring-inset ${BADGE[color]} ${className}`}>
      {children}
    </span>
  )
}

export function Spinner({ className = 'h-4 w-4', label = 'Loading' }) {
  return <Loader2 className={`animate-spin text-ink-faint ${className}`} aria-label={label} role="status" />
}

export function Skeleton({ className = '' }) {
  return <div className={`animate-pulse rounded bg-zinc-100 ${className}`} aria-hidden />
}

export function SkeletonRows({ rows = 4 }) {
  return (
    <div className="space-y-2.5" aria-busy="true">
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className="h-9 w-full" />
      ))}
    </div>
  )
}

export function EmptyState({ icon: Icon, title, description, action, className = '' }) {
  return (
    <div className={`flex flex-col items-center justify-center px-6 py-12 text-center ${className}`}>
      {Icon && (
        <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg border border-line bg-white shadow-card">
          <Icon className="h-5 w-5 text-ink-muted" />
        </div>
      )}
      <h3 className="text-sm font-semibold text-ink">{title}</h3>
      {description && <p className="mt-1 max-w-sm text-sm text-ink-muted">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry, title = "Couldn't load this", className = '' }) {
  return (
    <div role="alert" className={`flex items-start gap-3 rounded-lg border border-red-200 bg-red-50/60 p-4 ${className}`}>
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
      <div className="flex-1">
        <p className="text-sm font-medium text-red-900">{title}</p>
        <p className="mt-0.5 text-sm text-red-800">{error?.message || 'Something went wrong.'}</p>
      </div>
      {onRetry && (
        <Button size="sm" variant="secondary" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  )
}

export function Notice({ tone = 'info', icon: Icon, title, children, className = '' }) {
  const tones = {
    info: 'border-brand-200 bg-brand-50/60 text-brand-900',
    warn: 'border-amber-200 bg-amber-50/70 text-amber-900',
    neutral: 'border-line bg-zinc-50 text-ink-soft',
  }
  return (
    <div className={`flex items-start gap-3 rounded-lg border p-3.5 text-sm ${tones[tone]} ${className}`}>
      {Icon && <Icon className="mt-0.5 h-4 w-4 shrink-0" />}
      <div className="flex-1">
        {title && <p className="font-medium">{title}</p>}
        <div className={title ? 'mt-0.5 opacity-90' : ''}>{children}</div>
      </div>
    </div>
  )
}
