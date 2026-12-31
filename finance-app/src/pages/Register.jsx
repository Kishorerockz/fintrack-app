import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import AuthLayout from '../components/AuthLayout'

const Register = () => {
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    phone_number: '',
    password: '',
    full_name: '',
    currency: 'INR'
  })
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirmPassword, setShowConfirmPassword] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()
  const { register } = useAuth()
  const { t } = useLanguage()

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    })
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')

    // Validate password match
    if (formData.password !== confirmPassword) {
      setError(t('Passwords do not match'))
      return
    }

    setLoading(true)

    try {
      const result = await register(formData)
      if (result && result.success) {
        setSuccess(t('Account created successfully!'))
        setTimeout(() => navigate('/login'), 2000)
      } else {
        setError(result.message || t('Registration failed'))
      }
    } catch (err) {
      console.error('Registration error:', err)
      const errorMessage = err.response?.data?.message || err.message || 'An error occurred during registration'
      setError(errorMessage)
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      title="Create Account"
      subtitle="Start your journey to financial freedom"
    >
      {error && <div className="alert error">{error}</div>}
      {success && <div className="alert success">{success}</div>}

      <form onSubmit={handleSubmit} className="login-form">
        <div className="form-field">
          <label htmlFor="full_name">{t('Full Name')}</label>
          <input
            id="full_name"
            type="text"
            name="full_name"
            placeholder="John Doe"
            value={formData.full_name}
            onChange={handleChange}
            required
            className="input-field"
          />
        </div>

        <div className="form-field">
          <label htmlFor="username">{t('Username')}</label>
          <input
            id="username"
            type="text"
            name="username"
            placeholder="johndoe123"
            value={formData.username}
            onChange={handleChange}
            required
            className="input-field"
          />
        </div>

        <div className="form-field">
          <label htmlFor="email">{t('Email Address')}</label>
          <input
            id="email"
            type="email"
            name="email"
            placeholder="john@example.com"
            value={formData.email}
            onChange={handleChange}
            required
            className="input-field"
          />
        </div>

        <div className="form-field">
          <label htmlFor="password">{t('Password')}</label>
          <div className="password-input-wrapper">
            <input
              id="password"
              type={showPassword ? "text" : "password"}
              name="password"
              placeholder={t('Create a strong password')}
              value={formData.password}
              onChange={handleChange}
              required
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

        <div className="form-field">
          <label htmlFor="confirmPassword">{t('Confirm Password')}</label>
          <div className="password-input-wrapper">
            <input
              id="confirmPassword"
              type={showConfirmPassword ? "text" : "password"}
              name="confirmPassword"
              placeholder={t('Confirm your password')}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
              className="input-field"
            />
            <button
              type="button"
              className="password-toggle"
              onClick={() => setShowConfirmPassword(!showConfirmPassword)}
              aria-label={showConfirmPassword ? t('Hide confirmed password') : t('Show confirmed password')}
              aria-pressed={showConfirmPassword}
            >
              <i className={`fas ${showConfirmPassword ? 'fa-eye-slash' : 'fa-eye'}`} aria-hidden="true"></i>
            </button>
          </div>
        </div>

        <button type="submit" className="submit-btn" disabled={loading} style={{ marginTop: '12px' }}>
          {loading ? t('Creating account...') : t('Create Account')}
        </button>
      </form>

      <div className="login-footer" style={{ marginTop: '32px', textAlign: 'center' }}>
        <span className="footer-text" style={{ color: 'rgba(255,255,255,0.6)', marginRight: '8px' }}>{t('Already have an account?')}</span>
        <Link to="/login?auth_sheet=open" style={{ color: 'var(--accent)', textDecoration: 'none', fontWeight: '600' }}>{t('Sign In')}</Link>
      </div>
    </AuthLayout>
  )
}

export default Register
