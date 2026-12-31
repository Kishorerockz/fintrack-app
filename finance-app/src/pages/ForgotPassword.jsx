import { useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../services/api'
import AuthLayout from '../components/AuthLayout'
import { useLanguage } from '../context/LanguageContext'

const ForgotPassword = () => {
  const { t } = useLanguage()
  const [email, setEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    setMessage('')

    try {
      const response = await api.post('/api/forgotpassword', { email })
      if (response.data.success) {
        setMessage(t('If {0} has an account, a link to set a new password is on its way. It can take a few minutes. Check your spam folder too.', [email]))
      } else {
        setError(response.data.message || t('Something went wrong'))
      }
    } catch (err) {
      if (err.response && err.response.data && err.response.data.message) {
        setError(err.response.data.message)
      } else {
        setError(t('An error occurred. Please try again.'))
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      title="Forgot your password?"
      subtitle="Enter the email of your account and we'll send you a link to set a new one"
    >
      {error && <div className="alert error" role="alert">{error}</div>}
      {message && <div className="alert success" role="status">{message}</div>}

      <form onSubmit={handleSubmit} className="login-form">
        <div className="form-field">
          <label htmlFor="email">{t('Email Address')}</label>
          <input
            id="email"
            type="email"
            placeholder={t('Enter your email')}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            autoComplete="email"
            className="input-field"
          />
        </div>

        <button type="submit" className="submit-btn" disabled={loading} style={{ marginTop: '12px' }}>
          {loading ? t('Sending...') : t('Send the link')}
        </button>

        <div className="login-footer" style={{ marginTop: '32px', textAlign: 'center' }}>
          <span className="footer-text" style={{ marginRight: '8px' }}>{t('Remember your password?')}</span>
          <Link to="/login" style={{ color: 'var(--accent)', textDecoration: 'none', fontWeight: '600' }}>{t('Log in')}</Link>
        </div>
      </form>
    </AuthLayout>
  )
}

export default ForgotPassword
