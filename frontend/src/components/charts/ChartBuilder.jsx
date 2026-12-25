import { useEffect, useMemo, useRef, useState } from 'react'
import { Image as ImageIcon, Save, Wand2 } from 'lucide-react'
import { AGGREGATIONS, CHART_TYPES, GRANULARITIES } from '../../constants'
import { useDebounce } from '../../hooks/useDebounce'
import { exportChartPng, slug } from '../../utils/exportPng'
import { pickDate, pickDimension, pickMetric } from '../../utils/suggestions'
import { Badge, Button, EmptyState, ErrorState, SelectField, Spinner, TextField } from '../ui'
import { ChartRenderer } from './ChartRenderer'

export function defaultConfig(schema) {
  const date = pickDate(schema)
  const dim = pickDimension(schema)
  const metric = pickMetric(schema)
  return {
    chart_type: dim ? 'bar' : date ? 'line' : 'bar',
    x_column: dim || date || schema?.columns?.[0]?.name || '',
    y_column: metric || '',
    aggregation: metric ? 'sum' : 'count',
    group_column: '',
    granularity: 'month',
    limit: 20,
    sort: 'desc',
    title: '',
  }
}

export function toApiConfig(cfg) {
  return {
    chart_type: cfg.chart_type,
    x_column: cfg.x_column,
    y_column: cfg.aggregation === 'count' ? null : cfg.y_column || null,
    aggregation: cfg.aggregation,
    group_column: cfg.chart_type === 'pie' || cfg.chart_type === 'scatter' ? null : cfg.group_column || null,
    granularity: cfg.granularity,
    limit: Number(cfg.limit) || 20,
    sort: cfg.sort,
    title: cfg.title || null,
  }
}

export function ChartBuilder({ schema, initialConfig, preview, onPreview, previewing, previewError, onSave, saving }) {
  const [cfg, setCfg] = useState(() => initialConfig || defaultConfig(schema))
  const [title, setTitle] = useState(initialConfig?.title || '')
  const chartRef = useRef(null)
  const debounced = useDebounce(cfg, 250)
  const columns = schema?.columns || []
  const xType = columns.find((c) => c.name === cfg.x_column)?.dtype
  const numeric = columns.filter((c) => c.dtype === 'number')
  const groupable = columns.filter((c) => ['category', 'boolean'].includes(c.dtype) && c.name !== cfg.x_column)
  const set = (patch) => setCfg((c) => ({ ...c, ...patch }))

  useEffect(() => {
    if (debounced.x_column && (debounced.aggregation === 'count' || debounced.y_column)) onPreview(toApiConfig(debounced))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(debounced)])

  const autoTitle = useMemo(() => {
    const agg = AGGREGATIONS.find((a) => a.value === cfg.aggregation)?.label
    if (cfg.chart_type === 'scatter') return `${cfg.y_column} vs ${cfg.x_column}`
    return cfg.aggregation === 'count' ? `Rows by ${cfg.x_column}` : `${agg} of ${cfg.y_column} by ${cfg.x_column}`
  }, [cfg])

  const xOptions = columns.filter((c) => c.dtype !== 'empty').map((c) => ({ value: c.name, label: `${c.name} (${c.dtype})` }))

  return (
    <div className="grid gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
      <aside className="card space-y-3.5 p-4" aria-label="Chart settings">
        <div>
          <span className="label">Chart type</span>
          <div className="grid grid-cols-3 gap-1">
            {CHART_TYPES.map((t) => (
              <button key={t.value} onClick={() => set({ chart_type: t.value })} aria-pressed={cfg.chart_type === t.value}
                className={`rounded-md border px-2 py-1.5 text-xs font-medium ${cfg.chart_type === t.value ? 'border-brand-500 bg-brand-50 text-brand-700' : 'border-line text-ink-soft hover:bg-zinc-50'}`}>
                {t.label}
              </button>
            ))}
          </div>
        </div>
        <SelectField label="X-axis" value={cfg.x_column} onChange={(v) => set({ x_column: v })} options={xOptions} />
        {xType === 'date' && cfg.chart_type !== 'scatter' && (
          <SelectField label="Group dates by" value={cfg.granularity} onChange={(v) => set({ granularity: v })} options={GRANULARITIES} />
        )}
        {cfg.chart_type !== 'scatter' && (
          <SelectField label="Aggregation" value={cfg.aggregation} onChange={(v) => set({ aggregation: v })} options={AGGREGATIONS} />
        )}
        {(cfg.chart_type === 'scatter' || cfg.aggregation !== 'count') && (
          <SelectField label="Y-axis" value={cfg.y_column} onChange={(v) => set({ y_column: v })} placeholder="Choose a column"
            options={(cfg.aggregation === 'nunique' ? columns : numeric).map((c) => ({ value: c.name, label: c.name }))} />
        )}
        {!['pie', 'scatter'].includes(cfg.chart_type) && (
          <SelectField label="Split by (optional)" value={cfg.group_column} onChange={(v) => set({ group_column: v })} placeholder="None"
            options={groupable.map((c) => ({ value: c.name, label: c.name }))} />
        )}
        {xType !== 'date' && cfg.chart_type !== 'scatter' && (
          <div className="grid grid-cols-2 gap-2">
            <SelectField label="Sort" value={cfg.sort} onChange={(v) => set({ sort: v })} options={[{ value: 'desc', label: 'Largest first' }, { value: 'asc', label: 'Smallest first' }, { value: 'x', label: 'By label' }]} />
            <SelectField label="Show" value={String(cfg.limit)} onChange={(v) => set({ limit: Number(v) })} options={[5, 10, 20, 50, 100].map((n) => ({ value: String(n), label: `Top ${n}` }))} />
          </div>
        )}
        {preview?.recommended_types?.length > 0 && (
          <div className="rounded-md bg-zinc-50 p-2.5">
            <p className="mb-1.5 flex items-center gap-1 text-2xs font-semibold uppercase tracking-wide text-ink-muted">
              <Wand2 className="h-3 w-3" /> Suggested for these columns
            </p>
            <div className="flex flex-wrap gap-1">
              {preview.recommended_types.map((r) => (
                <button key={r.type} title={r.reason} onClick={() => set({ chart_type: r.type })} className="rounded border border-line bg-white px-2 py-0.5 text-xs capitalize text-ink-soft hover:border-brand-300">
                  {r.type}
                </button>
              ))}
            </div>
          </div>
        )}
      </aside>

      <section className="card flex min-w-0 flex-col" aria-label="Chart preview">
        <div className="flex flex-col gap-2 border-b border-line p-3 sm:flex-row sm:items-end">
          <TextField className="flex-1" label="Title" placeholder={autoTitle} value={title} maxLength={120} onChange={(e) => setTitle(e.target.value)} />
          <div className="flex gap-2">
            <Button variant="secondary" icon={ImageIcon} disabled={!preview} onClick={() => exportChartPng(chartRef.current, `${slug(title || autoTitle)}.png`, { title: title || autoTitle })}>PNG</Button>
            {onSave && (
              <Button icon={Save} loading={saving} disabled={!preview || previewError} onClick={() => onSave({ ...toApiConfig(cfg), title: title || autoTitle }, title || autoTitle)}>
                Save chart
              </Button>
            )}
          </div>
        </div>
        <div className="relative flex-1 p-4">
          {previewing && (
            <div className="absolute right-4 top-4 z-10"><Spinner /></div>
          )}
          {previewError ? (
            <ErrorState title="Can't draw this chart" error={previewError} />
          ) : preview ? (
            <>
              <h3 className="mb-3 text-sm font-semibold text-ink">{title || autoTitle}</h3>
              <ChartRenderer ref={chartRef} chart={preview.data} height={380} />
              {preview.notes?.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {preview.notes.map((n) => <Badge key={n} color="amber">{n}</Badge>)}
                </div>
              )}
            </>
          ) : (
            <EmptyState title="Pick columns to draw a chart" description="The preview updates as you change the settings." />
          )}
        </div>
      </section>
    </div>
  )
}

