import { useState } from 'react'
import PublicPage from '../components/PublicPage'
import api from '../services/api'
import { useLanguage } from '../context/LanguageContext'

const Contact = () => {
  const { t } = useLanguage()
  const [form, setForm] = useState({ email: '', message: '' })
  const [status, setStatus] = useState(null) // { ok, text } after sending
  const [sending, setSending] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSending(true)
    setStatus(null)
    try {
      const { data } = await api.post('/api/contact', form)
      setStatus({ ok: true, text: data.message })
      setForm({ email: '', message: '' })
    } catch (error) {
      setStatus({ ok: false, text: error.response?.data?.message || 'Your message could not be sent. Please try again later.' })
    } finally {
      setSending(false)
    }
  }

  return (
    <PublicPage title="Contact support">
      <p>{t('Trouble logging in, a question, or something not working? Write to us and we will reply by email.')}</p>
      <form onSubmit={handleSubmit}>
        <label htmlFor="contact-email">{t('Your email')}</label>
        <input id="contact-email" type="email" autoComplete="email" required value={form.email}
          onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <label htmlFor="contact-message">{t('Message')}</label>
        <textarea id="contact-message" rows="6" maxLength={2000} required value={form.message}
          onChange={(e) => setForm({ ...form, message: e.target.value })} />
        <p className="public-page-hint">{t('Never send us your password or bank details.')}</p>
        <button type="submit" className="public-page-button" disabled={sending}>{sending ? t('Sending...') : t('Send message')}</button>
      </form>
      {status && <p role="status" className={status.ok ? 'good' : 'bad'}>{status.text}</p>}
    </PublicPage>
  )
}

export default Contact
