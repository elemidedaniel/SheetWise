import { createContext, useContext, useEffect, useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { Sidebar } from '../components/layout/Sidebar'
import { Topbar } from '../components/layout/Topbar'
import { Spinner } from '../components/ui'

const PageMetaContext = createContext({ setMeta: () => {} })
const COLLAPSE_KEY = 'sheetwise.sidebarCollapsed'

export function usePageMeta(title, breadcrumbs) {
  const { setMeta } = useContext(PageMetaContext)
  const crumbKey = JSON.stringify(breadcrumbs || [])
  useEffect(() => {
    setMeta({ title, breadcrumbs: breadcrumbs || [] })
    document.title = title ? `${title} - SheetWise` : 'SheetWise'
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [title, crumbKey, setMeta])
}

export function AppLayout() {
  const { status } = useAuth()
  const location = useLocation()
  const [meta, setMeta] = useState({ title: '', breadcrumbs: [] })
  const [mobileOpen, setMobileOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem(COLLAPSE_KEY) === '1'
    } catch {
      return false
    }
  })

  useEffect(() => setMobileOpen(false), [location.pathname])
  useEffect(() => {
    try {
      localStorage.setItem(COLLAPSE_KEY, collapsed ? '1' : '0')
    } catch {
      /* ignore */
    }
  }, [collapsed])

  if (status === 'loading') {
    return (
      <div className="flex h-screen items-center justify-center">
        <Spinner className="h-6 w-6" />
      </div>
    )
  }
  if (status !== 'authenticated') return <Navigate to="/login" replace state={{ from: location }} />

  return (
    <PageMetaContext.Provider value={{ setMeta }}>
      <div className="flex h-screen overflow-hidden bg-canvas">
        <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((c) => !c)} mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} />
        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar title={meta.title} breadcrumbs={meta.breadcrumbs} onOpenMenu={() => setMobileOpen(true)} />
          <main className="scroll-thin flex-1 overflow-y-auto">
            <Outlet />
          </main>
        </div>
      </div>
    </PageMetaContext.Provider>
  )
}

export function PageContainer({ children, wide = false, className = '' }) {
  return <div className={`mx-auto w-full px-4 py-6 sm:px-6 lg:px-8 ${wide ? 'max-w-[1600px]' : 'max-w-6xl'} ${className}`}>{children}</div>
}
