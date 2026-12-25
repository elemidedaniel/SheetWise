import { Link, useNavigate } from 'react-router-dom'
import { BarChart3, CheckCircle2, Circle, Database, FileSpreadsheet, MessageSquareText, Rows3, Upload } from 'lucide-react'
import { usePageMeta, PageContainer } from '../layouts/AppLayout'
import { useDashboard } from '../hooks/queries'
import { STATUS_STYLES } from '../constants'
import { formatNumber, timeAgo } from '../utils/format'
import { Badge, Button, Card, EmptyState, ErrorState, Skeleton, StatCard } from '../components/ui'

function GettingStarted({ stats }) {
  const steps = [
    { done: stats.datasets > 0, label: 'Upload a CSV or Excel file', to: '/datasets/upload' },
    { done: stats.datasets > 0, label: 'Check the data quality report', to: '/datasets' },
    { done: stats.questions_asked > 0, label: 'Ask your first question', to: '/analysis' },
    { done: stats.saved_charts > 0, label: 'Build and save a chart', to: '/charts/new' },
  ]
  const done = steps.filter((s) => s.done).length
  if (done === steps.length) return null
  return (
    <Card title="Getting started" description={`${done} of ${steps.length} done`}>
      <ol className="space-y-1">
        {steps.map((s) => (
          <li key={s.label}>
            <Link to={s.to} className="flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm hover:bg-zinc-50">
              {s.done ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <Circle className="h-4 w-4 text-ink-faint" />}
              <span className={s.done ? 'text-ink-muted line-through' : 'text-ink'}>{s.label}</span>
            </Link>
          </li>
        ))}
      </ol>
    </Card>
  )
}

export default function DashboardPage() {
  usePageMeta('Dashboard')
  const navigate = useNavigate()
  const { data, isLoading, error, refetch } = useDashboard()

  if (error) return <PageContainer><ErrorState error={error} onRetry={refetch} /></PageContainer>

  const firstName = data?.user?.full_name?.split(' ')[0]
  const stats = data?.stats

  return (
    <PageContainer>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-ink">{isLoading ? <Skeleton className="h-7 w-48" /> : `Welcome back, ${firstName}`}</h1>
          <p className="mt-1 text-sm text-ink-muted">Here is where your data and analyses stand.</p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" icon={MessageSquareText} onClick={() => navigate('/analysis')}>
            Ask a question
          </Button>
          <Button icon={Upload} onClick={() => navigate('/datasets/upload')}>
            Upload data
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {isLoading ? (
          Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-[92px] rounded-lg" />)
        ) : (
          <>
            <StatCard label="Datasets" value={formatNumber(stats.datasets)} icon={Database} />
            <StatCard label="Analyses completed" value={formatNumber(stats.analyses)} icon={MessageSquareText} hint={`${formatNumber(stats.questions_asked)} questions asked`} />
            <StatCard label="Saved charts" value={formatNumber(stats.saved_charts)} icon={BarChart3} />
            <StatCard label="Rows uploaded" value={formatNumber(stats.rows_analyzed)} icon={Rows3} />
          </>
        )}
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-4">
          <Card title="Recent datasets" actions={<Link to="/datasets" className="text-xs font-medium text-brand-600 hover:text-brand-700">View all</Link>} bodyClassName="p-0">
            {isLoading ? (
              <div className="space-y-2 p-4"><Skeleton className="h-10" /><Skeleton className="h-10" /></div>
            ) : data.recent_datasets.length === 0 ? (
              <EmptyState icon={FileSpreadsheet} title="No datasets yet" description="Upload a CSV or Excel file to see its profile and quality report." action={<Button size="sm" icon={Upload} onClick={() => navigate('/datasets/upload')}>Upload a file</Button>} />
            ) : (
              <ul className="divide-y divide-line">
                {data.recent_datasets.map((d) => (
                  <li key={d.id}>
                    <Link to={`/datasets/${d.id}`} className="flex items-center gap-3 px-4 py-2.5 hover:bg-zinc-50">
                      <FileSpreadsheet className={`h-5 w-5 shrink-0 ${d.file_type === 'xlsx' ? 'text-emerald-600' : 'text-sky-600'}`} />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium text-ink">{d.name}</p>
                        <p className="num text-xs text-ink-muted">
                          {formatNumber(d.row_count)} rows · {d.column_count} columns · {d.file_type.toUpperCase()}
                        </p>
                      </div>
                      <span className="text-xs text-ink-faint">{timeAgo(d.created_at)}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Recent analysis activity" actions={<Link to="/history" className="text-xs font-medium text-brand-600 hover:text-brand-700">History</Link>} bodyClassName="p-0">
            {isLoading ? (
              <div className="space-y-2 p-4"><Skeleton className="h-12" /><Skeleton className="h-12" /></div>
            ) : data.recent_analyses.length === 0 ? (
              <EmptyState icon={MessageSquareText} title="No questions asked yet" description="Ask something like 'Which region performed best?' and the answer will show up here." />
            ) : (
              <ul className="divide-y divide-line">
                {data.recent_analyses.map((a) => (
                  <li key={a.id}>
                    <Link
                      to={a.dataset_id ? `/analysis?dataset=${a.dataset_id}${a.conversation_id ? `&conversation=${a.conversation_id}` : ''}&analysis=${a.id}` : `/history?analysis=${a.id}`}
                      className="block px-4 py-3 hover:bg-zinc-50"
                    >
                      <div className="flex items-center gap-2">
                        <p className="min-w-0 flex-1 truncate text-sm font-medium text-ink">{a.question}</p>
                        <Badge color={STATUS_STYLES[a.status]?.badge}>{STATUS_STYLES[a.status]?.label}</Badge>
                      </div>
                      <p className="mt-0.5 line-clamp-1 text-xs text-ink-muted">{a.answer}</p>
                      <p className="mt-0.5 text-2xs text-ink-faint">
                        {a.dataset_name} · {timeAgo(a.created_at)}
                      </p>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        <div className="space-y-4">
          {stats && <GettingStarted stats={stats} />}
          {data && !data.ai_enabled && (
            <Card title="AI questions are off">
              <p className="text-sm text-ink-muted">
                This server has no Groq API key, so natural-language questions are disabled. Uploading, profiling, quality checks, charts and quick analyses all work without it.
              </p>
            </Card>
          )}
          <Card title="How answers are produced">
            <ol className="space-y-2 text-sm text-ink-soft">
              <li>1. The AI turns your question into a structured operation.</li>
              <li>2. SheetWise checks it against your real columns.</li>
              <li>3. Pandas does the arithmetic on your data.</li>
              <li>4. The AI explains the result, and every number it writes is checked against the calculation.</li>
            </ol>
          </Card>
        </div>
      </div>
    </PageContainer>
  )
}
