import { useState } from 'react'
import { CheckCircle2, FileDown, Wand2 } from 'lucide-react'
import { SEVERITY_STYLES } from '../../constants'
import { formatNumber } from '../../utils/format'
import { Badge, Button } from '../ui'

function ScoreRing({ score }) {
  const color = score >= 85 ? '#10B981' : score >= 65 ? '#F59E0B' : '#EF4444'
  const r = 22
  const c = 2 * Math.PI * r
  return (
    <div className="relative h-14 w-14 shrink-0" aria-label={`Quality score ${score} out of 100`}>
      <svg viewBox="0 0 56 56" className="h-14 w-14 -rotate-90">
        <circle cx="28" cy="28" r={r} fill="none" stroke="#F0F0F2" strokeWidth="5" />
        <circle cx="28" cy="28" r={r} fill="none" stroke={color} strokeWidth="5" strokeDasharray={c} strokeDashoffset={c * (1 - score / 100)} strokeLinecap="round" />
      </svg>
      <span className="num absolute inset-0 flex items-center justify-center text-sm font-semibold text-ink">{score}</span>
    </div>
  )
}

function Example({ ex }) {
  if (ex.variants) return <span>{ex.variants.map((v) => `"${v.value}" (${v.count})`).join(' / ')}</span>
  return <span>{Object.entries(ex).map(([k, v]) => `${k} ${v}`).join(', ')}</span>
}

export function QualityReport({ report, onApply, applying, onDownloadPdf }) {
  const [selected, setSelected] = useState({})
  const s = report?.summary || {}
  const issues = report?.issues || []
  const fixable = issues.filter((i) => i.suggestion)
  const chosen = fixable.filter((i) => selected[i.id])

  return (
    <div className="space-y-4">
      <div className="card flex flex-col gap-4 p-4 sm:flex-row sm:items-center">
        <ScoreRing score={s.score ?? 0} />
        <div className="grid flex-1 grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ['Missing cells', `${formatNumber(s.missing_cells)} (${s.missing_pct ?? 0}%)`],
            ['Duplicate rows', formatNumber(s.duplicate_rows)],
            ['Issues', formatNumber(issues.length)],
            ['High / medium', `${s.issues_by_severity?.high ?? 0} / ${s.issues_by_severity?.medium ?? 0}`],
          ].map(([l, v]) => (
            <div key={l}>
              <p className="text-xs text-ink-muted">{l}</p>
              <p className="num text-sm font-semibold text-ink">{v}</p>
            </div>
          ))}
        </div>
        {onDownloadPdf && (
          <Button variant="secondary" size="sm" icon={FileDown} onClick={onDownloadPdf}>
            PDF report
          </Button>
        )}
      </div>

      {issues.length === 0 ? (
        <div className="card flex items-center gap-3 p-4 text-sm text-ink-soft">
          <CheckCircle2 className="h-5 w-5 text-emerald-600" /> No data quality issues found.
        </div>
      ) : (
        <ul className="space-y-2">
          {issues.map((issue) => {
            const sev = SEVERITY_STYLES[issue.severity]
            return (
              <li key={issue.id} className="card flex gap-3 p-3.5">
                {issue.suggestion ? (
                  <input
                    type="checkbox"
                    className="mt-1 h-4 w-4 rounded border-line text-brand-600 focus:ring-brand-500"
                    checked={!!selected[issue.id]}
                    onChange={(e) => setSelected((x) => ({ ...x, [issue.id]: e.target.checked }))}
                    aria-label={`Select fix: ${issue.suggestion.label}`}
                  />
                ) : (
                  <span className={`mt-2 h-2 w-2 shrink-0 rounded-full ${sev.dot}`} />
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-medium text-ink">{issue.title}</p>
                    <Badge color={sev.badge}>{sev.label}</Badge>
                  </div>
                  <p className="mt-0.5 text-sm text-ink-muted">{issue.description}</p>
                  {issue.examples?.length > 0 && (
                    <p className="mt-1 truncate text-xs text-ink-faint">
                      Examples:{' '}
                      {issue.examples.slice(0, 4).map((ex, i) => (
                        <span key={i}>
                          {i > 0 && '; '}
                          <Example ex={ex} />
                        </span>
                      ))}
                    </p>
                  )}
                  {issue.suggestion && <p className="mt-1 text-xs font-medium text-brand-700">Suggested fix: {issue.suggestion.label}</p>}
                </div>
              </li>
            )
          })}
        </ul>
      )}

      {fixable.length > 0 && onApply && (
        <div className="sticky bottom-0 flex flex-col gap-2 rounded-lg border border-line bg-white/95 p-3 shadow-pop backdrop-blur sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs text-ink-muted">
            Fixes create a new cleaned copy of this dataset. Your original upload stays unchanged.
          </p>
          <Button icon={Wand2} disabled={!chosen.length} loading={applying} onClick={() => onApply(chosen.map((i) => i.suggestion))}>
            Apply {chosen.length || ''} fix{chosen.length === 1 ? '' : 'es'}
          </Button>
        </div>
      )}
    </div>
  )
}
