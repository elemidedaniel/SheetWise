import { useRef, useState } from 'react'
import {
  AlertCircle,
  BarChart3,
  Calculator,
  CheckCircle2,
  Download,
  FileText,
  HelpCircle,
  Image as ImageIcon,
  Lightbulb,
  Sparkles,
  Table2,
} from 'lucide-react'
import { OPERATION_LABELS, STATUS_STYLES } from '../../constants'
import { formatDate, formatFigure, stripUnit } from '../../utils/format'
import { exportChartPng, slug } from '../../utils/exportPng'
import { Badge, Button, Segmented } from '../ui'
import { ChartRenderer } from '../charts/ChartRenderer'
import { ResultTable } from './ResultTable'

export function KeyFigures({ summary }) {
  const entries = Object.entries(summary || {})
  if (!entries.length) return null
  return (
    <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-4">
      {entries.map(([label, value]) => (
        <div key={label} className="rounded-lg border border-line bg-white px-3 py-2.5 shadow-card">
          <dt className="line-clamp-2 text-2xs font-medium uppercase leading-4 tracking-wide text-ink-muted" title={label}>
            {stripUnit(label)}
          </dt>
          <dd className="num mt-0.5 truncate text-[15px] font-semibold text-ink" title={String(value)}>
            {formatFigure(label, value)}
          </dd>
        </div>
      ))}
    </dl>
  )
}

function ListBlock({ icon: Icon, title, items, tone = 'text-ink-soft', note }) {
  if (!items?.length) return null
  return (
    <div>
      <h4 className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-ink">
        <Icon className="h-3.5 w-3.5 text-ink-muted" />
        {title}
        {note && <span className="font-normal text-ink-muted">({note})</span>}
      </h4>
      <ul className={`space-y-1 text-sm ${tone}`}>
        {items.map((t, i) => (
          <li key={i} className="flex gap-2">
            <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-ink-faint" />
            <span>{t}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function CalculationPanel({ operation, result }) {
  return (
    <div className="space-y-3">
      {result?.calculation?.length > 0 && (
        <ol className="space-y-1.5">
          {result.calculation.map((step, i) => (
            <li key={i} className="flex gap-2.5 text-sm text-ink-soft">
              <span className="num flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-zinc-100 text-2xs font-semibold text-ink-muted">{i + 1}</span>
              <span>{step}</span>
            </li>
          ))}
        </ol>
      )}
      {operation && (
        <details className="group rounded-md border border-line bg-zinc-50/70">
          <summary className="cursor-pointer select-none px-3 py-2 text-xs font-medium text-ink-muted hover:text-ink">Structured operation (validated before running)</summary>
          <pre className="scroll-thin overflow-x-auto border-t border-line px-3 py-2 font-mono text-xs text-ink-soft">{JSON.stringify(operation, null, 2)}</pre>
        </details>
      )}
    </div>
  )
}

export function AnalysisResult({ analysis, onExportCsv, onExportPdf, compact = false }) {
  const chartRef = useRef(null)
  const result = analysis.computed_result
  const expl = analysis.ai_explanation || {}
  const op = analysis.structured_operation
  const hasChart = !!result?.chart?.data?.length
  const hasTable = !!result?.table?.rows?.length
  const [view, setView] = useState(hasChart ? 'chart' : 'table')
  const status = STATUS_STYLES[analysis.execution_status] || STATUS_STYLES.failed
  const StatusIcon = analysis.execution_status === 'completed' ? CheckCircle2 : analysis.execution_status === 'clarification' ? HelpCircle : AlertCircle

  return (
    <article className="space-y-5" aria-label="Analysis result">
      <header>
        <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
          <Badge color={status.badge}>
            <StatusIcon className="h-3 w-3" />
            {status.label}
          </Badge>
          {op?.operation && <Badge color="zinc">{OPERATION_LABELS[op.operation] || op.operation}</Badge>}
          {analysis.explanation_source === 'ai' && (
            <Badge color="brand">
              <Sparkles className="h-3 w-3" /> AI explanation, figures checked
            </Badge>
          )}
          {analysis.explanation_source === 'template' && <Badge color="zinc">Standard summary</Badge>}
          <span>{formatDate(analysis.created_at, { time: true })}</span>
        </div>
        <h2 className="mt-2 text-base font-semibold text-ink">{analysis.question}</h2>
      </header>

      <section className="rounded-lg border border-line bg-white p-4 shadow-card">
        <p className="text-[15px] leading-relaxed text-ink">{expl.answer || analysis.error_message || 'No answer was produced.'}</p>
        {analysis.execution_status === 'clarification' && <p className="mt-2 text-xs text-ink-muted">Reply with more detail to continue.</p>}
      </section>

      {result?.summary && Object.keys(result.summary).length > 0 && (
        <section>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-muted">Verified figures</h3>
          <KeyFigures summary={result.summary} />
        </section>
      )}

      {(hasChart || hasTable) && (
        <section className="rounded-lg border border-line bg-white shadow-card">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-3 py-2">
            <Segmented
              value={view}
              onChange={setView}
              options={[
                hasChart && { value: 'chart', label: 'Chart', icon: BarChart3 },
                hasTable && { value: 'table', label: 'Table', icon: Table2 },
              ].filter(Boolean)}
            />
            <div className="flex items-center gap-1">
              {view === 'chart' && hasChart && (
                <Button size="xs" variant="ghost" icon={ImageIcon} onClick={() => exportChartPng(chartRef.current, `${slug(analysis.question)}.png`, { title: analysis.question })}>
                  PNG
                </Button>
              )}
              {onExportCsv && (
                <Button size="xs" variant="ghost" icon={Download} onClick={onExportCsv}>
                  CSV
                </Button>
              )}
              {onExportPdf && (
                <Button size="xs" variant="ghost" icon={FileText} onClick={onExportPdf}>
                  PDF
                </Button>
              )}
            </div>
          </div>
          <div className="p-3">
            {view === 'chart' && hasChart ? <ChartRenderer ref={chartRef} chart={result.chart} height={compact ? 240 : 300} /> : <ResultTable table={result.table} />}
          </div>
        </section>
      )}

      {(expl.findings?.length > 0 || expl.possible_explanations?.length > 0 || expl.recommendations?.length > 0) && (
        <section className="grid gap-4 md:grid-cols-2">
          <ListBlock icon={CheckCircle2} title="Findings" items={expl.findings} />
          <ListBlock icon={HelpCircle} title="Possible explanations" note="not verified" items={expl.possible_explanations} tone="text-ink-muted" />
          <ListBlock icon={Lightbulb} title="Recommendations" items={expl.recommendations} />
        </section>
      )}

      {expl.limitations?.length > 0 && <ListBlock icon={AlertCircle} title="Limitations and notes" items={expl.limitations} tone="text-ink-muted" />}

      {(result?.calculation?.length > 0 || op) && (
        <section>
          <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-ink-muted">
            <Calculator className="h-3.5 w-3.5" /> How this was calculated
          </h3>
          <CalculationPanel operation={op} result={result} />
        </section>
      )}
    </article>
  )
}
