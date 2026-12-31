import { useState } from 'react'
import { Link } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import RichText from '../components/RichText'
import { useLanguage } from '../context/LanguageContext'
import { useToast } from '../components/Toast'
import api from '../services/api'

const FIRST_STEPS = [
  { to: '/accounts', title: 'Add your accounts', text: 'Bank accounts, cards and cash, with what is in them today.' },
  { to: '/income', title: 'Log your income', text: 'Salaries and other money coming in.' },
  { to: '/add_expense', title: 'Add your expenses', text: 'Type them in, or scan a receipt.' },
  { to: '/budget', title: 'Set a monthly budget', text: 'The dashboard then shows how much you have left.' }
]

const FAQS = [
  {
    question: 'Can payments from Google Pay or PhonePe appear by themselves?',
    answer: 'Yes. Connect your phone in the [Phone Payments](/phone-payments) tab under Transactions. It passes on the messages your bank sends about each payment.'
  },
  {
    question: 'How do I set a budget?',
    answer: 'Open [Budgets & Goals](/budget). Set one amount for the whole month, or use the Category Budgets tab for limits on food, transport and so on.'
  },
  {
    question: 'Can I import from my bank?',
    answer: 'Yes, from a CSV file. Download a statement from your bank, then open the [CSV Import](/csv-import) tab under Transactions.'
  },
  {
    question: 'How do I change or delete an expense?',
    answer: 'Open [Transactions](/transactions) and use the pencil or bin next to it. You can also search for it at the top of any page.'
  },
  {
    question: 'Where are my subscriptions?',
    answer: 'FinTrack looks for charges that repeat in your expenses and lists them in the [Subscriptions](/subscriptions) tab under Transactions.'
  },
  {
    question: 'How do I share expenses with someone?',
    answer: 'Create a [shared workspace](/shared-workspaces) and invite them. Then choose the workspace under "Share with" when you add an expense. Other expenses stay private.'
  },
  {
    question: 'How do I download or delete my data?',
    answer: 'Both are in [Settings, under Account and Data](/settings?tab=account).'
  }
]

const HelpCenter = () => {
  const { t } = useLanguage()
  const { showToast } = useToast()
  const [message, setMessage] = useState('')
  const [sending, setSending] = useState(false)

  const handleContactSupport = async (e) => {
    e.preventDefault()
    setSending(true)
    try {
      const { data } = await api.post('/api/support', { message })
      showToast(data.message, 'success')
      setMessage('')
    } catch (error) {
      showToast(error.response?.data?.message || 'Your message could not be sent. Please try again later.', 'error')
    } finally {
      setSending(false)
    }
  }

  return (
    <>
      <div className="dashboard-content">
        <PageHeader title={t('help_center')} subtitle="How FinTrack works, and a way to reach us" />

        <section className="panel">
          <div className="panel-header"><h2>{t('user_guide')}</h2></div>
          <ol className="steps">
            {FIRST_STEPS.map(step => (
              <li key={step.to}>
                <Link to={step.to}>{t(step.title)}</Link>
                <span>{t(step.text)}</span>
              </li>
            ))}
          </ol>
        </section>

        <div className="panel-grid">
          <section className="panel">
            <div className="panel-header"><h2>{t('faq')}</h2></div>
            {FAQS.map(faq => (
              <details key={faq.question} className="faq">
                <summary>{t(faq.question)}</summary>
                <p><RichText text={faq.answer} /></p>
              </details>
            ))}
          </section>

          <section className="panel">
            <div className="panel-header"><h2>{t('contact_support')}</h2></div>
            <form onSubmit={handleContactSupport} className="support-form">
              <textarea
                aria-label={t('contact_support')}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder={t('How can we help? We reply to your account email.')}
                rows="6"
                maxLength={2000}
                required
              />
              <button type="submit" className="dash-primary-btn" disabled={sending || !message.trim()}>
                {t('email_support')}
              </button>
            </form>
          </section>
        </div>
      </div>
    </>
  )
}

export default HelpCenter
