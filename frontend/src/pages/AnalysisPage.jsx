import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { Calculator, Database, FileText, KeyRound, MessageSquarePlus, Sparkles, Trash2, Upload, Zap } from 'lucide-react'
import { usePageMeta } from '../layouts/AppLayout'
import { useActiveDataset } from '../hooks/useActiveDataset'
import { useAiStatus, useAnalysis, useConversation, useConversations, useDataset, useInvalidate } from '../hooks/queries'
import { analysisApi } from '../services/endpoints'
import { useToast } from '../context/ToastContext'
import { quickAnalyses, suggestedQuestions } from '../utils/suggestions'
import { formatNumber, timeAgo } from '../utils/format'
import { Badge, Button, ConfirmDialog, EmptyState, ErrorState, Notice, Skeleton, Spinner } from '../components/ui'
import { DatasetPicker } from '../components/spreadsheet/DatasetPicker'
import { Composer } from '../components/analysis/Composer'
import { Thread } from '../components/analysis/Thread'
import { AnalysisResult } from '../components/analysis/AnalysisResult'

function WorkingPanel({ question }) {
  const steps = ['Reading the dataset schema', 'Interpreting the question into a structured operation', 'Running the calculation with Pandas', 'Writing and checking the explanation']
  return (
    <div className="mx-auto max-w-lg py-16">
      <p className="text-xs font-medium uppercase tracking-wide text-ink-muted">Working on</p>
      <p className="mt-1 text-base font-semibold text-ink">{question}</p>
      <ol className="mt-5 space-y-2.5">
        {steps.map((s, i) => (
          <li key={s} className="flex items-center gap-2.5 text-sm text-ink-soft">
            {i === 0 ? <Spinner className="h-4 w-4 text-brand-600" /> : <span className="h-4 w-4 rounded-full border border-line" />}
            {s}
          </li>
        ))}
      </ol>
    </div>
  )
}

function DatasetContext({ dataset }) {
  const schema = dataset?.active_sheet?.schema_metadata
  if (!schema) return null
  return (
    <details className="group rounded-lg border border-line bg-white">
      <summary className="flex cursor-pointer select-none items-center justify-between px-3 py-2 text-xs text-ink-muted">
        <span>
          <span className="num font-medium text-ink">{formatNumber(dataset.row_count)}</span> rows ·{' '}
          <span className="num font-medium text-ink">{dataset.column_count}</span> columns
          {dataset.sheets?.length > 1 && <> · sheet {dataset.active_sheet.sheet_name}</>}
        </span>
        <span className="text-brand-700 group-open:hidden">Columns</span>
        <span className="hidden text-brand-700 group-open:inline">Hide</span>
      </summary>
      <div className="flex flex-wrap gap-1 border-t border-line p-2.5">
        {schema.columns.map((c) => (
          <span key={c.name} className="rounded bg-zinc-100 px-1.5 py-0.5 text-2xs text-ink-soft" title={c.dtype}>
            {c.name} <span className="text-ink-faint">{c.dtype}</span>
          </span>
        ))}
      </div>
    </details>
  )
}

export default function AnalysisPage() {
  usePageMeta('AI Analysis')
  const toast = useToast()
  const invalidate = useInvalidate()
  const [params, setParams] = useSearchParams()
  const { datasetId, datasets, isLoading: loadingDatasets, select } = useActiveDataset()
  const { data: dataset, isLoading: loadingDataset, error: datasetError } = useDataset(datasetId)
  const { data: ai } = useAiStatus()
  const { data: conversations = [] } = useConversations(datasetId)
  const conversationId = params.get('conversation') ? Number(params.get('conversation')) : null
  const { data: conversation } = useConversation(conversationId)
  const [question, setQuestion] = useState('')
  const [askError, setAskError] = useState(null)
  const [confirmDelete, setConfirmDelete] = useState(false)

  const thread = useMemo(() => conversation?.analyses || [], [conversation])
  const analysisParam = params.get('analysis') ? Number(params.get('analysis')) : null
  const selectedId = analysisParam || thread[thread.length - 1]?.id || null
  const { data: selected, isLoading: loadingSelected } = useAnalysis(selectedId)
  const schema = dataset?.active_sheet?.schema_metadata
  const suggestions = useMemo(() => suggestedQuestions(schema), [schema])
  const quick = useMemo(() => quickAnalyses(schema), [schema])

  const setParam = (updates) => {
    const next = new URLSearchParams(params)
    Object.entries(updates).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)))
    setParams(next, { replace: true })
  }

  useEffect(() => setAskError(null), [datasetId])

  const ask = useMutation({
    mutationFn: (q) => analysisApi.ask({ dataset_id: datasetId, question: q, conversation_id: conversationId || undefined }),
    onSuccess: (a) => {
      setQuestion('')
      setAskError(null)
      setParam({ conversation: a.conversation_id, analysis: a.id })
      invalidate('conversation', 'conversations', 'analyses', 'dashboard')
    },
    onError: (err) => setAskError(err), // the question stays in the box so it can be retried
  })

  const runQuick = useMutation({
    mutationFn: (item) => analysisApi.run({ dataset_id: datasetId, operation: item.operation, save: true, question: item.label }),
    onSuccess: (res) => {
      setParam({ conversation: null, analysis: res.analysis_id })
      invalidate('analyses', 'dashboard')
    },
    onError: (err) => toast.error(err.message),
  })

  const deleteConversation = useMutation({
    mutationFn: () => analysisApi.removeConversation(conversationId),
    onSuccess: () => {
      setConfirmDelete(false)
      setParam({ conversation: null, analysis: null })
      invalidate('conversations', 'analyses', 'dashboard')
      toast.success('Conversation deleted.')
    },
  })

  if (!loadingDatasets && !datasets.length) {
    return (
      <EmptyState
        className="h-full"
        icon={Database}
        title="Upload a dataset to start asking questions"
        description="SheetWise answers questions about your own spreadsheets. Upload a CSV or Excel file first."
        action={
          <Link to="/datasets/upload">
            <Button icon={Upload}>Upload a file</Button>
          </Link>
        }
      />
    )
  }

  const aiEnabled = ai?.ai_enabled
  const showSelected = !ask.isPending && selected

  return (
    <div className="grid min-h-full lg:h-full lg:grid-cols-[400px_minmax(0,1fr)]">
      {/* Question panel */}
      <section className="flex min-h-0 flex-col border-b border-line bg-zinc-50/60 lg:border-b-0 lg:border-r" aria-label="Questions">
        <div className="space-y-2.5 border-b border-line p-3">
          <DatasetPicker datasets={datasets} value={datasetId} onChange={select} />
          {loadingDataset ? <Skeleton className="h-8" /> : <DatasetContext dataset={dataset} />}
          <div className="flex items-center gap-2">
            <select
              aria-label="Conversation"
              className="field h-8 flex-1 py-1 text-xs"
              value={conversationId || ''}
              onChange={(e) => setParam({ conversation: e.target.value || null, analysis: null })}
            >
              <option value="">New conversation</option>
              {conversations.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.title} · {timeAgo(c.updated_at)}
                </option>
              ))}
            </select>
            <Button size="icon" variant="secondary" title="New conversation" aria-label="New conversation" onClick={() => setParam({ conversation: null, analysis: null })}>
              <MessageSquarePlus className="h-4 w-4" />
            </Button>
            {conversationId && (
              <>
                <Button size="icon" variant="secondary" title="Export conversation as PDF" aria-label="Export conversation as PDF" onClick={() => analysisApi.downloadConversationPdf(conversationId).catch((e) => toast.error(e.message))}>
                  <FileText className="h-4 w-4" />
                </Button>
                <Button size="icon" variant="secondary" title="Delete conversation" aria-label="Delete conversation" onClick={() => setConfirmDelete(true)}>
                  <Trash2 className="h-4 w-4" />
                </Button>
              </>
            )}
          </div>
        </div>

        <div className="scroll-thin min-h-[200px] flex-1 overflow-y-auto p-3">
          {datasetError && <ErrorState error={datasetError} />}
          {thread.length === 0 && !ask.isPending ? (
            <div className="space-y-4">
              {aiEnabled !== false && (
                <div>
                  <p className="mb-2 flex items-center gap-1.5 text-xs font-medium text-ink-muted">
                    <Sparkles className="h-3.5 w-3.5" /> Try asking
                  </p>
                  <div className="flex flex-col gap-1.5">
                    {suggestions.map((s) => (
                      <button key={s} onClick={() => setQuestion(s)} disabled={!aiEnabled} className="rounded-md border border-line bg-white px-3 py-2 text-left text-sm text-ink-soft hover:border-brand-300 hover:text-ink disabled:opacity-60">
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <div>
                <p className="mb-2 flex items-center gap-1.5 text-xs font-medium text-ink-muted">
                  <Zap className="h-3.5 w-3.5" /> Quick analyses (no AI needed)
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {quick.map((item) => (
                    <button
                      key={item.label}
                      onClick={() => runQuick.mutate(item)}
                      disabled={runQuick.isPending}
                      className="rounded-full border border-line bg-white px-2.5 py-1 text-xs text-ink-soft hover:border-brand-300 hover:text-ink disabled:opacity-60"
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <Thread analyses={thread} selectedId={selectedId} onSelect={(id) => setParam({ analysis: id })} pendingQuestion={ask.isPending ? ask.variables : null} />
          )}
        </div>

        <div className="space-y-2 border-t border-line bg-white/70 p-3">
          {aiEnabled === false && (
            <Notice tone="warn" icon={KeyRound} title="AI questions aren't configured">
              The server has no GROQ_API_KEY. Uploads, previews, quality reports, charts and quick analyses still work.
            </Notice>
          )}
          {askError && (
            <div role="alert" className="flex items-start justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
              <span>{askError.message}</span>
              <button className="shrink-0 text-xs font-medium underline" onClick={() => ask.mutate(question)} disabled={!question.trim()}>
                Retry
              </button>
            </div>
          )}
          <Composer value={question} onChange={setQuestion} onSubmit={(q) => ask.mutate(q)} loading={ask.isPending} disabled={!datasetId || aiEnabled === false} />
        </div>
      </section>

      {/* Result panel */}
      <section className="scroll-thin min-h-0 lg:overflow-y-auto" aria-label="Result">
        <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6">
          {ask.isPending ? (
            <WorkingPanel question={ask.variables} />
          ) : showSelected ? (
            <AnalysisResult
              key={selected.id}
              analysis={selected}
              onExportCsv={selected.computed_result ? () => analysisApi.downloadCsv(selected.id).catch((e) => toast.error(e.message)) : null}
              onExportPdf={() => analysisApi.downloadPdf(selected.id).catch((e) => toast.error(e.message))}
            />
          ) : selectedId && loadingSelected ? (
            <div className="space-y-3">
              <Skeleton className="h-6 w-2/3" />
              <Skeleton className="h-24" />
              <Skeleton className="h-64" />
            </div>
          ) : (
            <EmptyState
              icon={Calculator}
              title="Answers appear here"
              description="Each answer shows the verified figures, a chart or table, and the exact calculation that produced it."
              action={dataset && <Badge color="zinc">Working with {dataset.name}</Badge>}
              className="py-24"
            />
          )}
        </div>
      </section>

      <ConfirmDialog
        open={confirmDelete}
        onClose={() => setConfirmDelete(false)}
        onConfirm={() => deleteConversation.mutate()}
        loading={deleteConversation.isPending}
        title="Delete this conversation?"
        description="All questions and answers in it will be removed from your history. This can't be undone."
      />
    </div>
  )
}
