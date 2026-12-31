import { useState } from 'react'
import { useLanguage } from '../../context/LanguageContext'
import { useToast } from '../Toast'
import api from '../../services/api'

const GeminiKeyForm = ({ onDone }) => {
  const { t } = useLanguage()
  const { showToast } = useToast()
  const [key, setKey] = useState('')
  const [visible, setVisible] = useState(false)
  const [saving, setSaving] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      await api.post('/api/user/api-key', { api_key: key.trim() })
      showToast('API Key saved successfully! You can now use AI features.', 'success')
      onDone(true)
    } catch (error) {
      console.error('Failed to save API key:', error)
      showToast('Failed to save API key. Please try again.', 'error')
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <p>{t('Use your own Google Gemini key for the AI chat and insights. You can get one from')} <a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noopener noreferrer">Google AI Studio</a>.</p>
      <div className="form-group">
        <label htmlFor="apiKey">{t('Gemini API Key')}</label>
        <input id="apiKey" type={visible ? 'text' : 'password'} value={key} onChange={(e) => setKey(e.target.value)} placeholder="AIzaSy..." autoComplete="off" required />
      </div>
      <label className="form-check"><input type="checkbox" checked={visible} onChange={(e) => setVisible(e.target.checked)} /> {t('Show key')}</label>
      <p>{t('Your key is saved encrypted and never shown again.')}</p>
      <div className="record-form-actions">
        <button type="submit" className="dash-primary-btn" disabled={saving || !key.trim()}>{saving ? t('Saving...') : t('Save API Key')}</button>
      </div>
    </form>
  )
}

export default GeminiKeyForm
