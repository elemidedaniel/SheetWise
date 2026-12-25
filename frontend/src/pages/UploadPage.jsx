import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ShieldCheck } from 'lucide-react'
import { usePageMeta, PageContainer } from '../layouts/AppLayout'
import { useInvalidate, useLimits } from '../hooks/queries'
import { datasetsApi } from '../services/endpoints'
import { useToast } from '../context/ToastContext'
import { PageHeader } from '../components/ui'
import { UploadDropzone } from '../components/spreadsheet/UploadDropzone'

export default function UploadPage() {
  usePageMeta('Upload', [{ to: '/datasets', label: 'My Datasets' }])
  const navigate = useNavigate()
  const toast = useToast()
  const invalidate = useInvalidate()
  const { data: limits } = useLimits()
  const [state, setState] = useState({ uploading: false, progress: 0, error: null, done: false })

  const upload = async (file) => {
    setState({ uploading: true, progress: 0, error: null, done: false })
    try {
      const dataset = await datasetsApi.upload(file, (p) => setState((s) => ({ ...s, progress: p })))
      setState({ uploading: false, progress: 100, error: null, done: true })
      invalidate('datasets', 'dashboard')
      toast.success(`${dataset.name} is ready: ${dataset.row_count.toLocaleString()} rows profiled.`)
      navigate(`/datasets/${dataset.id}`)
    } catch (err) {
      setState({ uploading: false, progress: 0, error: err.message, done: false })
    }
  }

  return (
    <PageContainer className="max-w-3xl">
      <PageHeader title="Upload a dataset" description="SheetWise reads the file, detects column types and builds a quality report. Nothing in your file is changed." />
      <UploadDropzone limits={limits} onUpload={upload} {...state} />
      <div className="mt-8 grid gap-4 sm:grid-cols-3">
        {[
          ['Excel workbooks', 'Every sheet is detected. Pick the one to analyse after upload.'],
          ['Messy files', 'Duplicate or empty headers are renamed and reported. Currency symbols are read as numbers.'],
          ['No silent cuts', `Files over ${(limits?.max_rows ?? 500000).toLocaleString()} rows are refused with an explanation, never truncated.`],
        ].map(([t, d]) => (
          <div key={t}>
            <p className="text-sm font-medium text-ink">{t}</p>
            <p className="mt-1 text-xs leading-relaxed text-ink-muted">{d}</p>
          </div>
        ))}
      </div>
      <p className="mt-8 flex items-center gap-2 text-xs text-ink-muted">
        <ShieldCheck className="h-4 w-4 text-emerald-600" /> Files are stored privately under your account and only you can access them.
      </p>
    </PageContainer>
  )
}
