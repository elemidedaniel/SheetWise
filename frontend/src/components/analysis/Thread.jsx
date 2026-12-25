import { AlertCircle, HelpCircle, Loader2 } from 'lucide-react'
import { STATUS_STYLES } from '../../constants'

function shortAnswer(a) {
  const text = a.ai_explanation?.answer || a.error_message || ''
  return text.length > 160 ? `${text.slice(0, 157)}...` : text
}

export function Thread({ analyses = [], selectedId, onSelect, pendingQuestion }) {
  return (
    <ol className="space-y-3" aria-label="Conversation">
      {analyses.map((a) => {
        const active = a.id === selectedId
        const status = STATUS_STYLES[a.execution_status]
        return (
          <li key={a.id}>
            <div className="flex justify-end">
              <p className="max-w-[85%] rounded-lg rounded-br-sm bg-brand-600 px-3 py-2 text-sm text-white">{a.question}</p>
            </div>
            <button
              onClick={() => onSelect(a.id)}
              aria-current={active ? 'true' : undefined}
              className={`mt-1.5 w-full max-w-[92%] rounded-lg rounded-bl-sm border px-3 py-2 text-left text-sm transition-colors ${
                active ? 'border-brand-300 bg-brand-50/60 ring-1 ring-brand-200' : 'border-line bg-white hover:border-zinc-300'
              }`}
            >
              {a.execution_status !== 'completed' && (
                <span className="mb-1 flex items-center gap-1 text-2xs font-medium text-ink-muted">
                  {a.execution_status === 'clarification' ? <HelpCircle className="h-3 w-3" /> : <AlertCircle className="h-3 w-3" />}
                  {status?.label}
                </span>
              )}
              <span className="block text-ink-soft">{shortAnswer(a)}</span>
              {a.execution_status === 'completed' && <span className="mt-1 block text-2xs font-medium text-brand-700">{active ? 'Showing details' : 'View details'}</span>}
            </button>
          </li>
        )
      })}
      {pendingQuestion && (
        <li>
          <div className="flex justify-end">
            <p className="max-w-[85%] rounded-lg rounded-br-sm bg-brand-600/80 px-3 py-2 text-sm text-white">{pendingQuestion}</p>
          </div>
          <div className="mt-1.5 flex items-center gap-2 px-1 text-xs text-ink-muted">
            <Loader2 className="h-3.5 w-3.5 animate-spin" /> Interpreting and calculating...
          </div>
        </li>
      )}
    </ol>
  )
}
