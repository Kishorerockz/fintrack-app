import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useLanguage } from '../../context/LanguageContext'
import { useToast } from '../Toast'
import api from '../../services/api'

const FIELDS = [
  { name: 'current_password', id: 'currentPassword', label: 'Current Password', autoComplete: 'current-password' },
  { name: 'new_password', id: 'newPassword', label: 'New Password', autoComplete: 'new-password' },
  { name: 'confirm_password', id: 'confirmPassword', label: 'Confirm New Password', autoComplete: 'new-password' }
]

const PasswordForm = ({ onDone }) => {
  const { t } = useLanguage()
  const { showToast } = useToast()
  const navigate = useNavigate()
  const [values, setValues] = useState({ current_password: '', new_password: '', confirm_password: '' })
  const [visible, setVisible] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (values.new_password !== values.confirm_password) return setError('New passwords do not match!')
    if (!/^(?=.*[a-zA-Z])(?=.*\d).{8,}$/.test(values.new_password)) return setError('Use at least 8 characters, with a letter and a number.')

    setSaving(true)
    setError('')
    try {
      const { data } = await api.put('/api/auth/change-password', { current_password: values.current_password, new_password: values.new_password })
      // The old login ended with the old password
      localStorage.setItem('token', data.access_token)
      localStorage.setItem('refresh_token', data.refresh_token)
      showToast('Password changed. Your other devices are logged out.', 'success')
      onDone()
    } catch (err) {
      console.error('Failed to change password:', err)
      setError(err.response?.data?.message || 'Failed to change password. Please try again.')
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      {FIELDS.map(({ name, id, label, autoComplete }) => (
        <div className="form-group" key={name}>
          <label htmlFor={id}>{t(label)}</label>
          <input id={id} type={visible ? 'text' : 'password'} autoComplete={autoComplete} required value={values[name]} onChange={(e) => setValues({ ...values, [name]: e.target.value })} />
        </div>
      ))}
      <label className="form-check"><input type="checkbox" checked={visible} onChange={(e) => setVisible(e.target.checked)} /> {t('Show passwords')}</label>
      {error && <p className="record-error" role="alert">{t(error)}</p>}
      <div className="record-form-actions">
        <button type="submit" className="dash-primary-btn" disabled={saving}>{saving ? t('Changing...') : t('Update Password')}</button>
      </div>
      <button type="button" className="link-button" onClick={() => navigate('/forgot-password')}>{t('Forgot current password?')}</button>
    </form>
  )
}

export default PasswordForm
