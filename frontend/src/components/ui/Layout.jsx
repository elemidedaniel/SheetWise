export function PageHeader({ title, description, actions, children }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h1 className="truncate text-xl font-semibold tracking-tight text-ink">{title}</h1>
        {description && <p className="mt-1 text-sm text-ink-muted">{description}</p>}
        {children}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 lg:flex-nowrap">{actions}</div>}
    </div>
  )
}

export function Card({ title, description, actions, children, className = '', bodyClassName = 'p-4', as: Tag = 'section' }) {
  return (
    <Tag className={`card ${className}`}>
      {(title || actions) && (
        <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
          <div className="min-w-0">
            {title && <h2 className="truncate text-sm font-semibold text-ink">{title}</h2>}
            {description && <p className="mt-0.5 text-xs text-ink-muted">{description}</p>}
          </div>
          {actions && <div className="flex shrink-0 items-center gap-1.5">{actions}</div>}
        </div>
      )}
      <div className={bodyClassName}>{children}</div>
    </Tag>
  )
}

export function StatCard({ label, value, icon: Icon, hint }) {
  return (
    <div className="card p-4">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-ink-muted">{label}</p>
        {Icon && <Icon className="h-4 w-4 text-ink-faint" />}
      </div>
      <p className="num mt-2 text-2xl font-semibold tracking-tight text-ink">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-ink-muted">{hint}</p>}
    </div>
  )
}

export function Tabs({ tabs, value, onChange, className = '' }) {
  return (
    <div role="tablist" className={`flex gap-1 border-b border-line ${className}`}>
      {tabs.map((t) => (
        <button
          key={t.value}
          role="tab"
          aria-selected={value === t.value}
          onClick={() => onChange(t.value)}
          className={`-mb-px flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-medium transition-colors ${
            value === t.value ? 'border-brand-600 text-ink' : 'border-transparent text-ink-muted hover:text-ink'
          }`}
        >
          {t.icon && <t.icon className="h-4 w-4" />}
          {t.label}
          {t.count !== undefined && <span className="num rounded bg-zinc-100 px-1.5 text-2xs text-ink-muted">{t.count}</span>}
        </button>
      ))}
    </div>
  )
}

export function Segmented({ options, value, onChange, size = 'sm' }) {
  return (
    <div className="inline-flex rounded-md border border-line bg-zinc-50 p-0.5">
      {options.map((o) => (
        <button
          key={o.value}
          onClick={() => onChange(o.value)}
          aria-pressed={value === o.value}
          title={o.title || o.label}
          className={`flex items-center gap-1.5 rounded px-2.5 ${size === 'sm' ? 'py-1 text-xs' : 'py-1.5 text-sm'} font-medium transition-colors ${
            value === o.value ? 'bg-white text-ink shadow-card' : 'text-ink-muted hover:text-ink'
          }`}
        >
          {o.icon && <o.icon className="h-3.5 w-3.5" />}
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Logo({ className = '', withText = true }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <svg viewBox="0 0 32 32" className="h-7 w-7" aria-hidden>
        <rect width="32" height="32" rx="8" fill="#4F46E5" />
        <path d="M9 21.5h14M9 16h14M9 10.5h8" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
        <circle cx="22" cy="10.5" r="2.2" fill="#A5B4FC" />
      </svg>
      {withText && <span className="text-[15px] font-semibold tracking-tight text-ink">SheetWise</span>}
    </span>
  )
}
