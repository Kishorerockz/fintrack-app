import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../services/api'
import { useToast } from './Toast'
import { useLanguage } from '../context/LanguageContext'

const DISMISSED = 'profile-prompt-dismissed'

/** Asks for the missing parts of the profile, or to confirm the email, without getting in the way */
const ProfileNote = () => {
  const { t } = useLanguage()
  const { showToast } = useToast()
  const [isShown, setIsShown] = useState(false)
  const [email, setEmail] = useState('') // Set while it is not confirmed

  useEffect(() => {
    let isCurrent = true
    api.get('/api/profile').then(({ data }) => {
      const isIncomplete = ['full_name', 'age', 'occupation', 'monthly_income'].some(field => data[field] == null || data[field] === '')
      if (!isCurrent) return
      setIsShown(isIncomplete && localStorage.getItem(DISMISSED) !== 'true')
      setEmail(data.email_verified ? '' : data.email || '')
    }).catch(() => { /* The dashboard works without it */ })
    return () => { isCurrent = false }
  }, [])

  if (email) {
    const resend = async () => {
      try {
        await api.post('/api/auth/resend-verification', { email })
        showToast('Sent. Check your inbox and your spam folder.', 'success')
      } catch (error) {
        showToast(error.response?.status === 429
          ? 'You asked for this a few times already. Please try again in 15 minutes.'
          : error.response?.data?.message || 'Something went wrong. Please try again.', 'error')
      }
      setEmail('')
    }
    return (
      <aside className="panel profile-note">
        <p>{t('Confirm that {0} is your email address, so you can always get back into your account.', [email])}</p>
        <button className="btn-quiet" onClick={resend}>{t('Send me the link')}</button>
      </aside>
    )
  }

  if (!isShown) return null

  const dismiss = () => {
    localStorage.setItem(DISMISSED, 'true')
    setIsShown(false)
  }

  return (
    <aside className="panel profile-note">
      <p>{t('Add your age, job and income to your profile, and the AI can give advice that fits you.')}</p>
      <Link to="/edit_profile">{t('Complete profile')}</Link>
      <button className="btn-quiet" onClick={dismiss}>{t('Not now')}</button>
    </aside>
  )
}

export default ProfileNote
