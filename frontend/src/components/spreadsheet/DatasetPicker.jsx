import { Database } from 'lucide-react'

export function DatasetPicker({ datasets, value, onChange, className = '' }) {
  return (
    <div className={`relative ${className}`}>
      <Database className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
      <select
        aria-label="Active dataset"
        value={value ?? ''}
        onChange={(e) => onChange(Number(e.target.value))}
        className="field appearance-none truncate pl-8 pr-8 font-medium"
      >
        {datasets.map((d) => (
          <option key={d.id} value={d.id}>
            {d.name}
          </option>
        ))}
      </select>
      <svg className="pointer-events-none absolute right-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" viewBox="0 0 20 20" fill="none" aria-hidden>
        <path d="M5.5 7.5l4.5 4.5 4.5-4.5" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    </div>
  )
}
