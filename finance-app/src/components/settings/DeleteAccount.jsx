import { useState } from 'react'
import { useLanguage } from '../../context/LanguageContext'
import { useToast } from '../Toast'
import GoogleConfirm from '../GoogleConfirm'
import api from '../../services/api'

const DeleteAccount = () => {
  const { t } = useLanguage()
  const { showToast } = useToast()
  const [word, setWord] = useState('')
  const [password, setPassword] = useState('')
  const [deleting, setDeleting] = useState(false)
  const isSure = word === 'DELETE'

  /** proof is { password } or { google_token } */
  const remove = async (proof) => {
    if (!isSure) return
    setDeleting(true)
    try {
      await api.delete('/api/user/delete-account', { data: proof })
      showToast('Account deleted successfully', 'success')
      window.location.href = '/login' // A fresh start clears everything
    } catch (error) {
      console.error('Failed to delete account:', error)
      showToast(error.response?.data?.message || 'Failed to delete account. Please try again.', 'error')
      setDeleting(false)
    }
  }

  return (
    <form onSubmit={(e) => { e.preventDefault(); remove({ password }) }}>
      <p>{t('This will permanently delete your account and all data including expenses, budgets, and savings.')}</p>
      <div className="form-group">
        <label htmlFor="deleteConfirm">{t('Type')} DELETE {t('to confirm:')}</label>
        <input id="deleteConfirm" type="text" value={word} onChange={(e) => setWord(e.target.value)} placeholder="DELETE" autoComplete="off" />
      </div>
      <div className="form-group">
        <label htmlFor="deletePassword">{t('Enter your password to confirm:')}</label>
        <input id="deletePassword" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
      </div>
      {isSure && <GoogleConfirm onConfirm={(google_token) => remove({ google_token })} onError={() => showToast('Google sign-in failed', 'error')} />}
      <div className="record-form-actions">
        <button type="submit" className="dash-primary-btn danger" disabled={deleting || !isSure || !password}>{deleting ? t('Deleting...') : t('Permanently Delete Account')}</button>
      </div>
    </form>
  )
}

export default DeleteAccount
