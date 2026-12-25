import { useState } from 'react'
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from 'lucide-react'
import { usePreview } from '../../hooks/queries'
import { useDebounce } from '../../hooks/useDebounce'
import { formatCell } from '../../utils/format'
import { Button, ErrorState, Skeleton } from '../ui'

export function DataPreview({ datasetId, sheetId }) {
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState({ by: null, dir: 'asc' })
  const pageSize = 50
  const q = useDebounce(search, 300)
  const { data, isLoading, isFetching, error, refetch } = usePreview(datasetId, {
    sheet_id: sheetId, page, page_size: pageSize, search: q || undefined, sort_by: sort.by || undefined, sort_dir: sort.dir,
  })

  const toggleSort = (col) => {
    setPage(1)
    setSort((s) => (s.by !== col ? { by: col, dir: 'asc' } : s.dir === 'asc' ? { by: col, dir: 'desc' } : { by: null, dir: 'asc' }))
  }

  if (error) return <ErrorState error={error} onRetry={refetch} />

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
          <input
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setPage(1)
            }}
            placeholder="Search all columns"
            aria-label="Search rows"
            className="field pl-8"
          />
        </div>
        {data && (
          <p className="num text-xs text-ink-muted">
            {q ? `${data.filtered_rows.toLocaleString()} matching of ` : ''}
            {data.total_rows.toLocaleString()} rows {isFetching && <span className="ml-1 text-ink-faint">updating...</span>}
          </p>
        )}
      </div>

      <div className="scroll-thin relative max-h-[520px] overflow-auto rounded-lg border border-line bg-white">
        {isLoading ? (
          <div className="space-y-2 p-3">
            {Array.from({ length: 8 }).map((_, i) => (
              <Skeleton key={i} className="h-6 w-full" />
            ))}
          </div>
        ) : (
          <table className="min-w-full text-sm">
            <thead className="sticky top-0 z-10 bg-zinc-50">
              <tr>
                <th scope="col" className="sticky left-0 z-20 w-12 border-b border-r border-line bg-zinc-50 px-2 py-2 text-right text-2xs font-medium text-ink-faint">
                  #
                </th>
                {data.columns.map((c) => (
                  <th key={c.name} scope="col" className="border-b border-line px-3 py-2 text-left">
                    <button onClick={() => toggleSort(c.name)} className="flex items-center gap-1 whitespace-nowrap text-xs font-medium text-ink-soft hover:text-ink" aria-label={`Sort by ${c.name}`}>
                      {c.name}
                      {sort.by === c.name && (sort.dir === 'asc' ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}
                    </button>
                    <span className="block text-2xs font-normal text-ink-faint">{c.dtype}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.rows.length === 0 && (
                <tr>
                  <td colSpan={data.columns.length + 1} className="px-3 py-10 text-center text-sm text-ink-muted">
                    No rows match "{q}".
                  </td>
                </tr>
              )}
              {data.rows.map((row, ri) => (
                <tr key={data.row_numbers[ri]} className="border-b border-line-soft hover:bg-zinc-50/60">
                  <td className="num sticky left-0 border-r border-line bg-white px-2 py-1.5 text-right text-2xs text-ink-faint">{data.row_numbers[ri]}</td>
                  {row.map((v, ci) => (
                    <td key={ci} className={`max-w-[260px] truncate whitespace-nowrap px-3 py-1.5 ${typeof v === 'number' ? 'num text-right' : ''} ${v === null ? 'bg-amber-50/40' : ''}`} title={v === null ? 'Empty' : String(v)}>
                      {v === null ? <span className="text-ink-faint">-</span> : formatCell(v)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {data && data.total_pages > 1 && (
        <div className="flex items-center justify-between">
          <p className="num text-xs text-ink-muted">
            Page {data.page} of {data.total_pages.toLocaleString()}
          </p>
          <div className="flex gap-1">
            <Button size="sm" variant="secondary" icon={ChevronLeft} disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              Previous
            </Button>
            <Button size="sm" variant="secondary" disabled={page >= data.total_pages} onClick={() => setPage((p) => p + 1)}>
              Next <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
