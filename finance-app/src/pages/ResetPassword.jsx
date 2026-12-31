import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import api from '../services/api'
import AuthLayout from '../components/AuthLayout'
import { useLanguage } from '../context/LanguageContext'

const ResetPassword = () => {
    const { t } = useLanguage()
    const { token } = useParams()
    const [password, setPassword] = useState('')
    const [confirmPassword, setConfirmPassword] = useState('')
    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')
    const [expired, setExpired] = useState(false)
    const [success, setSuccess] = useState(false)
    const navigate = useNavigate()

    const handleSubmit = async (e) => {
        e.preventDefault()
        setError('')

        if (!token) {
            setError(t('Invalid reset link.'))
            return
        }

        if (password.length < 8) {
            setError(t('Password must be at least 8 characters long'))
            return
        }

        if (password !== confirmPassword) {
            setError(t('Passwords do not match'))
            return
        }

        setLoading(true)

        try {
            const response = await api.put(`/api/resetpassword/${token}`, {
                password
            })

            if (response.data.success) {
                setSuccess(true)
                setTimeout(() => {
                    navigate('/login?auth_sheet=open')
                }, 3000)
            } else {
                setError(response.data.message || t('Password reset failed'))
            }
        } catch (err) {
            setError(err.response?.data?.message || t('Your password was not changed. Please try again.'))
            setExpired(Boolean(err.response?.data?.expired))
        } finally {
            setLoading(false)
        }
    }

    if (success) {
        return (
            <AuthLayout
                title="Your password is changed"
                subtitle="Every other device has been logged out"
            >
                <p>{t('Taking you to the login page.')} <Link to="/login?auth_sheet=open">{t('Log in now')}</Link></p>
            </AuthLayout>
        )
    }

    return (
        <AuthLayout
            title="Set a new password"
            subtitle="At least 8 characters, with a letter and a number"
        >
            {error && (
                <div className="alert error" role="alert">
                    {error} {expired && <Link to="/forgot-password">{t('Send me a new link')}</Link>}
                </div>
            )}

            <form onSubmit={handleSubmit} className="login-form">
                <div className="form-field">
                    <label htmlFor="password">{t('New Password')}</label>
                    <input
                        type="password"
                        id="password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder={t('Min 8 characters')}
                        required
                        autoComplete="new-password"
                        minLength="8"
                        className="input-field"
                    />
                </div>

                <div className="form-field" style={{ marginTop: '16px' }}>
                    <label htmlFor="confirmPassword">{t('Confirm Password')}</label>
                    <input
                        type="password"
                        id="confirmPassword"
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        placeholder={t('Repeat new password')}
                        required
                        autoComplete="new-password"
                        className="input-field"
                    />
                </div>

                <button type="submit" className="submit-btn" disabled={loading} style={{ marginTop: '32px' }}>
                    {loading ? t('Saving...') : t('Save password')}
                </button>
            </form>
        </AuthLayout>
    )
}

export default ResetPassword
