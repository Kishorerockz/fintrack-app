import { useEffect, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import PublicPage from '../components/PublicPage'
import api from '../services/api'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'

/** Opened from the link in the email. The person must be logged in, see verify_email_endpoint on the server. */
const VerifyEmail = () => {
  const { t } = useLanguage()
  const { isAuthenticated, loading } = useAuth()
  const location = useLocation()
  const token = useSearchParams()[0].get('token')
  const [result, setResult] = useState(null) // { ok, text }

  useEffect(() => {
    if (!isAuthenticated || !token) return
    api.post('/api/auth/verify-email', { token })
      .then(() => setResult({ ok: true, text: 'Your email is confirmed. You can always get back into your account with it.' }))
      .catch(error => setResult({ ok: false, text: error.response?.data?.message || 'Something went wrong. Please try again.' }))
  }, [isAuthenticated, token])

  if (!loading && !isAuthenticated) {
    return (
      <PublicPage title="Confirm your email">
        <p>{t('Log in to your account first, and your email is confirmed.')}</p>
        <Link to="/login?auth_sheet=open" state={{ from: location }} className="public-page-button">{t('Log in')}</Link>
        <p className="public-page-hint">{t("Didn't make a FinTrack account? Then someone typed your address by mistake. You can close this page and ignore the email.")}</p>
      </PublicPage>
    )
  }

  const shown = token ? result : { ok: false, text: 'This link is not complete. Open it from the email again.' }
  return (
    <PublicPage title="Confirm your email">
      <p role="status" className={shown && (shown.ok ? 'good' : 'bad')}>{shown ? t(shown.text) : t('loading')}</p>
      {shown && <Link to="/dashboard" className="public-page-button">{t('Go to your dashboard')}</Link>}
    </PublicPage>
  )
}

export default VerifyEmail
