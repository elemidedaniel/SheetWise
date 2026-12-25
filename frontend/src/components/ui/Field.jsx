import { forwardRef, useId, useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'

export const TextField = forwardRef(function TextField({ label, error, hint, className = '', type = 'text', id, ...props }, ref) {
  const autoId = useId()
  const fieldId = id || autoId
  const [show, setShow] = useState(false)
  const isPassword = type === 'password'
  return (
    <div className={className}>
      {label && (
        <label htmlFor={fieldId} className="label">
          {label}
        </label>
      )}
      <div className="relative">
        <input
          ref={ref}
          id={fieldId}
          type={isPassword && show ? 'text' : type}
          aria-invalid={!!error}
          aria-describedby={error ? `${fieldId}-error` : hint ? `${fieldId}-hint` : undefined}
          className={`field ${isPassword ? 'pr-10' : ''} ${error ? 'field-error' : ''}`}
          {...props}
        />
        {isPassword && (
          <button
            type="button"
            onClick={() => setShow((s) => !s)}
            className="absolute inset-y-0 right-0 flex w-10 items-center justify-center text-ink-faint hover:text-ink"
            aria-label={show ? 'Hide password' : 'Show password'}
          >
            {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          </button>
        )}
      </div>
      {error ? (
        <p id={`${fieldId}-error`} className="mt-1.5 text-xs text-red-600">
          {error}
        </p>
      ) : hint ? (
        <p id={`${fieldId}-hint`} className="mt-1.5 text-xs text-ink-muted">
          {hint}
        </p>
      ) : null}
    </div>
  )
})

export function SelectField({ label, options, value, onChange, placeholder, className = '', id, disabled, ...props }) {
  const autoId = useId()
  const fieldId = id || autoId
  return (
    <div className={className}>
      {label && (
        <label htmlFor={fieldId} className="label">
          {label}
        </label>
      )}
      <select
        id={fieldId}
        value={value ?? ''}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        className="field appearance-none bg-[url('data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 20 20%22 fill=%22%2371717A%22><path d=%22M5.5 7.5l4.5 4.5 4.5-4.5%22 stroke=%22%2371717A%22 stroke-width=%221.5%22 fill=%22none%22/></svg>')] bg-[length:16px] bg-[right_0.6rem_center] bg-no-repeat pr-8"
        {...props}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => (
          <option key={o.value} value={o.value} disabled={o.disabled}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  )
}
