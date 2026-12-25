import { formatCell } from '../../utils/format'

export function ResultTable({ table, maxHeight = 360 }) {
  if (!table?.rows?.length) return <p className="py-6 text-center text-sm text-ink-muted">No rows to show.</p>
  const numericCols = table.columns.map((_, i) => table.rows.every((r) => r[i] === null || typeof r[i] === 'number'))
  return (
    <div>
      <div className="scroll-thin overflow-auto rounded-md border border-line" style={{ maxHeight }}>
        <table className="min-w-full text-sm">
          <thead className="sticky top-0 z-10 bg-zinc-50">
            <tr>
              {table.columns.map((c, i) => (
                <th key={c} scope="col" className={`whitespace-nowrap border-b border-line px-3 py-2 text-xs font-medium text-ink-muted ${numericCols[i] ? 'text-right' : 'text-left'}`}>
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row, ri) => (
              <tr key={ri} className="border-b border-line-soft last:border-0 hover:bg-zinc-50/60">
                {row.map((v, ci) => (
                  <td key={ci} className={`whitespace-nowrap px-3 py-1.5 ${numericCols[ci] ? 'num text-right' : 'text-left'} ${v === null ? 'text-ink-faint' : 'text-ink'}`}>
                    {v === null ? '-' : formatCell(v)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.truncated && (
        <p className="mt-2 text-xs text-ink-muted">
          Showing {table.rows.length.toLocaleString()} of {table.total_rows.toLocaleString()} rows. Export to CSV for the full table.
        </p>
      )}
    </div>
  )
}
