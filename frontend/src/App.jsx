import { lazy, Suspense } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import { AppLayout } from './layouts/AppLayout'
import { LoginPage, RegisterPage } from './pages/AuthPages'
import LandingPage from './pages/LandingPage'
import { Button, Spinner } from './components/ui'

const DashboardPage = lazy(() => import('./pages/DashboardPage'))
const DatasetsPage = lazy(() => import('./pages/DatasetsPage'))
const UploadPage = lazy(() => import('./pages/UploadPage'))
const DatasetDetailPage = lazy(() => import('./pages/DatasetDetailPage'))
const AnalysisPage = lazy(() => import('./pages/AnalysisPage'))
const InsightsPage = lazy(() => import('./pages/InsightsPage'))
const HistoryPage = lazy(() => import('./pages/HistoryPage'))
const SettingsPage = lazy(() => import('./pages/SettingsPage'))
const ChartsPage = lazy(() => import('./pages/ChartsPages').then((m) => ({ default: m.ChartsPage })))
const ChartBuilderPage = lazy(() => import('./pages/ChartsPages').then((m) => ({ default: m.ChartBuilderPage })))
const ChartViewPage = lazy(() => import('./pages/ChartsPages').then((m) => ({ default: m.ChartViewPage })))

function NotFound() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <p className="text-sm font-medium text-brand-600">404</p>
      <h1 className="mt-1 text-xl font-semibold text-ink">Page not found</h1>
      <p className="mt-1 text-sm text-ink-muted">The page you're looking for doesn't exist or was moved.</p>
      <Link to="/dashboard" className="mt-4"><Button variant="secondary">Go to dashboard</Button></Link>
    </div>
  )
}

const fallback = (
  <div className="flex h-full min-h-[40vh] items-center justify-center">
    <Spinner className="h-5 w-5" />
  </div>
)

export default function App() {
  return (
    <Suspense fallback={fallback}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route element={<AppLayout />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/datasets" element={<DatasetsPage />} />
          <Route path="/datasets/upload" element={<UploadPage />} />
          <Route path="/datasets/:id" element={<DatasetDetailPage />} />
          <Route path="/analysis" element={<AnalysisPage />} />
          <Route path="/insights" element={<InsightsPage />} />
          <Route path="/charts" element={<ChartsPage />} />
          <Route path="/charts/new" element={<ChartBuilderPage />} />
          <Route path="/charts/:id" element={<ChartViewPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
