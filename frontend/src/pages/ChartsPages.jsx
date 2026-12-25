import { useRef, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { BarChart3, Image as ImageIcon, Pencil, Plus, RefreshCw, Trash2, Upload } from 'lucide-react'
import { usePageMeta, PageContainer } from '../layouts/AppLayout'
import { useActiveDataset } from '../hooks/useActiveDataset'
import { useChart, useCharts, useDataset, useDeleteChart, useInvalidate } from '../hooks/queries'
import { chartsApi } from '../services/endpoints'
import { useToast } from '../context/ToastContext'
import { exportChartPng, slug } from '../utils/exportPng'
import { formatDate } from '../utils/format'
import { Badge, Button, ConfirmDialog, EmptyState, ErrorState, PageHeader, Skeleton } from '../components/ui'
import { ChartRenderer } from '../components/charts/ChartRenderer'
import { ChartBuilder } from '../components/charts/ChartBuilder'
import { DatasetPicker } from '../components/spreadsheet/DatasetPicker'

export function ChartsPage() {
  usePageMeta('Saved Charts')
  const navigate = useNavigate()
  const toast = useToast()
  const { data: charts, isLoading, error, refetch } = useCharts()
  const del = useDeleteChart()
  const [toDelete, setToDelete] = useState(null)

  return (
    <PageContainer>
      <PageHeader title="Saved Charts" description="Charts are drawn from calculated data and can be reopened or refreshed at any time."
        actions={<Button icon={Plus} onClick={() => navigate('/charts/new')}>New chart</Button>} />
      {error ? (
        <ErrorState error={error} onRetry={refetch} />
      ) : isLoading ? (
        <div className="grid gap-4 md:grid-cols-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-72 rounded-lg" />)}</div>
      ) : !charts.length ? (
        <div className="card">
          <EmptyState icon={BarChart3} title="No saved charts yet" description="Build a chart from any dataset and save it to come back to later."
            action={<Button icon={Plus} onClick={() => navigate('/charts/new')}>Build a chart</Button>} />
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {charts.map((c) => (
            <article key={c.id} className="card flex flex-col">
              <div className="flex items-start justify-between gap-2 border-b border-line px-4 py-3">
                <div className="min-w-0">
                  <Link to={`/charts/${c.id}`} className="block truncate text-sm font-semibold text-ink hover:text-brand-700">{c.title}</Link>
                  <p className="truncate text-xs text-ink-muted">
                    {c.dataset_id ? c.dataset_name : <>{c.dataset_name} <Badge color="zinc">dataset deleted</Badge></>} · {formatDate(c.created_at)}
                  </p>
                </div>
                <Button size="icon" variant="ghost" aria-label={`Delete ${c.title}`} onClick={() => setToDelete(c)}>
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
              <Link to={`/charts/${c.id}`} className="block p-3" aria-label={`Open ${c.title}`}>
                <ChartRenderer chart={c.chart_data} height={220} />
              </Link>
            </article>
          ))}
        </div>
      )}
      <ConfirmDialog open={!!toDelete} onClose={() => setToDelete(null)} loading={del.isPending} title={`Delete "${toDelete?.title}"?`}
        description="The saved chart will be removed. The dataset isn't affected."
        onConfirm={() => del.mutate(toDelete.id, { onSuccess: () => { toast.success('Chart deleted.'); setToDelete(null) } })} />
    </PageContainer>
  )
}

export function ChartBuilderPage() {
  usePageMeta('New chart', [{ to: '/charts', label: 'Saved Charts' }])
  const navigate = useNavigate()
  const toast = useToast()
  const invalidate = useInvalidate()
  const [params] = useSearchParams()
  const fromId = params.get('from')
  const { data: source } = useChart(fromId)
  const { datasetId, datasets, isLoading: loadingDatasets, select } = useActiveDataset()
  const { data: dataset, isLoading } = useDataset(datasetId)
  const [preview, setPreview] = useState(null)
  const [previewError, setPreviewError] = useState(null)

  const previewMut = useMutation({
    mutationFn: (config) => chartsApi.preview({ dataset_id: datasetId, config }),
    onSuccess: (res) => { setPreview(res); setPreviewError(null) },
    onError: (e) => { setPreviewError(e); setPreview(null) },
  })
  const save = useMutation({
    mutationFn: ({ config, title }) => chartsApi.save({ dataset_id: datasetId, title, config }),
    onSuccess: (c) => { invalidate('charts', 'dashboard'); toast.success('Chart saved.'); navigate(`/charts/${c.id}`) },
    onError: (e) => toast.error(e.message),
  })

  if (!loadingDatasets && !datasets.length) {
    return <EmptyState className="h-full" icon={BarChart3} title="Upload a dataset first" description="Charts are built from your uploaded data."
      action={<Link to="/datasets/upload"><Button icon={Upload}>Upload a file</Button></Link>} />
  }
  const initial = source && source.dataset_id === datasetId ? { ...source.chart_configuration, group_column: source.chart_configuration.group_column || '', y_column: source.chart_configuration.y_column || '' } : null

  return (
    <PageContainer wide>
      <PageHeader title={fromId ? 'Edit chart' : 'New chart'} description="Charts are calculated on the server from your full dataset."
        actions={<DatasetPicker datasets={datasets} value={datasetId} onChange={(id) => { setPreview(null); select(id) }} className="w-64" />} />
      {isLoading || !dataset || (fromId && !source) ? (
        <Skeleton className="h-[480px] rounded-lg" />
      ) : (
        <ChartBuilder
          key={`${datasetId}-${dataset.active_sheet?.id}-${initial ? 'edit' : 'new'}`}
          schema={dataset.active_sheet?.schema_metadata}
          initialConfig={initial}
          preview={preview}
          previewing={previewMut.isPending}
          previewError={previewError}
          onPreview={(config) => previewMut.mutate(config)}
          onSave={(config, title) => save.mutate({ config, title })}
          saving={save.isPending}
        />
      )}
    </PageContainer>
  )
}

export function ChartViewPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const invalidate = useInvalidate()
  const chartRef = useRef(null)
  const { data: chart, isLoading, error, refetch } = useChart(id)
  const del = useDeleteChart()
  const [confirm, setConfirm] = useState(false)
  usePageMeta(chart?.title || 'Chart', [{ to: '/charts', label: 'Saved Charts' }])
  const refresh = useMutation({
    mutationFn: () => chartsApi.get(id, true),
    onSuccess: () => { invalidate('chart', 'charts'); toast.success('Chart recalculated from the current data.') },
    onError: (e) => toast.error(e.message),
  })

  if (error) return <PageContainer><ErrorState error={error} onRetry={refetch} /></PageContainer>
  if (isLoading) return <PageContainer><Skeleton className="h-[480px] rounded-lg" /></PageContainer>
  const cfg = chart.chart_configuration

  return (
    <PageContainer>
      <PageHeader title={chart.title} description={`${chart.dataset_name}${cfg.sheet_name ? ` · ${cfg.sheet_name}` : ''} · saved ${formatDate(chart.created_at, { time: true })}`}
        actions={
          <>
            <Button variant="secondary" icon={ImageIcon} onClick={() => exportChartPng(chartRef.current, `${slug(chart.title)}.png`, { title: chart.title })}>PNG</Button>
            {chart.dataset_id && (
              <>
                <Button variant="secondary" icon={RefreshCw} loading={refresh.isPending} onClick={() => refresh.mutate()}>Recalculate</Button>
                <Button variant="secondary" icon={Pencil} onClick={() => navigate(`/charts/new?dataset=${chart.dataset_id}&from=${chart.id}`)}>Edit</Button>
              </>
            )}
            <Button variant="danger-ghost" icon={Trash2} onClick={() => setConfirm(true)}>Delete</Button>
          </>
        } />
      {!chart.dataset_id && <p className="mb-3 text-sm text-ink-muted">The dataset behind this chart was deleted. The saved figures are still shown.</p>}
      <div className="card p-4">
        <ChartRenderer ref={chartRef} chart={chart.chart_data} height={420} />
        {chart.chart_data.notes?.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">{chart.chart_data.notes.map((n) => <Badge key={n} color="amber">{n}</Badge>)}</div>
        )}
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-4 text-sm sm:grid-cols-5">
        {[['Type', cfg.chart_type], ['X-axis', cfg.x_column], ['Y-axis', cfg.y_column || 'row count'], ['Aggregation', cfg.aggregation], ['Split by', cfg.group_column || 'none']].map(([k, v]) => (
          <div key={k}><dt className="text-xs text-ink-muted">{k}</dt><dd className="font-medium capitalize text-ink">{v}</dd></div>
        ))}
      </dl>
      {chart.chart_data.calculation?.length > 0 && (
        <div className="mt-5">
          <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-ink-muted">How this was calculated</h3>
          <ol className="list-decimal space-y-1 pl-5 text-sm text-ink-soft">{chart.chart_data.calculation.map((s, i) => <li key={i}>{s}</li>)}</ol>
        </div>
      )}
      <ConfirmDialog open={confirm} onClose={() => setConfirm(false)} loading={del.isPending} title="Delete this chart?" description="The saved chart will be removed."
        onConfirm={() => del.mutate(chart.id, { onSuccess: () => navigate('/charts') })} />
    </PageContainer>
  )
}
