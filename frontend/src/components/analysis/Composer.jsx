import { useEffect, useRef } from 'react'
import { ArrowUp } from 'lucide-react'
import { Button } from '../ui'

export function Composer({ value, onChange, onSubmit, disabled, loading, placeholder = 'Ask a question about this dataset...' }) {
  const ref = useRef(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }, [value])

  const submit = (e) => {
    e?.preventDefault()
    if (!value.trim() || disabled || loading) return
    onSubmit(value.trim())
  }
  return (
    <form onSubmit={submit} className="rounded-lg border border-line bg-white shadow-card focus-within:border-brand-400 focus-within:ring-2 focus-within:ring-brand-500/15">
      <label htmlFor="question" className="sr-only">
        Question
      </label>
      <textarea
        id="question"
        ref={ref}
        rows={1}
        value={value}
        maxLength={1000}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey) submit(e)
        }}
        placeholder={placeholder}
        className="block w-full resize-none border-0 bg-transparent px-3 pt-2.5 text-sm text-ink placeholder:text-ink-faint focus:outline-none focus:ring-0 disabled:cursor-not-allowed"
      />
      <div className="flex items-center justify-between px-2 pb-2">
        <span className="pl-1 text-2xs text-ink-faint">Enter to send, Shift+Enter for a new line</span>
        <Button type="submit" size="icon" disabled={!value.trim() || disabled} loading={loading} aria-label="Ask">
          {!loading && <ArrowUp className="h-4 w-4" />}
        </Button>
      </div>
    </form>
  )
}
