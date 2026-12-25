import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { onUnauthorized, tokenStore } from '../services/api'
import { authApi } from '../services/endpoints'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState(null)
  const [status, setStatus] = useState(tokenStore.get() ? 'loading' : 'anonymous')

  const clearSession = useCallback(() => {
    tokenStore.clear()
    setUser(null)
    setStatus('anonymous')
    queryClient.clear()
  }, [queryClient])

  useEffect(() => {
    onUnauthorized(clearSession)
    if (!tokenStore.get()) return
    authApi
      .me()
      .then((u) => {
        setUser(u)
        setStatus('authenticated')
      })
      .catch(() => clearSession())
  }, [clearSession])

  const acceptToken = useCallback((data) => {
    tokenStore.set(data.access_token)
    setUser(data.user)
    setStatus('authenticated')
  }, [])

  const login = useCallback(async (email, password) => acceptToken(await authApi.login(email.trim(), password)), [acceptToken])
  const register = useCallback(
    async ({ fullName, email, password }) => acceptToken(await authApi.register({ full_name: fullName.trim(), email: email.trim(), password })),
    [acceptToken],
  )
  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } catch {
      /* token may already be invalid */
    }
    clearSession()
  }, [clearSession])

  const value = useMemo(
    () => ({ user, status, isAuthenticated: status === 'authenticated', login, register, logout, setUser, clearSession }),
    [user, status, login, register, logout, clearSession],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
