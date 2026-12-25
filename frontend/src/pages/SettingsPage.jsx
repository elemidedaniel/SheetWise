import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { LogOut } from 'lucide-react'
import { usePageMeta, PageContainer } from '../layouts/AppLayout'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import { useAiStatus, useLimits } from '../hooks/queries'
import { authApi } from '../services/endpoints'
import { formatDate } from '../utils/format'
import { passwordProblem } from '../utils/validation'
import { Badge, Button, Card, ConfirmDialog, PageHeader, TextField } from '../components/ui'

export default function SettingsPage() {
  usePageMeta('Settings')
  const { user, setUser, logout, clearSession } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const { data: ai } = useAiStatus()
  const { data: limits } = useLimits()
  const [name, setName] = useState(user?.full_name || '')
  const [pw, setPw] = useState({ current: '', next: '' })
  const [pwError, setPwError] = useState(null)
  const [confirmDelete, setConfirmDelete] = useState(false)

  const profile = useMutation({
    mutationFn: () => authApi.updateProfile({ full_name: name.trim() }),
    onSuccess: (u) => { setUser(u); toast.success('Profile updated.') },
    onError: (e) => toast.error(e.message),
  })
  const password = useMutation({
    mutationFn: () => authApi.changePassword({ current_password: pw.current, new_password: pw.next }),
    onSuccess: () => { setPw({ current: '', next: '' }); setPwError(null); toast.success('Password changed.') },
    onError: (e) => setPwError(e.message),
  })
  const remove = useMutation({
    mutationFn: authApi.deleteAccount,
    onSuccess: () => { clearSession(); navigate('/') },
    onError: (e) => toast.error(e.message),
  })

  return (
    <PageContainer className="max-w-3xl">
      <PageHeader title="Settings" description="Your profile, password and account." />
      <div className="space-y-4">
        <Card title="Profile">
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (name.trim()) profile.mutate() }}>
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField label="Full name" value={name} maxLength={120} onChange={(e) => setName(e.target.value)} error={!name.trim() ? 'Enter your name.' : null} />
              <TextField label="Email" value={user?.email || ''} disabled hint="Email can't be changed." />
            </div>
            <div className="flex items-center justify-between">
              <p className="text-xs text-ink-muted">Member since {formatDate(user?.created_at)}</p>
              <Button type="submit" loading={profile.isPending} disabled={!name.trim() || name.trim() === user?.full_name}>Save</Button>
            </div>
          </form>
        </Card>

        <Card title="Password">
          <form className="space-y-3" onSubmit={(e) => {
            e.preventDefault()
            const problem = passwordProblem(pw.next)
            if (!pw.current) return setPwError('Enter your current password.')
            if (problem) return setPwError(problem)
            password.mutate()
          }}>
            <div className="grid gap-3 sm:grid-cols-2">
              <TextField label="Current password" type="password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} />
              <TextField label="New password" type="password" autoComplete="new-password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} hint="At least 8 characters, with letters and numbers." />
            </div>
            {pwError && <p role="alert" className="text-sm text-red-600">{pwError}</p>}
            <div className="flex justify-end"><Button type="submit" loading={password.isPending}>Change password</Button></div>
          </form>
        </Card>

        <Card title="Workspace">
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-xs text-ink-muted">AI analysis</dt>
              <dd className="mt-0.5">{ai?.ai_enabled ? <Badge color="green">On · {ai.model}</Badge> : <Badge color="zinc">Off (no API key on the server)</Badge>}</dd>
            </div>
            <div>
              <dt className="text-xs text-ink-muted">Upload limits</dt>
              <dd className="mt-0.5 text-ink-soft">{limits ? `${limits.max_upload_mb} MB, ${limits.max_rows.toLocaleString()} rows, ${limits.max_columns} columns` : '-'}</dd>
            </div>
          </dl>
        </Card>

        <Card title="Account">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-ink-muted">Log out on this device, or permanently delete your account and all its data.</p>
            <div className="flex gap-2">
              <Button variant="secondary" icon={LogOut} onClick={async () => { await logout(); navigate('/login') }}>Log out</Button>
              <Button variant="danger-ghost" onClick={() => setConfirmDelete(true)}>Delete account</Button>
            </div>
          </div>
        </Card>
      </div>
      <ConfirmDialog open={confirmDelete} onClose={() => setConfirmDelete(false)} onConfirm={() => remove.mutate()} loading={remove.isPending}
        title="Delete your account?" confirmLabel="Delete account"
        description="All datasets, uploaded files, analyses and charts will be permanently deleted. This can't be undone." />
    </PageContainer>
  )
}
