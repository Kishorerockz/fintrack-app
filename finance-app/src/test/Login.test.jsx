import React from 'react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { BrowserRouter } from 'react-router-dom'
import Login from '../pages/Login'
import api from '../services/api'

// Mocks
const setAuthData = vi.hoisted(() => vi.fn())
vi.mock('../context/AuthContext', () => ({
  AuthProvider: ({ children }) => <div>{children}</div>,
  useAuth: () => ({
    login: vi.fn().mockResolvedValue({ success: true }),
    verify2FA: vi.fn(),
    setAuthData,
    isAuthenticated: false,
    user: null
  })
}))

vi.mock('../context/LanguageContext', () => ({
  useLanguage: () => ({ t: (k) => k })
}))

const showToast = vi.hoisted(() => vi.fn())
vi.mock('../components/Toast', () => ({
  useToast: () => ({ showToast })
}))

vi.mock('@react-oauth/google', () => ({
  GoogleLogin: ({ onSuccess }) => <button onClick={() => onSuccess({ credential: 'x' })}>Google Login</button>
}))

vi.mock('../components/AuthLayout', () => ({
  __esModule: true,
  default: ({ children }) => <div data-testid="auth-layout">{children}</div>
}))

describe('Login Component', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('renders login form', async () => {
    render(
      <BrowserRouter>
        <Login />
      </BrowserRouter>
    )

    expect(screen.getByPlaceholderText(/username/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText(/password/i)).toBeInTheDocument()
    expect(screen.getByText(/sign in/i, { selector: 'button' })).toBeInTheDocument()
  })

  it('allows user to type in username and password', async () => {
    render(
      <BrowserRouter>
        <Login />
      </BrowserRouter>
    )

    const usernameInput = screen.getByPlaceholderText(/username/i)
    const passwordInput = screen.getByPlaceholderText(/password/i)

    fireEvent.change(usernameInput, { target: { value: 'testuser' } })
    fireEvent.change(passwordInput, { target: { value: 'password123' } })

    expect(usernameInput.value).toBe('testuser')
    expect(passwordInput.value).toBe('password123')
  })

  it('shows validation error for empty fields', async () => {
    render(
      <BrowserRouter>
        <Login />
      </BrowserRouter>
    )

    const submitButton = screen.getByText(/sign in/i, { selector: 'button' })
    fireEvent.click(submitButton)

    expect(screen.getByPlaceholderText(/username/i)).toBeInvalid()
  })

  it.each([[true, 1], [false, 0]])('tells Google users when their old password was removed (%s)', async (removed, times) => {
    const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { success: true, user: {}, password_removed: removed } })
    render(
      <BrowserRouter>
        <Login />
      </BrowserRouter>
    )
    fireEvent.click(screen.getByText('Google Login'))
    await waitFor(() => expect(setAuthData).toHaveBeenCalled())
    expect(showToast).toHaveBeenCalledTimes(times)
    post.mockRestore()
  })
})
