import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import PageHeader from '../components/PageHeader'
import RecordRow from '../components/RecordRow'
import AccountSelect from '../components/AccountSelect'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { refreshMoney } from '../lib/queryClient'
import { categoryIcon } from '../lib/categories'
import { formatDay } from '../lib/dates'
import api from '../services/api'
import '../styles/phone-payments.css'

const PHONES = [['android', 'Android'], ['iphone', 'iPhone']]

const STEPS = {
  android: [
    { text: 'Install the free app MacroDroid from the Play Store.' },
    { text: 'Tap "Add Macro". As the trigger, choose "SMS Received", from any number, with content that contains:', code: 'Rs' },
    { text: 'Some banks leave out "Rs". Add a second "SMS Received" trigger to the same macro, with content that contains:', code: 'debited' },
    { text: 'As the action, choose "HTTP Request" with the method POST, and paste your private link as the URL.' },
    { text: 'Under "Content Body", choose the type text/plain and enter:', code: '{sms_message}' },
    { text: 'Save the macro, and allow MacroDroid to read SMS when it asks.' },
    { text: 'To catch payment app alerts too, add a second macro. Use the trigger "Notification Received" for your bank app, Google Pay, PhonePe or Paytm, and the same action with this content:', code: '{not_title} | {notification}' }
  ],
  iphone: [
    { text: 'Open the Shortcuts app, tap "Automation", then the plus button, and choose "Message".' },
    { text: 'Choose "Run Immediately". Under "Message Contains", enter:', code: 'Rs' },
    { text: 'Add the action "Get Contents of URL" and paste your private link as the URL.' },
    { text: 'Tap "Show More" and set the method to POST and the request body to JSON.' },
    { text: 'Add a text field. For its value, choose "Shortcut Input". Name the field:', code: 'text' },
    { text: 'Some banks leave out "Rs". Make a second automation like this one, with "Message Contains" set to:', code: 'debited' },
    { text: 'Do the same with "Email" instead of "Message" if your bank emails you about payments. An iPhone does not let any app read alerts from Google Pay or PhonePe.' }
  ]
}

const usePhone = () => useQuery({
  queryKey: ['phone'],
  queryFn: async () => (await api.get('/api/phone')).data,
  refetchOnMount: 'always',
  refetchInterval: 15000 // Payments arrive while the page is open
})

const PhonePayments = () => {
  const { t } = useLanguage()
  const { showToast } = useToast()
  const { formatCurrency } = useCurrency()
  const queryClient = useQueryClient()
  const { data: phone, isError } = usePhone()
  const [link, setLink] = useState('')
  const [device, setDevice] = useState(/iPhone|iPad/.test(navigator.userAgent) ? 'iphone' : 'android')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  const run = async (request, done) => {
    setBusy(true)
    try {
      const { data } = await request()
      done(data)
      queryClient.invalidateQueries({ queryKey: ['phone'] })
    } catch (error) {
      showToast(error.response?.data?.message || 'Something went wrong. Please try again.', 'error')
    } finally {
      setBusy(false)
    }
  }

  const createLink = () => {
    if (phone?.connected && !window.confirm(t('Make a new link? The old one stops working, so you need to change it on your phone.'))) return
    run(() => api.post('/api/phone/link'), data => setLink(data.link))
  }

  const disconnect = () => {
    if (!window.confirm(t('Disconnect your phone? Payments already saved stay in your history.'))) return
    run(() => api.delete('/api/phone'), () => { setLink(''); showToast('Phone disconnected', 'success') })
  }

  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text)
      showToast('Copied', 'success')
    } catch {
      showToast('Could not copy it. Select the text and copy it yourself.', 'error')
    }
  }

  const paste = (e) => {
    e.preventDefault()
    run(() => api.post('/api/phone/paste', { message }), data => {
      showToast(data.message, data.saved ? 'success' : 'warning')
      if (!data.saved) return
      setMessage('')
      refreshMoney(queryClient)
    })
  }

  return (
    <>
      <div className="dashboard-content">
        <PageHeader title={t('phone_payments')} subtitle="Payments you make in other apps, added to your history by your phone" />

        <div className="phone-layout">
          <section className="panel">
            <h2>{t('Connect your phone')}</h2>
            <p>{t('Your bank sends a message when you pay with any app. Your phone passes it on to your private link, and the payment appears in your history.')}</p>

            {isError && <p className="record-error" role="alert">{t('Could not check your phone. Please reload the page.')}</p>}

            {phone?.connected && (
              <p className="phone-status" role="status">
                <i className={`fas ${phone.last_message_at ? 'fa-circle-check' : 'fa-clock'}`} aria-hidden="true"></i>
                {phone.last_message_at
                  ? <span>{t('Last message: {0}', [new Date(phone.last_message_at * 1000).toLocaleString()])}. {t(phone.last_result)}.</span>
                  : <span>{t('Your link is ready. Waiting for the first message from your phone.')}</span>}
              </p>
            )}

            {link && (
              <div className="phone-link">
                <label htmlFor="phone-link">{t('Your private link')}</label>
                <div>
                  <input id="phone-link" readOnly value={link} onFocus={(e) => e.target.select()} />
                  <button className="dash-primary-btn" onClick={() => copy(link)}>{t('Copy')}</button>
                </div>
                <small>{t('Copy it now, because it is shown only once. Anyone who has it can add payments to your history, but not read anything.')}</small>
              </div>
            )}

            {phone && (
              <div className="phone-actions">
                {!link && (
                  <button className={phone.connected ? 'btn-quiet' : 'dash-primary-btn'} onClick={createLink} disabled={busy}>
                    {phone.connected ? t('Make a new link') : t('Get my private link')}
                  </button>
                )}
                {phone.connected && <button className="btn-quiet" onClick={disconnect} disabled={busy}>{t('Disconnect')}</button>}
              </div>
            )}

            {phone?.connected && (
              <AccountSelect
                value={phone.account_id}
                onChange={(e) => run(() => api.put('/api/phone', { account_id: e.target.value }), () => showToast('Saved', 'success'))}
              />
            )}

            <div className="segmented" role="group" aria-label={t('Kind of phone')}>
              {PHONES.map(([key, label]) => (
                <button key={key} className={device === key ? 'active' : ''} aria-pressed={device === key} onClick={() => setDevice(key)}>{label}</button>
              ))}
            </div>
            <ol className="phone-steps">
              {STEPS[device].map(({ text, code }) => (
                <li key={text}>
                  {t(text)}
                  {code && <button type="button" onClick={() => copy(code)} title={t('Copy')}><code>{code}</code></button>}
                </li>
              ))}
            </ol>
            <p className="phone-hint">{t('Menu names can differ a little between versions. FinTrack reads each message, keeps only the payment and throws the text away.')}</p>
          </section>

          <div className="phone-side">
            <form className="panel" onSubmit={paste}>
              <h2><label htmlFor="phone-message">{t('Add one by hand')}</label></h2>
              <p>{t('Paste a payment message from your bank, and FinTrack fills in the rest.')}</p>
              <textarea id="phone-message" rows="4" maxLength="3000" required value={message} onChange={(e) => setMessage(e.target.value)} />
              <button type="submit" className="dash-primary-btn" disabled={busy}>{t('Add payment')}</button>
            </form>

            <section className="panel record-list">
              <h2>{t('Latest from your phone')}</h2>
              {!phone?.recent.length ? <p className="record-empty">{t('Nothing yet. New payments appear here and under Transactions.')}</p> : phone.recent.map(p => (
                <RecordRow
                  key={p.kind + p.id}
                  icon={p.kind === 'income' ? 'fa-money-bill-wave' : categoryIcon(p.category)}
                  title={p.name || t(p.category)}
                  detail={`${t(p.category)}, ${formatDay(p.date)}`}
                  amount={(p.kind === 'income' ? '+' : '−') + formatCurrency(p.amount)}
                />
              ))}
            </section>
          </div>
        </div>
      </div>
    </>
  )
}

export default PhonePayments
