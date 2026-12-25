import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { LoginPage, RegisterPage } from '../pages/AuthPages'
import { AppLayout } from '../layouts/AppLayout'
import { mockFetch, renderApp, USER } from './helpers'

describe('Login', () => {
  it('validates fields before calling the API', async () => {
    const fetch = mockFetch({})
    renderApp(<LoginPage />, { route: '/x', path: '/x' })
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    expect(screen.getByText('Enter your email.')).toBeInTheDocument()
    expect(screen.getByText('Enter your password.')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Email'), 'not-an-email')
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument()
    expect(fetch).not.toHaveBeenCalled()
  })

  it('shows the server error message on bad credentials', async () => {
    mockFetch({ 'POST /api/auth/login': { status: 401, body: { error: { code: 'invalid_credentials', message: 'Email or password is incorrect.' } } } })
    renderApp(<LoginPage />, { route: '/x', path: '/x' })
    await userEvent.type(screen.getByLabelText('Email'), 'ada@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'wrongpass1')
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect.')
    expect(localStorage.getItem('sheetwise.token')).toBeNull()
  })

  it('stores the token and goes to the dashboard', async () => {
    const fetch = mockFetch({ 'POST /api/auth/login': { access_token: 'abc', token_type: 'bearer', expires_in: 3600, user: USER } })
    renderApp(<LoginPage />, { route: '/x', path: '/x' })
    await userEvent.type(screen.getByLabelText('Email'), ' ada@example.com ')
    await userEvent.type(screen.getByLabelText('Password'), 'secret123')
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    expect(await screen.findByText('dashboard page')).toBeInTheDocument()
    expect(localStorage.getItem('sheetwise.token')).toBe('abc')
    expect(fetch.calls[0].body).toEqual({ email: 'ada@example.com', password: 'secret123' })
  })

  it('toggles password visibility', async () => {
    mockFetch({})
    renderApp(<LoginPage />, { route: '/x', path: '/x' })
    const input = screen.getByLabelText('Password')
    expect(input).toHaveAttribute('type', 'password')
    await userEvent.click(screen.getByRole('button', { name: 'Show password' }))
    expect(input).toHaveAttribute('type', 'text')
  })
})

describe('Register', () => {
  it('enforces the password rule and maps server field errors', async () => {
    mockFetch({
      'POST /api/auth/register': { status: 409, body: { error: { code: 'email_taken', message: 'An account with this email already exists.' } } },
    })
    renderApp(<RegisterPage />, { route: '/x', path: '/x' })
    await userEvent.type(screen.getByLabelText('Full name'), 'Ada')
    await userEvent.type(screen.getByLabelText('Email'), 'ada@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'lettersonly')
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
    expect(screen.getByText('Use a mix of letters and numbers.')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Password'), '9')
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('already exists')
  })
})

describe('Protected routes', () => {
  it('redirects to login without a session', async () => {
    mockFetch({})
    renderApp(<AppLayout />, { route: '/dashboard-x', path: '/dashboard-x' })
    expect(await screen.findByText('login page')).toBeInTheDocument()
  })

  it('drops an expired token and redirects', async () => {
    mockFetch({ 'GET /api/auth/me': { status: 401, body: { error: { code: 'unauthorized', message: 'expired' } } } })
    renderApp(<AppLayout />, { route: '/app', path: '/app', authed: true })
    expect(await screen.findByText('login page')).toBeInTheDocument()
    expect(localStorage.getItem('sheetwise.token')).toBeNull()
  })

  it('shows the navigation when signed in', async () => {
    mockFetch({ 'GET /api/auth/me': USER })
    renderApp(<AppLayout />, { route: '/app', path: '/app', authed: true })
    await waitFor(() => expect(screen.getAllByRole('link', { name: /AI Analysis/ }).length).toBeGreaterThan(0))
    expect(screen.getAllByRole('link', { name: /Saved Charts/ }).length).toBeGreaterThan(0)
    expect(screen.getByText('ada@example.com')).toBeInTheDocument()
  })
})
