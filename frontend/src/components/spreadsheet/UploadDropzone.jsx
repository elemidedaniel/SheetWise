import { useRef, useState } from 'react'
import { CheckCircle2, FileSpreadsheet, UploadCloud, X } from 'lucide-react'
import { formatBytes } from '../../utils/format'
import { validateUploadFile } from '../../utils/validation'
import { Button } from '../ui'

export function UploadDropzone({ limits, onUpload, uploading, progress, error, done }) {
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [dragging, setDragging] = useState(false)
  const [localError, setLocalError] = useState(null)

  const choose = (f) => {
    const problem = validateUploadFile(f, limits)
    setLocalError(problem)
    setFile(problem ? null : f)
  }
  const onDrop = (e) => {
    e.preventDefault()
    setDragging(false)
    if (uploading) return
    const f = e.dataTransfer.files?.[0]
    if (f) choose(f)
  }
  const shownError = localError || error
  const processing = uploading && progress >= 100

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => {
          e.preventDefault()
          if (!uploading) setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => !uploading && inputRef.current?.click()}
        onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && !uploading && inputRef.current?.click()}
        role="button"
        tabIndex={0}
        aria-label="Choose a CSV or Excel file to upload"
        data-testid="dropzone"
        className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition-colors ${
          dragging ? 'border-brand-500 bg-brand-50/60' : 'border-line bg-white hover:border-brand-300 hover:bg-zinc-50/50'
        } ${uploading ? 'pointer-events-none opacity-70' : ''}`}
      >
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-brand-50">
          <UploadCloud className="h-5 w-5 text-brand-600" />
        </div>
        <p className="text-sm font-medium text-ink">
          Drag a file here, or <span className="text-brand-600">browse</span>
        </p>
        <p className="mt-1 text-xs text-ink-muted">
          CSV or XLSX, up to {limits?.max_upload_mb ?? 25} MB and {(limits?.max_rows ?? 500000).toLocaleString()} rows
        </p>
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          className="hidden"
          data-testid="file-input"
          onChange={(e) => e.target.files?.[0] && choose(e.target.files[0])}
        />
      </div>

      {shownError && (
        <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
          {shownError}
        </p>
      )}

      {file && (
        <div className="card flex items-center gap-3 p-3">
          <FileSpreadsheet className="h-8 w-8 shrink-0 text-emerald-600" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-ink">{file.name}</p>
            <p className="text-xs text-ink-muted">{formatBytes(file.size)}</p>
            {uploading && (
              <div className="mt-2">
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-100" role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
                  <div className={`h-full rounded-full bg-brand-600 transition-all ${processing ? 'animate-pulse' : ''}`} style={{ width: `${progress}%` }} />
                </div>
                <p className="mt-1 text-xs text-ink-muted">{processing ? 'Reading and profiling the data...' : `Uploading ${progress}%`}</p>
              </div>
            )}
            {done && (
              <p className="mt-1 flex items-center gap-1 text-xs text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" /> Uploaded and profiled
              </p>
            )}
          </div>
          {!uploading && !done && (
            <>
              <button onClick={() => setFile(null)} className="rounded p-1 text-ink-faint hover:bg-zinc-100 hover:text-ink" aria-label="Remove file">
                <X className="h-4 w-4" />
              </button>
              <Button onClick={() => onUpload(file)}>Upload</Button>
            </>
          )}
        </div>
      )}
    </div>
  )
}
