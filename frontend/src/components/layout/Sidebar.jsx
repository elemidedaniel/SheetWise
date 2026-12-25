import { NavLink } from 'react-router-dom'
import {
  BarChart3,
  ChevronsLeft,
  ChevronsRight,
  Database,
  History,
  LayoutDashboard,
  Lightbulb,
  MessageSquareText,
  Settings,
  X,
} from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { initials } from '../../utils/format'
import { Logo } from '../ui'

export const NAV = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/datasets', label: 'My Datasets', icon: Database },
  { to: '/analysis', label: 'AI Analysis', icon: MessageSquareText },
  { to: '/insights', label: 'Insights', icon: Lightbulb },
  { to: '/charts', label: 'Saved Charts', icon: BarChart3 },
  { to: '/history', label: 'History', icon: History },
  { to: '/settings', label: 'Settings', icon: Settings },
]

function NavItems({ collapsed }) {
  return (
    <nav className="flex flex-1 flex-col gap-0.5 px-2" aria-label="Main">
      {NAV.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          title={collapsed ? label : undefined}
          className={({ isActive }) =>
            `group flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors ${
              isActive ? 'bg-white text-ink shadow-card ring-1 ring-line' : 'text-ink-muted hover:bg-zinc-100 hover:text-ink'
            } ${collapsed ? 'justify-center px-0' : ''}`
          }
        >
          {({ isActive }) => (
            <>
              <Icon className={`h-4 w-4 shrink-0 ${isActive ? 'text-brand-600' : 'text-ink-faint group-hover:text-ink-muted'}`} />
              {!collapsed && <span className="truncate">{label}</span>}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  )
}

function Account({ collapsed }) {
  const { user } = useAuth()
  return (
    <NavLink to="/settings" className={`mx-2 mb-2 flex items-center gap-2.5 rounded-md p-2 hover:bg-zinc-100 ${collapsed ? 'justify-center' : ''}`} title={user?.email}>
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-100 text-2xs font-semibold text-brand-700">
        {initials(user?.full_name)}
      </span>
      {!collapsed && (
        <span className="min-w-0">
          <span className="block truncate text-xs font-medium text-ink">{user?.full_name}</span>
          <span className="block truncate text-2xs text-ink-muted">{user?.email}</span>
        </span>
      )}
    </NavLink>
  )
}

export function Sidebar({ collapsed, onToggle, mobileOpen, onCloseMobile }) {
  return (
    <>
      <aside className={`hidden shrink-0 flex-col border-r border-line bg-zinc-50/80 transition-[width] duration-200 md:flex ${collapsed ? 'w-[60px]' : 'w-[232px]'}`}>
        <div className={`flex h-14 items-center ${collapsed ? 'justify-center' : 'justify-between px-4'}`}>
          <NavLink to="/dashboard" aria-label="SheetWise dashboard">
            <Logo withText={!collapsed} />
          </NavLink>
          {!collapsed && (
            <button onClick={onToggle} className="rounded p-1 text-ink-faint hover:bg-zinc-200/60 hover:text-ink" aria-label="Collapse sidebar">
              <ChevronsLeft className="h-4 w-4" />
            </button>
          )}
        </div>
        <NavItems collapsed={collapsed} />
        {collapsed && (
          <button onClick={onToggle} className="mx-auto mb-2 rounded p-1.5 text-ink-faint hover:bg-zinc-200/60 hover:text-ink" aria-label="Expand sidebar">
            <ChevronsRight className="h-4 w-4" />
          </button>
        )}
        <div className="border-t border-line pt-2">
          <Account collapsed={collapsed} />
        </div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 bg-zinc-900/30" onClick={onCloseMobile} />
          <aside className="absolute inset-y-0 left-0 flex w-64 flex-col bg-zinc-50 shadow-pop">
            <div className="flex h-14 items-center justify-between px-4">
              <Logo />
              <button onClick={onCloseMobile} className="rounded p-1 text-ink-muted" aria-label="Close menu">
                <X className="h-4 w-4" />
              </button>
            </div>
            <NavItems collapsed={false} />
            <div className="border-t border-line pt-2">
              <Account collapsed={false} />
            </div>
          </aside>
        </div>
      )}
    </>
  )
}
