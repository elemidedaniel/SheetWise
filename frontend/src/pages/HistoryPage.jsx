import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ExternalLink, History, Search, Trash2 } from 'lucide-react'
import { usePageMeta, PageContainer } from '../layouts/AppLayout'
import { useAnalyses, useAnalysis, useDatasets, useDeleteAnalysis } from '../hooks/queries'
import { useDebounce } from '../hooks/useDebounce'
import { analysisApi } from '../services/endpoints'
import { useToast } from '../context/ToastContext'
import { STATUS_STYLES } from '../constants'
import { formatDate } from '../utils/format'
import { Badge, Button, ConfirmDialog, EmptyState, ErrorState, Modal, PageHeader, SelectField, Skeleton, SkeletonRows } from '../components/ui'
import { AnalysisResult } from '../components/analysis/AnalysisResult'

const PAGE = 25

function groupByDay(items) {
  const groups = []
  for (const a of items) {
    const day = new Date(a.created_at).toDateString()
    const last = groups[groups.length - 1]
    if (last && last.day === day) last.items.push(a)
    else groups.push({ day, label: formatDate(a.created_at), items: [a] })
  }
  return groups
}

export default function HistoryPage() {
  usePageMeta('History')
  const toast = useToast()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [datasetId, setDatasetId] = useState('')
  const [page, setPage] = useState(0)
  const q = useDebounce(search)
  const { data: datasets } = useDatasets({ limit: 200 })
  const { data, isLoading, error, refetch } = useAnalyses({ search: q || undefined, status: status || undefined, dataset_id: datasetId || undefined, limit: PAGE, offset: page * PAGE })
  const openId = params.get('analysis') ? Number(params.get('analysis')) : null
  const { data: open, isLoading: loadingOpen } = useAnalysis(openId)
  const del = useDeleteAnalysis()
  const [toDelete, setToDelete] = useState(null)

  const setOpen = (id) => {
    const next = new URLSearchParams(params)
    id ? next.set('analysis', id) : next.delete('analysis')
    setParams(next, { replace: true })
  }

  return (
    <PageContainer>
      <PageHeader title="History" description="Every question and quick analysis you've run, with its answer and supporting calculation." />
      <div className="mb-4 grid gap-2 sm:grid-cols-[minmax(0,1fr)_180px_220px]">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" />
          <input value={search} onChange={(e) => { setSearch(e.target.value); setPage(0) }} placeholder="Search questions" aria-label="Search questions" className="field pl-8" />
        </div>
        <SelectField aria-label="Status" value={status} onChange={(v) => { setStatus(v); setPage(0) }} placeholder="All statuses"
          options={Object.entries(STATUS_STYLES).map(([k, v]) => ({ value: k, label: v.label }))} />
        <SelectField aria-label="Dataset" value={datasetId} onChange={(v) => { setDatasetId(v); setPage(0) }} placeholder="All datasets"
          options={(datasets?.items || []).map((d) => ({ value: d.id, label: d.name }))} />
      </div>

      {error ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : isLoading ? (
        <SkeletonRows rows={6} />
      ) : !data.items.length ? (
        <div className="card">
          <EmptyState icon={History} title={q || status || datasetId ? 'Nothing matches these filters' : 'No analyses yet'}
            description={q || status || datasetId ? 'Try clearing a filter.' : 'Questions you ask in AI Analysis are saved here automatically.'} />
        </div>
      ) : (
        <div className="space-y-6">
          {groupByDay(data.items).map((g) => (
            <section key={g.day}>
              <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">{g.label}</h2>
              <ul className="card divide-y divide-line">
                {g.items.map((a) => (
                  <li key={a.id} className="group flex items-start gap-3 px-4 py-3 hover:bg-zinc-50/60">
                    <button className="min-w-0 flex-1 text-left" onClick={() => setOpen(a.id)}>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="truncate text-sm font-medium text-ink">{a.question}</span>
                        <Badge color={STATUS_STYLES[a.execution_status]?.badge}>{STATUS_STYLES[a.execution_status]?.label}</Badge>
                      </div>
                      <p className="mt-0.5 line-clamp-2 text-sm text-ink-muted">{a.answer}</p>
                      <p className="mt-1 text-2xs text-ink-faint">
                        {a.dataset_name}{!a.dataset_id && ' (deleted)'} · {formatDate(a.created_at, { time: true })}
                      </p>
                    </button>
                    <Button size="icon" variant="ghost" className="opacity-60 group-hover:opacity-100" aria-label="Delete analysis" onClick={() => setToDelete(a)}>
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </li>
                ))}
              </ul>
            </section>
          ))}
          {data.total > PAGE && (
            <div className="flex items-center justify-between">
              <p className="num text-xs text-ink-muted">{page * PAGE + 1}-{Math.min((page + 1) * PAGE, data.total)} of {data.total}</p>
              <div className="flex gap-1">
                <Button size="sm" variant="secondary" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>Previous</Button>
                <Button size="sm" variant="secondary" disabled={(page + 1) * PAGE >= data.total} onClick={() => setPage((p) => p + 1)}>Next</Button>
              </div>
            </div>
          )}
        </div>
      )}

      <Modal open={!!openId} onClose={() => setOpen(null)} title="Analysis" size="lg"
        footer={open?.dataset_id && open?.conversation_id && (
          <Button variant="secondary" icon={ExternalLink} onClick={() => navigate(`/analysis?dataset=${open.dataset_id}&conversation=${open.conversation_id}&analysis=${open.id}`)}>
            Open in workspace
          </Button>
        )}>
        {loadingOpen || !open ? (
          <div className="space-y-3"><Skeleton className="h-6 w-2/3" /><Skeleton className="h-40" /></div>
        ) : (
          <AnalysisResult key={open.id} analysis={open} compact
            onExportCsv={open.computed_result ? () => analysisApi.downloadCsv(open.id).catch((e) => toast.error(e.message)) : null}
            onExportPdf={() => analysisApi.downloadPdf(open.id).catch((e) => toast.error(e.message))} />
        )}
      </Modal>

      <ConfirmDialog open={!!toDelete} onClose={() => setToDelete(null)} loading={del.isPending} title="Delete this analysis?"
        description={`"${toDelete?.question}" and its result will be removed from your history.`}
        onConfirm={() => del.mutate(toDelete.id, { onSuccess: () => { toast.success('Analysis deleted.'); setToDelete(null); if (openId === toDelete.id) setOpen(null) } })} />
    </PageContainer>
  )
}
