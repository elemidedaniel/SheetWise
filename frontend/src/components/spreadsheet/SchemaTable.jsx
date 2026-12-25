import { DTYPE_LABELS } from '../../constants'
import { formatNumber } from '../../utils/format'
import { Badge } from '../ui'

const DTYPE_COLOR = { number: 'blue', date: 'brand', category: 'green', text: 'zinc', boolean: 'amber', empty: 'red' }

function statsSummary(col) {
  const s = col.stats || {}
  if (col.dtype === 'number' && s.count)
    return (
      <span className="num">
        sum {formatNumber(s.sum)} · mean {formatNumber(s.mean)} · median {formatNumber(s.median)} · range {formatNumber(s.min)} to {formatNumber(s.max)} · std {formatNumber(s.std)}
      </span>
    )
  if (col.dtype === 'date' && s.count) return `${s.min} to ${s.max} (${formatNumber(s.span_days)} days)`
  if (s.top_values?.length)
    return s.top_values
      .slice(0, 3)
      .map((t) => `${t.value} (${formatNumber(t.count)})`)
      .join(', ')
  return '-'
}

export function SchemaTable({ schema }) {
  const cols = schema?.columns || []
  return (
    <div className="scroll-thin overflow-x-auto rounded-lg border border-line bg-white">
      <table className="min-w-full text-sm">
        <thead className="bg-zinc-50">
          <tr className="text-left text-xs font-medium text-ink-muted">
            <th className="border-b border-line px-3 py-2">Column</th>
            <th className="border-b border-line px-3 py-2">Type</th>
            <th className="border-b border-line px-3 py-2 text-right">Missing</th>
            <th className="border-b border-line px-3 py-2 text-right">Distinct</th>
            <th className="border-b border-line px-3 py-2">Statistics</th>
          </tr>
        </thead>
        <tbody>
          {cols.map((c) => (
            <tr key={c.name} className="border-b border-line-soft last:border-0 align-top">
              <td className="whitespace-nowrap px-3 py-2 font-medium text-ink">
                {c.name}
                {c.spec?.identifier && <span className="ml-1.5 text-2xs font-normal text-ink-muted">ID</span>}
              </td>
              <td className="px-3 py-2">
                <Badge color={DTYPE_COLOR[c.dtype]}>{DTYPE_LABELS[c.dtype] || c.dtype}</Badge>
              </td>
              <td className={`num whitespace-nowrap px-3 py-2 text-right ${c.missing ? 'text-amber-700' : 'text-ink-muted'}`}>
                {formatNumber(c.missing)}
                {c.missing > 0 && <span className="ml-1 text-2xs">({c.missing_pct}%)</span>}
              </td>
              <td className="num px-3 py-2 text-right text-ink-soft">{formatNumber(c.unique)}</td>
              <td className="min-w-[280px] px-3 py-2 text-xs text-ink-soft">{statsSummary(c)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
