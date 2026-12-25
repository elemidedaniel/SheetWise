import { Link } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Activity, AlertTriangle, Database, FileDown, Lightbulb, RefreshCw, Sparkles, Target, TrendingUp, Upload } from 'lucide-react'
import { usePageMeta, PageContainer } from '../layouts/AppLayout'
import { useActiveDataset } from '../hooks/useActiveDataset'
import { keys, useInsights } from '../hooks/queries'
import { insightsApi } from '../services/endpoints'
import { useToast } from '../context/ToastContext'
import { formatDate, formatFigure, stripUnit } from '../utils/format'
import { Button, EmptyState, ErrorState, PageHeader, Skeleton } from '../components/ui'
import { DatasetPicker } from '../components/spreadsheet/DatasetPicker'

const SECTIONS = [
  { key: 'summary', label: 'Overview', icon: Database },
  { key: 'performance', label: 'Performance', icon: Target },
  { key: 'trend', label: 'Trends', icon: TrendingUp },
  { key: 'pattern', label: 'Patterns and unusual records', icon: Activity },
  { key: 'quality', label: 'Data quality', icon: AlertTriangle },
  { key: 'recommendation', label: 'Recommendations', icon: Lightbulb },
]

function InsightCard({ insight }) {
  const figures = Object.entries(insight.figures || {})
  return (
    <article className="card p-4">
      <h3 className="text-sm font-semibold text-ink">{insight.title}</h3>
      <p className="mt-1 text-sm leading-relaxed text-ink-soft">{insight.detail}</p>
      {figures.length > 0 && (
        <dl className="mt-3 flex flex-wrap gap-x-5 gap-y-2 border-t border-line pt-3">
          {figures.map(([k, v]) => (
            <div key={k}>
              <dt className="text-2xs text-ink-muted">{stripUnit(k)}</dt>
              <dd className="num text-sm font-semibold text-ink">{formatFigure(k, v)}</dd>
            </div>
          ))}
        </dl>
      )}
      {(insight.columns?.length > 0 || insight.period) && (
        <p className="mt-2 text-2xs text-ink-faint">
          {insight.columns?.length > 0 && <>Columns: {insight.columns.join(', ')}</>}
          {insight.period && <> · Period: {insight.period}</>}
        </p>
      )}
    </article>
  )
}

export default function InsightsPage() {
  usePageMeta('Insights')
  const toast = useToast()
  const qc = useQueryClient()
  const { datasetId, datasets, isLoading: loadingDatasets, select } = useActiveDataset()
  const { data, isLoading, error, refetch } = useInsights(datasetId)
  const refresh = useMutation({
    mutationFn: () => insightsApi.refresh(datasetId),
    onSuccess: (res) => qc.setQueryData(keys.insights(datasetId, null), res),
    onError: (e) => toast.error(e.message),
  })

  if (!loadingDatasets && !datasets.length) {
    return (
      <EmptyState className="h-full" icon={Lightbulb} title="No datasets to analyse" description="Upload a dataset and SheetWise will summarise what stands out in it."
        action={<Link to="/datasets/upload"><Button icon={Upload}>Upload a file</Button></Link>} />
    )
  }

  return (
    <PageContainer>
      <PageHeader
        title="Insights"
        description="Findings calculated from your data. Every figure below comes from the same engine as the analysis workspace."
        actions={
          <>
            <DatasetPicker datasets={datasets} value={datasetId} onChange={select} className="w-56" />
            <Button variant="secondary" icon={RefreshCw} loading={refresh.isPending} onClick={() => refresh.mutate()} disabled={!datasetId}>Refresh</Button>
            <Button variant="secondary" icon={FileDown} onClick={() => insightsApi.downloadPdf(datasetId).catch((e) => toast.error(e.message))} disabled={!datasetId}>PDF</Button>
          </>
        }
      />
      {error ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : isLoading || !data ? (
        <div className="grid gap-3 md:grid-cols-2">
          {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-36 rounded-lg" />)}
        </div>
      ) : (
        <div className="space-y-8">
          {data.narrative && (
            <section className="rounded-lg border border-brand-200 bg-brand-50/50 p-4">
              <p className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-brand-800">
                <Sparkles className="h-3.5 w-3.5" /> Summary (AI-written, figures checked)
              </p>
              <p className="text-sm leading-relaxed text-ink">{data.narrative}</p>
            </section>
          )}
          {SECTIONS.map(({ key, label, icon: Icon }) => {
            const items = data.insights.filter((i) => i.category === key)
            if (!items.length) return null
            return (
              <section key={key}>
                <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-ink">
                  <Icon className="h-4 w-4 text-ink-muted" /> {label}
                </h2>
                <div className="grid gap-3 md:grid-cols-2">
                  {items.map((i) => <InsightCard key={i.id} insight={i} />)}
                </div>
              </section>
            )
          })}
          <p className="text-xs text-ink-faint">
            Generated {formatDate(data.generated_at, { time: true })}
            {data.metric && <> · main measure: {data.metric}</>}
            {data.date_column && <> · date column: {data.date_column}</>}
          </p>
        </div>
      )}
    </PageContainer>
  )
}
