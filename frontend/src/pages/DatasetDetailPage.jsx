import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { BarChart3, Columns3, Lightbulb, MessageSquareText, Pencil, ShieldCheck, Table2, Trash2 } from 'lucide-react'
import { usePageMeta, PageContainer } from '../layouts/AppLayout'
import { useDataset, useDeleteDataset, useInvalidate } from '../hooks/queries'
import { datasetsApi } from '../services/endpoints'
import { useToast } from '../context/ToastContext'
import { formatBytes, formatDate, formatNumber } from '../utils/format'
import { Button, ConfirmDialog, ErrorState, Modal, Notice, SelectField, Skeleton, Tabs, TextField } from '../components/ui'
import { DataPreview } from '../components/spreadsheet/DataPreview'
import { SchemaTable } from '../components/spreadsheet/SchemaTable'
import { QualityReport } from '../components/quality/QualityReport'

function Meta({ label, children }) {
  return (
    <div>
      <dt className="text-2xs font-medium uppercase tracking-wide text-ink-muted">{label}</dt>
      <dd className="num mt-0.5 truncate text-sm text-ink">{children}</dd>
    </div>
  )
}

export default function DatasetDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const toast = useToast()
  const invalidate = useInvalidate()
  const { data: d, isLoading, error, refetch } = useDataset(id)
  const [tab, setTab] = useState('preview')
  const [renaming, setRenaming] = useState(false)
  const [name, setName] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(false)
  const del = useDeleteDataset()
  usePageMeta(d?.name || 'Dataset', [{ to: '/datasets', label: 'My Datasets' }])

  const update = useMutation({
    mutationFn: (body) => datasetsApi.update(id, body),
    onSuccess: () => {
      invalidate('dataset', 'datasets', 'preview', 'insights')
      setRenaming(false)
    },
    onError: (e) => toast.error(e.message),
  })
  const corrections = useMutation({
    mutationFn: (actions) => datasetsApi.applyCorrections(id, { sheet_id: d.active_sheet?.id, actions }),
    onSuccess: (res) => {
      invalidate('datasets', 'dashboard')
      toast.success(`Created "${res.dataset.name}". ${res.applied.join(' ')}`)
      navigate(`/datasets/${res.dataset.id}`)
    },
    onError: (e) => toast.error(e.message),
  })

  if (error) return <PageContainer><ErrorState error={error} onRetry={refetch} /></PageContainer>
  if (isLoading)
    return (
      <PageContainer wide>
        <Skeleton className="h-7 w-64" />
        <Skeleton className="mt-4 h-16" />
        <Skeleton className="mt-6 h-96" />
      </PageContainer>
    )

  const sheet = d.active_sheet
  const schema = sheet?.schema_metadata
  const report = sheet?.quality_report
  const issueCount = report?.issues?.length ?? 0

  return (
    <PageContainer wide>
      <div className="mb-5 flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h1 className="truncate text-xl font-semibold tracking-tight text-ink">{d.name}</h1>
            <button onClick={() => { setName(d.name); setRenaming(true) }} className="rounded p-1 text-ink-faint hover:bg-zinc-100 hover:text-ink" aria-label="Rename dataset">
              <Pencil className="h-3.5 w-3.5" />
            </button>
          </div>
          <p className="mt-0.5 truncate text-sm text-ink-muted">{d.original_filename}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button icon={MessageSquareText} onClick={() => navigate(`/analysis?dataset=${d.id}`)}>Ask questions</Button>
          <Button variant="secondary" icon={Lightbulb} onClick={() => navigate(`/insights?dataset=${d.id}`)}>Insights</Button>
          <Button variant="secondary" icon={BarChart3} onClick={() => navigate(`/charts/new?dataset=${d.id}`)}>Chart</Button>
          <Button variant="ghost" size="icon" onClick={() => setConfirmDelete(true)} aria-label="Delete dataset">
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>

      <dl className="card mb-5 grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 lg:grid-cols-6">
        <Meta label="Rows">{formatNumber(d.row_count)}</Meta>
        <Meta label="Columns">{d.column_count}</Meta>
        <Meta label="File size">{formatBytes(d.file_size)}</Meta>
        <Meta label="Uploaded">{formatDate(d.created_at, { time: true })}</Meta>
        <Meta label="Duplicate rows">{formatNumber(report?.summary?.duplicate_rows)}</Meta>
        <div>
          {d.sheets.length > 1 ? (
            <SelectField
              label="Worksheet"
              value={d.active_sheet_id}
              onChange={(v) => update.mutate({ active_sheet_id: Number(v) })}
              options={d.sheets.map((s) => ({ value: s.id, label: `${s.sheet_name} (${formatNumber(s.row_count)} rows)` }))}
            />
          ) : (
            <Meta label="Worksheet">{sheet?.sheet_name}</Meta>
          )}
        </div>
      </dl>

      {schema?.skipped_sheets?.length > 0 && (
        <Notice tone="neutral" className="mb-4">
          Skipped sheets: {schema.skipped_sheets.map((s) => `${s.sheet} (${s.reason})`).join('; ')}
        </Notice>
      )}
      {d.parent_dataset_id && (
        <Notice tone="info" className="mb-4">
          This is a cleaned copy. The original dataset is unchanged.
        </Notice>
      )}

      <Tabs
        className="mb-4"
        value={tab}
        onChange={setTab}
        tabs={[
          { value: 'preview', label: 'Preview', icon: Table2 },
          { value: 'columns', label: 'Columns', icon: Columns3, count: d.column_count },
          { value: 'quality', label: 'Data quality', icon: ShieldCheck, count: issueCount },
        ]}
      />

      {tab === 'preview' && <DataPreview datasetId={d.id} sheetId={sheet?.id} />}
      {tab === 'columns' && <SchemaTable schema={schema} />}
      {tab === 'quality' && (
        <QualityReport
          report={report}
          onApply={(actions) => corrections.mutate(actions)}
          applying={corrections.isPending}
          onDownloadPdf={() => datasetsApi.downloadQualityPdf(d.id, sheet?.id).catch((e) => toast.error(e.message))}
        />
      )}

      <Modal
        open={renaming}
        onClose={() => setRenaming(false)}
        title="Rename dataset"
        size="sm"
        footer={
          <>
            <Button variant="secondary" onClick={() => setRenaming(false)}>Cancel</Button>
            <Button onClick={() => update.mutate({ name })} loading={update.isPending} disabled={!name.trim()}>Save</Button>
          </>
        }
      >
        <TextField label="Name" value={name} maxLength={255} onChange={(e) => setName(e.target.value)} autoFocus />
      </Modal>

      <ConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        loading={del.isPending}
        title={`Delete "${d.name}"?`}
        description="The file and its profile will be removed. Past analyses and saved charts stay in your history."
        onConfirm={() =>
          del.mutate(d.id, {
            onSuccess: () => {
              toast.success('Dataset deleted.')
              navigate('/datasets')
            },
          })
        }
      />
    </PageContainer>
  )
}
