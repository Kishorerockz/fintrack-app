import { useState, useEffect, useRef, useCallback } from 'react'
import { useNavigate, Link, useLocation } from 'react-router-dom'
import { GoogleLogin } from '@react-oauth/google'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import { useToast } from '../components/Toast'
import api from '../services/api'
import AuthLayout from '../components/AuthLayout'

const Login = () => {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [rememberMe, setRememberMe] = useState(false)

  // 2FA state
  const [requires2FA, setRequires2FA] = useState(false)
  const [useBackupCode, setUseBackupCode] = useState(false)
  const [tempToken, setTempToken] = useState('')
  const [totpCode, setTotpCode] = useState('')

  const isSubmitting = useRef(false)
  const errorTimeoutRef = useRef(null)
  const navigate = useNavigate()
  const location = useLocation()
  const { login, verify2FA, setAuthData, isAuthenticated, user } = useAuth()
  const { t } = useLanguage()
  const { showToast } = useToast()

  // Redirect if already authenticated
  useEffect(() => {
    if (isAuthenticated && user) {
      const target = location.state?.from
      const from = target && target.pathname + target.search
      if (from && from !== '/login' && from !== '/') {
        navigate(from, { replace: true })
        return
      }
      let defaultPage = user.default_page || 'dashboard'
      const routeMap = {
        'expenses': 'add_expense',
        'add': 'add_expense',
      }
      defaultPage = routeMap[defaultPage] || defaultPage
      navigate(`/${defaultPage}`, { replace: true })
    }
  }, [isAuthenticated, user, navigate, location.state])

  // Load saved credentials on component mount
  useEffect(() => {
    const savedUsername = localStorage.getItem('rememberedUsername')
    if (savedUsername) {
      setUsername(savedUsername)
      setRememberMe(true)
    }
  }, [])

  // Cleanup timeout on unmount
  useEffect(() => {
    return () => {
      if (errorTimeoutRef.current) {
        clearTimeout(errorTimeoutRef.current)
      }
    }
  }, [])

  const clearError = useCallback(() => {
    if (errorTimeoutRef.current) {
      clearTimeout(errorTimeoutRef.current)
    }
    setError('')
  }, [])

  const setErrorWithMinTime = useCallback((message) => {
    setError(message)
    // Ensure error stays visible for at least 100ms
    if (errorTimeoutRef.current) {
      clearTimeout(errorTimeoutRef.current)
    }
  }, [])

  const startTwoFactor = (token) => {
    setTempToken(token)
    setTotpCode('')
    setRequires2FA(true)
    setLoading(false)
    isSubmitting.current = false
  }

  // A lost phone can't show a code, but one of the saved backup codes works once
  const switchCodeType = () => {
    setUseBackupCode(!useBackupCode)
    setTotpCode('')
    clearError()
  }

  const cancelTwoFactor = () => {
    setUseBackupCode(false)
    setRequires2FA(false)
    setTempToken('')
    setTotpCode('')
    setPassword('')
    clearError()
  }

  // On success the "already authenticated" effect above handles the redirect
  const handleVerify2FA = async (e) => {
    e.preventDefault()
    if (isSubmitting.current) return

    isSubmitting.current = true
    setLoading(true)
    const result = await verify2FA(tempToken, totpCode)
    if (!result.success) {
      setErrorWithMinTime(useBackupCode && result.message === 'Invalid 2FA code' ? 'This code is wrong or was already used' : result.message || 'Invalid 2FA code')
      setTotpCode('')
    }
    setLoading(false)
    isSubmitting.current = false
  }

  const handleSubmit = async (e) => {
    e.preventDefault()

    // Prevent multiple simultaneous submissions
    if (isSubmitting.current) return

    isSubmitting.current = true
    setLoading(true)

    try {
      const result = await login(username, password)
      if (result.success) {
        // Clear error on successful login
        clearError()
        // Handle remember me
        if (rememberMe) {
          localStorage.setItem('rememberedUsername', username)
        } else {
          localStorage.removeItem('rememberedUsername')
        }

        if (result.requires_2fa) {
          startTwoFactor(result.temp_token)
          return
        }

        // The "already authenticated" effect above opens the page they came for
      } else {
        setErrorWithMinTime(result.message || 'Invalid login credentials')
        setLoading(false)
        isSubmitting.current = false
      }
    } catch (err) {
      console.error('Login error:', err)
      setErrorWithMinTime('An error occurred during login')
      setLoading(false)
      isSubmitting.current = false
    }
  }

  const handleGoogleSuccess = async (credentialResponse) => {
    setLoading(true)
    try {
      const response = await api.post('/api/auth/google', {
        token: credentialResponse.credential
      })

      if (response.data.requires_2fa) {
        clearError()
        startTwoFactor(response.data.temp_token)
      } else if (response.data.success) {
        // Log user in with the tokens and data returned from backend
        setAuthData(
          response.data.user,
          response.data.access_token,
          response.data.refresh_token
        )
        if (response.data.password_removed) {
          showToast('To keep your account safe, its old password was removed. Keep using Google, or choose "Forgot password" to set a new one.', 'info', 15000)
        }
      }
    } catch (err) {
      console.error('Google login error:', err)
      setErrorWithMinTime(err.response?.data?.message || 'Google Sign-In failed')
      setLoading(false)
    }
  }

  if (requires2FA) {
    return (
      <AuthLayout
        title="Two-Factor Authentication"
        subtitle={useBackupCode ? 'Enter one of the backup codes you saved' : 'Enter the 6-digit code from your authenticator app'}
      >
        {error && (
          <div className="alert error" role="alert" aria-live="polite">
            {error}
          </div>
        )}

        <form onSubmit={handleVerify2FA} className="login-form" aria-label={t('Two-factor authentication form')}>
          <div className="form-field">
            <label htmlFor="totp-code">{useBackupCode ? t('Backup code') : t('Authentication Code')}</label>
            <input
              key={useBackupCode ? 'backup' : 'app'}
              id="totp-code"
              name="totp-code"
              type="text"
              inputMode={useBackupCode ? 'text' : 'numeric'}
              autoComplete={useBackupCode ? 'off' : 'one-time-code'}
              autoCapitalize="none"
              spellCheck={false}
              placeholder={useBackupCode ? 'abcde-fghjk' : '123456'}
              maxLength={useBackupCode ? 20 : 6}
              value={totpCode}
              onChange={(e) => {
                setTotpCode(useBackupCode ? e.target.value : e.target.value.replace(/\D/g, ''))
                if (error) clearError()
              }}
              required
              autoFocus
              className="input-field"
            />
          </div>

          <button type="submit" className="submit-btn" disabled={loading || (useBackupCode ? totpCode.replace(/[^a-z0-9]/gi, '').length !== 10 : totpCode.length !== 6)} aria-busy={loading}>
            {loading ? t('Verifying...') : t('Verify')}
          </button>
        </form>

        <div className="login-footer" style={{ marginTop: '32px', display: 'grid', gap: '16px', justifyItems: 'center' }}>
          <button
            type="button"
            onClick={switchCodeType}
            style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--accent)', fontWeight: '600' }}
          >
            {useBackupCode ? t('Use my authenticator app') : t('Lost your phone? Use a backup code')}
          </button>
          <button
            type="button"
            onClick={cancelTwoFactor}
            style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--accent)', fontWeight: '600' }}
          >
            {t('Back to Login')}
          </button>
        </div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      title="Welcome Back"
      subtitle="Sign in to continue your financial journey"
    >
      {error && (
        <div className="alert error" role="alert" aria-live="polite">
          {error}
        </div>
      )}

      <div className="google-login-wrapper" style={{ marginBottom: '20px', display: 'flex', justifyContent: 'center' }}>
        <GoogleLogin
          onSuccess={handleGoogleSuccess}
          onError={() => {
            setErrorWithMinTime('Google Sign-In Failed')
          }}
          theme="filled_blue"
          shape="pill"
          text="continue_with"
        />
      </div>

      <div className="divider" style={{
        display: 'flex',
        alignItems: 'center',
        margin: '20px 0',
        color: 'var(--muted-foreground)',
        fontSize: '14px'
      }}>
        <span style={{ flex: 1, height: '1px', background: 'var(--border)' }}></span>
        <span style={{ padding: '0 10px' }}>{t('OR')}</span>
        <span style={{ flex: 1, height: '1px', background: 'var(--border)' }}></span>
      </div>

      <form onSubmit={handleSubmit} className="login-form" aria-label={t('Login form')}>
        <div className="form-field">
          <label htmlFor="username">{t('Username or Email')}</label>
          <input
            id="username"
            name="username"
            type="text"
            placeholder={t('Enter your username or email')}
            value={username}
            onChange={(e) => {
              setUsername(e.target.value)
              if (error) clearError()
            }}
            required
            aria-required="true"
            autoComplete="username"
            className="input-field"
          />
        </div>

        <div className="form-field">
          <label htmlFor="password">{t('Password')}</label>
          <div className="password-input-wrapper">
            <input
              id="password"
              name="password"
              type={showPassword ? "text" : "password"}
              placeholder={t('Enter your password')}
              value={password}
              onChange={(e) => {
                setPassword(e.target.value)
                if (error) clearError()
              }}
              required
              aria-required="true"
              autoComplete="current-password"
              className="input-field"
            />
            <button
              type="button"
              className="password-toggle"
              onClick={() => setShowPassword(!showPassword)}
              aria-label={showPassword ? t('Hide password') : t('Show password')}
              aria-pressed={showPassword}
            >
              <i className={`fas ${showPassword ? 'fa-eye-slash' : 'fa-eye'}`} aria-hidden="true"></i>
            </button>
          </div>
        </div>

        <div className="remember-me-wrapper">
          <label className="remember-me-label">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              className="remember-me-checkbox"
              aria-label={t('Remember me')}
            />
            <span>{t('Remember me')}</span>
          </label>
          <Link to="/forgot-password" style={{ color: 'var(--accent)', textDecoration: 'none', fontSize: '0.875rem' }}>
            {t('Forgot Password?')}
          </Link>
        </div>

        <button type="submit" className="submit-btn" disabled={loading} aria-busy={loading}>
          {loading ? t('Signing in...') : t('Sign In')}
        </button>
      </form>

      <div className="login-footer" style={{ marginTop: '32px', textAlign: 'center' }}>
        <span className="footer-text" style={{ color: 'var(--muted-foreground)', marginRight: '8px' }}>{t('Don\'t have an account?')}</span>
        <Link to="/register?auth_sheet=open" style={{ color: 'var(--accent)', textDecoration: 'none', fontWeight: '600' }}>{t('Register')}</Link>
      </div>
    </AuthLayout>
  )
}

export default Login
