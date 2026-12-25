import { render } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { vi } from 'vitest'
import { AuthProvider } from '../context/AuthContext'
import { ToastProvider } from '../context/ToastContext'

// Route-based fetch mock: { 'GET /api/x': body | (url, init) => body | {status, body} }
export function mockFetch(routes) {
  const calls = []
  const fn = vi.fn(async (url, init = {}) => {
    const method = (init.method || 'GET').toUpperCase()
    const path = String(url).split('?')[0]
    calls.push({ method, url: String(url), body: init.body ? JSON.parse(init.body) : undefined })
    const key = Object.keys(routes).find((k) => {
      const [m, p] = k.split(' ')
      return m === method && new RegExp(`^${p.replace(/:\w+/g, '[^/]+')}$`).test(path)
    })
    let out = key ? routes[key] : { status: 404, body: { error: { code: 'not_found', message: `No mock for ${method} ${path}` } } }
    if (typeof out === 'function') out = out(String(url), init)
    const isWrapped = out && typeof out === 'object' && 'status' in out && 'body' in out
    const status = isWrapped ? out.status : 200
    const body = isWrapped ? out.body : out
    return new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fn)
  fn.calls = calls
  return fn
}

export const USER = { id: 1, email: 'ada@example.com', full_name: 'Ada Lovelace', created_at: '2025-01-01T00:00:00Z' }

export function renderApp(ui, { route = '/', path = '*', authed = false } = {}) {
  if (authed) localStorage.setItem('sheetwise.token', 'test-token')
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[route]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <ToastProvider>
          <AuthProvider>
            <Routes>
              <Route path={path} element={ui} />
              <Route path="/login" element={<p>login page</p>} />
              <Route path="/dashboard" element={<p>dashboard page</p>} />
            </Routes>
          </AuthProvider>
        </ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}
