import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { fieldErrorsFromApi, validateLogin, validateRegister } from '../utils/validation'
import { Button, Logo, TextField } from '../components/ui'

function AuthShell({ title, subtitle, children, footer }) {
  return (
    <div className="flex min-h-screen flex-col bg-canvas">
      <div className="px-6 py-5">
        <Link to="/" aria-label="SheetWise home">
          <Logo />
        </Link>
      </div>
      <div className="flex flex-1 items-start justify-center px-4 pb-16 pt-8 sm:pt-16">
        <div className="w-full max-w-[380px]">
          <h1 className="text-xl font-semibold tracking-tight text-ink">{title}</h1>
          <p className="mt-1 text-sm text-ink-muted">{subtitle}</p>
          <div className="card mt-6 p-5">{children}</div>
          <p className="mt-4 text-center text-sm text-ink-muted">{footer}</p>
        </div>
      </div>
    </div>
  )
}

export function LoginPage() {
  const { login, isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState(null)
  const [loading, setLoading] = useState(false)
  const dest = location.state?.from?.pathname || '/dashboard'

  if (isAuthenticated) return <Navigate to={dest} replace />

  const submit = async (e) => {
    e.preventDefault()
    const v = validateLogin(form)
    setErrors(v)
    setFormError(null)
    if (Object.keys(v).length) return
    setLoading(true)
    try {
      await login(form.email, form.password)
      navigate(dest, { replace: true })
    } catch (err) {
      setErrors(fieldErrorsFromApi(err))
      setFormError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthShell title="Log in to SheetWise" subtitle="Welcome back. Pick up where you left off." footer={<>New here? <Link to="/register" className="font-medium text-brand-600 hover:text-brand-700">Create an account</Link></>}>
      <form onSubmit={submit} noValidate className="space-y-4">
        {formError && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{formError}</p>}
        <TextField label="Email" type="email" autoComplete="email" value={form.email} error={errors.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <TextField label="Password" type="password" autoComplete="current-password" value={form.password} error={errors.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        <Button type="submit" className="w-full" loading={loading}>
          Log in
        </Button>
      </form>
    </AuthShell>
  )
}

export function RegisterPage() {
  const { register, isAuthenticated } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ fullName: '', email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState(null)
  const [loading, setLoading] = useState(false)

  if (isAuthenticated) return <Navigate to="/dashboard" replace />

  const submit = async (e) => {
    e.preventDefault()
    const v = validateRegister(form)
    setErrors(v)
    setFormError(null)
    if (Object.keys(v).length) return
    setLoading(true)
    try {
      await register(form)
      navigate('/dashboard', { replace: true })
    } catch (err) {
      setErrors(fieldErrorsFromApi(err, { full_name: 'fullName' }))
      setFormError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthShell title="Create your account" subtitle="Upload a spreadsheet and start asking questions in a minute." footer={<>Already have an account? <Link to="/login" className="font-medium text-brand-600 hover:text-brand-700">Log in</Link></>}>
      <form onSubmit={submit} noValidate className="space-y-4">
        {formError && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{formError}</p>}
        <TextField label="Full name" autoComplete="name" value={form.fullName} error={errors.fullName} onChange={(e) => setForm({ ...form, fullName: e.target.value })} />
        <TextField label="Email" type="email" autoComplete="email" value={form.email} error={errors.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <TextField label="Password" type="password" autoComplete="new-password" value={form.password} error={errors.password} hint="At least 8 characters, with letters and numbers." onChange={(e) => setForm({ ...form, password: e.target.value })} />
        <Button type="submit" className="w-full" loading={loading}>
          Create account
        </Button>
      </form>
    </AuthShell>
  )
}
