import { Link, useNavigate } from 'react-router-dom'
import { ChevronRight, LogOut, Menu as MenuIcon, Settings, Upload } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { initials } from '../../utils/format'
import { Button, Menu } from '../ui'

export function Topbar({ title, breadcrumbs = [], onOpenMenu }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line bg-white/80 px-4 backdrop-blur sm:px-6">
      <button onClick={onOpenMenu} className="rounded p-1.5 text-ink-muted hover:bg-zinc-100 md:hidden" aria-label="Open menu">
        <MenuIcon className="h-5 w-5" />
      </button>
      <nav aria-label="Breadcrumb" className="flex min-w-0 flex-1 items-center gap-1.5 text-sm">
        {breadcrumbs.map((c) => (
          <span key={c.to} className="hidden items-center gap-1.5 sm:flex">
            <Link to={c.to} className="truncate text-ink-muted hover:text-ink">
              {c.label}
            </Link>
            <ChevronRight className="h-3.5 w-3.5 text-ink-faint" />
          </span>
        ))}
        <span className="truncate font-medium text-ink">{title}</span>
      </nav>
      <Button size="sm" variant="secondary" icon={Upload} onClick={() => navigate('/datasets/upload')} className="hidden sm:inline-flex">
        Upload
      </Button>
      <Menu
        trigger={({ toggle }) => (
          <button onClick={toggle} className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100 text-xs font-semibold text-brand-700 hover:ring-2 hover:ring-brand-200" aria-label="Account menu">
            {initials(user?.full_name)}
          </button>
        )}
        items={[
          { label: user?.email, icon: null, onClick: () => navigate('/settings') },
          { divider: true },
          { label: 'Settings', icon: Settings, onClick: () => navigate('/settings') },
          { label: 'Log out', icon: LogOut, onClick: async () => { await logout(); navigate('/login') } },
        ]}
      />
    </header>
  )
}
