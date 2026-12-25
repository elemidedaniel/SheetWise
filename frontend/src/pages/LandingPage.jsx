import { Link } from 'react-router-dom'
import { ArrowRight, BarChart3, Calculator, CheckCircle2, FileSpreadsheet, LineChart, MessageSquareText, ShieldCheck, Sparkles, Upload } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { Button, Logo } from '../components/ui'
import { KeyFigures, CalculationPanel } from '../components/analysis/AnalysisResult'
import { ChartRenderer } from '../components/charts/ChartRenderer'
import { previewAnalysis, previewMonthly } from '../components/landing/previewData'

function ProductPreview() {
  const a = previewAnalysis
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-white shadow-pop" aria-label="Product preview using sample data">
      <div className="flex items-center gap-1.5 border-b border-line bg-zinc-50 px-4 py-2.5">
        <span className="h-2.5 w-2.5 rounded-full bg-zinc-300" />
        <span className="h-2.5 w-2.5 rounded-full bg-zinc-300" />
        <span className="h-2.5 w-2.5 rounded-full bg-zinc-300" />
        <span className="ml-3 text-xs text-ink-muted">AI Analysis · retail_sales.csv · 1,599 rows</span>
      </div>
      <div className="grid md:grid-cols-[280px_minmax(0,1fr)]">
        <div className="hidden space-y-3 border-r border-line bg-zinc-50/60 p-4 md:block">
          <div className="flex justify-end">
            <p className="rounded-lg rounded-br-sm bg-brand-600 px-3 py-2 text-sm text-white">{a.question}</p>
          </div>
          <div className="rounded-lg rounded-bl-sm border border-brand-300 bg-brand-50/60 px-3 py-2 text-sm text-ink-soft ring-1 ring-brand-200">
            {a.ai_explanation.answer}
          </div>
          <div className="flex justify-end">
            <p className="rounded-lg rounded-br-sm bg-brand-600 px-3 py-2 text-sm text-white">Show sales by month</p>
          </div>
          <div className="rounded-lg border border-line bg-white p-2">
            <ChartRenderer chart={previewMonthly} height={120} />
          </div>
        </div>
        <div className="space-y-4 p-4 sm:p-5">
          <div>
            <p className="flex items-center gap-1.5 text-xs font-medium text-brand-700">
              <Sparkles className="h-3.5 w-3.5" /> AI explanation, figures checked
            </p>
            <p className="mt-1.5 text-sm leading-relaxed text-ink">{a.ai_explanation.answer}</p>
          </div>
          <KeyFigures summary={a.computed_result.summary} />
          <div className="rounded-lg border border-line p-2">
            <ChartRenderer chart={a.computed_result.chart} height={190} />
          </div>
          <div>
            <p className="mb-1.5 flex items-center gap-1.5 text-2xs font-semibold uppercase tracking-wide text-ink-muted">
              <Calculator className="h-3.5 w-3.5" /> How this was calculated
            </p>
            <CalculationPanel result={a.computed_result} />
          </div>
        </div>
      </div>
    </div>
  )
}

const FEATURES = [
  { icon: MessageSquareText, title: 'Ask in plain language', text: 'Totals, rankings, comparisons between months, trends by product. No formulas or SQL.' },
  { icon: Calculator, title: 'Numbers you can check', text: 'Every figure is calculated with Pandas on your data, and each answer shows the steps that produced it.' },
  { icon: ShieldCheck, title: 'Data quality first', text: 'Missing values, duplicates, inconsistent labels and odd values are flagged the moment you upload.' },
  { icon: BarChart3, title: 'Charts from real data', text: 'Bar, line, area, pie and scatter charts, with suggestions for the columns you pick. Save them or export PNG.' },
  { icon: LineChart, title: 'Insights with evidence', text: 'Automatic findings on performance, trends and unusual records, each with the figures behind it.' },
  { icon: FileSpreadsheet, title: 'CSV and Excel', text: 'Multi-sheet workbooks, messy headers, currency symbols and mixed date formats are handled.' },
]

export default function LandingPage() {
  const { isAuthenticated } = useAuth()
  return (
    <div className="min-h-screen bg-white">
      <header className="sticky top-0 z-30 border-b border-line/70 bg-white/85 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Logo />
          <nav className="hidden items-center gap-6 text-sm text-ink-muted md:flex">
            <a href="#features" className="hover:text-ink">Features</a>
            <a href="#how" className="hover:text-ink">How it works</a>
            <a href="#use-cases" className="hover:text-ink">Use cases</a>
          </nav>
          <div className="flex items-center gap-2">
            {isAuthenticated ? (
              <Link to="/dashboard"><Button size="sm">Open dashboard</Button></Link>
            ) : (
              <>
                <Link to="/login"><Button size="sm" variant="ghost">Log in</Button></Link>
                <Link to="/register"><Button size="sm">Get started</Button></Link>
              </>
            )}
          </div>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-4 pb-16 pt-14 sm:px-6 sm:pt-20">
        <div className="max-w-2xl">
          <p className="mb-3 inline-flex items-center gap-1.5 rounded-full border border-line bg-zinc-50 px-2.5 py-1 text-xs text-ink-soft">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> AI interprets. Python calculates.
          </p>
          <h1 className="text-3xl font-semibold tracking-tight text-ink sm:text-[2.6rem] sm:leading-[1.15]">
            Ask your spreadsheets questions and get answers you can verify
          </h1>
          <p className="mt-4 max-w-xl text-base leading-relaxed text-ink-muted">
            Upload a CSV or Excel file and ask what you'd ask an analyst. SheetWise works out the calculation, runs it on your data, and shows you exactly how each number was produced.
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            <Link to={isAuthenticated ? '/datasets/upload' : '/register'}>
              <Button size="lg" icon={Upload}>Upload a spreadsheet</Button>
            </Link>
            <a href="#how"><Button size="lg" variant="secondary">See how it works</Button></a>
          </div>
        </div>
        <div className="mt-12">
          <ProductPreview />
          <p className="mt-2 text-center text-xs text-ink-faint">Product preview with the included sample sales dataset. The "West " row is a real quality issue SheetWise flags.</p>
        </div>
      </section>

      <section id="features" className="border-t border-line bg-canvas py-16">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="text-xl font-semibold tracking-tight text-ink">What it does</h2>
          <div className="mt-8 grid gap-x-8 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <div key={title}>
                <Icon className="h-5 w-5 text-brand-600" />
                <h3 className="mt-3 text-sm font-semibold text-ink">{title}</h3>
                <p className="mt-1 text-sm leading-relaxed text-ink-muted">{text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="how" className="py-16">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 sm:px-6 lg:grid-cols-2">
          <div>
            <h2 className="text-xl font-semibold tracking-tight text-ink">How an answer is built</h2>
            <p className="mt-2 text-sm text-ink-muted">The language model never does arithmetic and never runs code. It picks from a fixed set of operations, and the result is checked before you see it.</p>
          </div>
          <ol className="space-y-4">
            {[
              ['Interpret', 'Your question becomes a structured request: which columns, filters, grouping and calculation.'],
              ['Validate', 'The request is checked against the columns that actually exist. Missing columns are reported, never invented.'],
              ['Calculate', 'Pandas runs the calculation on the full dataset. These are the only numbers SheetWise trusts.'],
              ['Explain and verify', 'The AI explains the result. Any number in its explanation that isn\'t in the calculation gets it replaced.'],
            ].map(([t, d], i) => (
              <li key={t} className="flex gap-4">
                <span className="num flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">{i + 1}</span>
                <div>
                  <p className="text-sm font-semibold text-ink">{t}</p>
                  <p className="text-sm text-ink-muted">{d}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section id="use-cases" className="border-t border-line bg-canvas py-16">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="text-xl font-semibold tracking-tight text-ink">Who uses it</h2>
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            {[
              ['Small business owners', '"Which products sold less this month?" "What is my profit margin by category?"'],
              ['Operations and finance', 'Monthly comparisons, regional breakdowns and a PDF summary to share with the team.'],
              ['Anyone handed a spreadsheet', 'Find out what is in it, what is missing, and what stands out, before you rely on it.'],
            ].map(([t, d]) => (
              <div key={t} className="card p-5">
                <p className="text-sm font-semibold text-ink">{t}</p>
                <p className="mt-1.5 text-sm text-ink-muted">{d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="py-16">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-4 px-4 sm:flex-row sm:items-center sm:px-6">
          <div>
            <h2 className="text-xl font-semibold tracking-tight text-ink">Start with the file you already have</h2>
            <p className="mt-1 text-sm text-ink-muted">Free to try. Your files stay private to your account.</p>
          </div>
          <Link to={isAuthenticated ? '/dashboard' : '/register'}>
            <Button size="lg">Create an account <ArrowRight className="h-4 w-4" /></Button>
          </Link>
        </div>
      </section>

      <footer className="border-t border-line py-6">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 text-xs text-ink-muted sm:flex-row sm:px-6">
          <Logo className="scale-90" />
          <p>SheetWise · AI spreadsheet analyst</p>
        </div>
      </footer>
    </div>
  )
}
