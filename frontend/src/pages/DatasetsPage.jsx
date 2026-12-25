import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { BarChart3, Eye, FileSpreadsheet, Lightbulb, MessageSquareText, MoreHorizontal, Search, Trash2, Upload } from 'lucide-react'
import { usePageMeta, PageContainer } from '../layouts/AppLayout'
import { useDatasets, useDeleteDataset } from '../hooks/queries'
import { useDebounce } from '../hooks/useDebounce'
import { useToast } from '../context/ToastContext'
import { formatBytes, formatDate, formatNumber } from '../utils/format'
import { Badge, Button, ConfirmDialog, EmptyState, ErrorState, Menu, PageHeader, SkeletonRows } from '../components/ui'

export default function DatasetsPage() {
  usePageMeta('My Datasets')
  const navigate = useNavigate()
  const toast = useToast()
  const [search, setSearch] = useState('')
  const q = useDebounce(search)
  const { data, isLoading, error, refetch } = useDatasets({ search: q || undefined, limit: 200 })
  const del = useDeleteDataset()
  const [toDelete, setToDelete] = useState(null)

  return (
    <PageContainer>
      <PageHeader
        title="My Datasets"
        description="Every file you upload is profiled and checked for quality issues."
        actions={<Button icon={Upload} onClick={() => navigate('/datasets/upload')}>Upload dataset</Button>}
      />
      <div className="relative mb-4 max-w-sm">
        <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search datasets" aria-label="Search datasets" className="field pl-8" />
      </div>

      {error ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : isLoading ? (
        <SkeletonRows rows={5} />
      ) : !data.items.length ? (
        <div className="card">
          <EmptyState
            icon={FileSpreadsheet}
            title={q ? `No datasets match "${q}"` : 'No datasets yet'}
            description={q ? 'Try a different search.' : 'Upload a CSV or Excel file to get started.'}
            action={!q && <Button icon={Upload} onClick={() => navigate('/datasets/upload')}>Upload a file</Button>}
          />
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="scroll-thin overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="bg-zinc-50 text-left text-xs font-medium text-ink-muted">
                <tr>
                  <th className="px-4 py-2.5">Name</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5 text-right">Rows</th>
                  <th className="hidden px-4 py-2.5 text-right sm:table-cell">Columns</th>
                  <th className="hidden px-4 py-2.5 text-right md:table-cell">Size</th>
                  <th className="hidden px-4 py-2.5 md:table-cell">Uploaded</th>
                  <th className="px-4 py-2.5"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.items.map((d) => (
                  <tr key={d.id} className="hover:bg-zinc-50/60">
                    <td className="max-w-[320px] px-4 py-2.5">
                      <Link to={`/datasets/${d.id}`} className="flex items-center gap-2.5">
                        <FileSpreadsheet className={`h-4 w-4 shrink-0 ${d.file_type === 'xlsx' ? 'text-emerald-600' : 'text-sky-600'}`} />
                        <span className="truncate font-medium text-ink hover:text-brand-700">{d.name}</span>
                        {d.parent_dataset_id && <Badge color="brand">cleaned</Badge>}
                        {d.sheets?.length > 1 && <Badge>{d.sheets.length} sheets</Badge>}
                      </Link>
                    </td>
                    <td className="px-4 py-2.5 text-ink-muted">{d.file_type.toUpperCase()}</td>
                    <td className="num px-4 py-2.5 text-right text-ink-soft">{formatNumber(d.row_count)}</td>
                    <td className="num hidden px-4 py-2.5 text-right text-ink-soft sm:table-cell">{d.column_count}</td>
                    <td className="num hidden px-4 py-2.5 text-right text-ink-muted md:table-cell">{formatBytes(d.file_size)}</td>
                    <td className="hidden px-4 py-2.5 text-ink-muted md:table-cell">{formatDate(d.created_at)}</td>
                    <td className="px-4 py-2.5 text-right">
                      <Menu
                        trigger={({ toggle }) => (
                          <Button size="icon" variant="ghost" onClick={toggle} aria-label={`Actions for ${d.name}`}>
                            <MoreHorizontal className="h-4 w-4" />
                          </Button>
                        )}
                        items={[
                          { label: 'Open', icon: Eye, onClick: () => navigate(`/datasets/${d.id}`) },
                          { label: 'Ask questions', icon: MessageSquareText, onClick: () => navigate(`/analysis?dataset=${d.id}`) },
                          { label: 'Insights', icon: Lightbulb, onClick: () => navigate(`/insights?dataset=${d.id}`) },
                          { label: 'Build a chart', icon: BarChart3, onClick: () => navigate(`/charts/new?dataset=${d.id}`) },
                          { divider: true },
                          { label: 'Delete', icon: Trash2, danger: true, onClick: () => setToDelete(d) },
                        ]}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={!!toDelete}
        onClose={() => setToDelete(null)}
        loading={del.isPending}
        title={`Delete "${toDelete?.name}"?`}
        description="The file and its profile will be removed. Past analyses and saved charts stay in your history, marked as from a deleted dataset."
        onConfirm={() =>
          del.mutate(toDelete.id, {
            onSuccess: () => {
              toast.success('Dataset deleted.')
              setToDelete(null)
            },
            onError: (e) => toast.error(e.message),
          })
        }
      />
    </PageContainer>
  )
}
