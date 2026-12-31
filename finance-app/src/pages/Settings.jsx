import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import Sheet from '../components/Sheet'
import TwoFactorSetup from '../components/TwoFactorSetup'
import CategoryList from '../components/settings/CategoryList'
import DeleteAccount from '../components/settings/DeleteAccount'
import GeminiKeyForm from '../components/settings/GeminiKeyForm'
import PasswordForm from '../components/settings/PasswordForm'
import { FormSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { usePreferences } from '../context/PreferencesContext'
import { useTheme } from '../context/ThemeContext'
import { DATE_STYLES, dateExample, formatDay } from '../lib/dates'
import api from '../services/api'
import { askToNotify, connectDevice, isDeviceConnected, notificationPermission, sendTest } from '../services/notificationService'
import '../styles/dashboard-redesign.css'
import '../styles/settings.css'

const same = (values) => values.map(value => [value, value])
const capital = (values) => values.map(value => [value, value[0].toUpperCase() + value.slice(1)])

const CURRENCIES = [
  ['INR', '₹ Indian Rupee (INR)'], ['USD', '$ US Dollar (USD)'], ['EUR', '€ Euro (EUR)'], ['GBP', '£ British Pound (GBP)'],
  ['JPY', '¥ Japanese Yen (JPY)'], ['CNY', '¥ Chinese Yuan (CNY)'], ['AUD', 'A$ Australian Dollar (AUD)'], ['CAD', 'C$ Canadian Dollar (CAD)']
]
const PAGES = [
  ['dashboard', 'Dashboard'], ['add_expense', 'Add Expense'], ['ai-insights', 'AI Insights'],
  ['budget-goals', 'Budget Goals'], ['debt-manager', 'Debt Manager'], ['analytics', 'Analytics']
]
const LOGOUT = [[15, '15 minutes'], [30, '30 minutes'], [60, '1 hour'], [120, '2 hours'], [0, 'Never']]
const CHAT_DAYS = [7, 14, 30, 60, 90, 0] // 0 = forever
const THRESHOLDS = [50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100]
const REMINDER_DAYS = [1, 2, 3, 5, 7, 10, 14, 21, 30]

/** One setting: its name on the left and its control on the right */
const Row = ({ title, text, id, children }) => (
  <div className="setting">
    <div>
      {id ? <label htmlFor={id}>{title}</label> : <strong>{title}</strong>}
      {text && <p>{text}</p>}
    </div>
    {children}
  </div>
)

const Settings = () => {
  const { language, setLanguage, t } = useLanguage()
  const { theme, changeTheme } = useTheme()
  const { preferences, updatePreferences, refreshPreferences, loading } = usePreferences()
  const { showToast } = useToast()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const tab = searchParams.get('tab') // Links from other pages open a group
  const [query, setQuery] = useState('')
  const [sheet, setSheet] = useState(null)
  const [hasKey, setHasKey] = useState(false)
  const [memberSince, setMemberSince] = useState(null)
  const [permission, setPermission] = useState(notificationPermission)
  const [connected, setConnected] = useState(isDeviceConnected)
  const [exporting, setExporting] = useState(false)

  useEffect(() => {
    api.get('/api/user/api-key').then(({ data }) => setHasKey(data.has_key)).catch(error => console.error('Failed to fetch API key status:', error))
    api.get('/api/user/account-stats').then(({ data }) => setMemberSince(data.account_created)).catch(error => console.error('Failed to fetch account stats:', error))
  }, [])

  useEffect(() => {
    if (loading || !tab) return
    const timer = setTimeout(() => document.getElementById(`settings-${tab}`)?.scrollIntoView(), 60) // After the page has scrolled to its top
    return () => clearTimeout(timer)
  }, [tab, loading])

  if (loading) return <div className="dashboard-content"><FormSkeleton /></div>

  const save = (key, value) => updatePreferences({ [key]: value }, { onError: () => showToast('Could not save. Please try again.', 'error') })

  const test = () => sendTest(t('Notifications are on'), t('Budget warnings, due bills and invitations will appear here.'))

  const turnOnNotifications = async () => {
    const answer = await askToNotify()
    setPermission(answer)
    if (answer === 'granted') {
      setConnected(await connectDevice())
      test()
    }
  }

  const testNotification = async () => {
    setConnected(await connectDevice())
    const shown = await test()
    showToast(shown ? 'Test notification sent!' : 'Your browser did not show it. Check its notification settings.', shown ? 'success' : 'error')
  }

  const exportData = async (format) => {
    setExporting(true)
    try {
      const { data } = await api.get(`/api/user/export/${format}`, { responseType: 'blob' })
      const link = document.createElement('a')
      link.href = URL.createObjectURL(new Blob([data]))
      link.download = `fintrack_export_${new Date().toISOString().replace(/[:.]/g, '-')}.${format === 'json' ? 'json' : 'zip'}`
      link.click()
      URL.revokeObjectURL(link.href)
      showToast(t('Data exported as {0} successfully!', [format.toUpperCase()]), 'success')
    } catch (error) {
      console.error('Failed to export data:', error)
      showToast('Failed to export data. Please try again.', 'error')
    } finally {
      setExporting(false)
    }
  }

  const restoreDefaults = async () => {
    if (!window.confirm(t('Are you sure you want to restore all settings to default values? This will reset all your preferences.'))) return
    try {
      await api.post('/api/user/preferences/reset')
      await refreshPreferences()
      showToast('All settings have been restored to default values!', 'success')
    } catch (error) {
      console.error('Failed to restore defaults:', error)
      showToast('Failed to restore default settings. Please try again.', 'error')
    }
  }

  // The kinds of settings. `words` are only for the search.
  const choice = (key, id, title, options, { text, words, translate = true } = {}) => {
    const saved = String(preferences[key])
    const known = options.find(([value]) => String(value).toLowerCase() === saved.toLowerCase()) // It was "cash" before
    const current = known ? known[0] : saved
    return {
      title, text, words: [words, ...options.map(([, label]) => label)].join(' '),
      row: (
        <Row key={id} id={id} title={t(title)} text={text && t(text)}>
          <select id={id} value={current} onChange={(e) => save(key, typeof options[0][0] === 'number' ? Number(e.target.value) : e.target.value)}>
            {!known && <option value={current}>{current}</option>}
            {options.map(([value, label]) => <option key={value} value={value}>{translate ? t(label) : label}</option>)}
          </select>
        </Row>
      )
    }
  }

  const toggle = (key, title, text, words) => ({
    title, text, words,
    row: (
      <label key={key} className="setting">
        <div><strong>{t(title)}</strong>{text && <p>{t(text)}</p>}</div>
        <input type="checkbox" role="switch" className="switch" aria-label={t(title)} checked={Boolean(preferences[key] ?? true)} onChange={(e) => save(key, e.target.checked)} />
      </label>
    )
  })

  const segments = (title, options, current, onPick, words) => ({
    title, words: [words, ...options.map(([, label]) => label)].join(' '),
    row: (
      <Row key={title} title={t(title)}>
        <div className="segmented" role="group" aria-label={t(title)}>
          {options.map(([value, label]) => <button key={value} type="button" className={current === value ? 'active' : ''} aria-pressed={current === value} onClick={() => onPick(value)}>{label}</button>)}
        </div>
      </Row>
    )
  })

  /** Opens a sheet or page, or does something */
  const action = (title, text, onClick, { words, danger } = {}) => ({
    title, text, words,
    row: (
      <button key={title} type="button" className={`setting${danger ? ' danger' : ''}`} onClick={onClick}>
        <span><strong>{t(title)}</strong>{text && <small>{t(text)}</small>}</span>
        <i className="fas fa-chevron-right" aria-hidden="true"></i>
      </button>
    )
  })

  const device = {
    title: 'Notifications on this device', words: 'phone push browser test',
    row: (
      <Row key="device" title={t('Notifications on this device')} text={t(permission === 'unsupported'
        ? "This browser can't show notifications. On an iPhone, install the app first."
        : permission === 'denied' ? 'Blocked - Enable in browser settings'
          : permission === 'granted' && !connected
            ? 'Budget warnings, due bills and invitations. In this browser they only appear while FinTrack is open.'
            : 'Budget warnings, due bills and invitations, also while FinTrack is closed. They come between 8 am and 10 pm.')}>
        {permission === 'granted' && <button type="button" className="btn-quiet" onClick={testNotification}>{t('Test')}</button>}
        {permission === 'default' && <button type="button" className="dash-primary-btn" onClick={turnOnNotifications}>{t('Turn on')}</button>}
      </Row>
    )
  }

  const groups = [
    {
      id: 'general', title: 'appearance', icon: 'fa-palette', items: [
        segments('language', [['en', 'English'], ['ta', 'தமிழ்'], ['hi', 'हिंदी']], language, setLanguage, 'Tamil Hindi'),
        segments('Theme', [['system', t('system_mode')], ['light', t('light_mode')], ['dark', t('dark_mode')]], theme, changeTheme, 'colour color dark light night'),
        choice('font_size', 'fontSize', 'Font Size', capital(['small', 'medium', 'large', 'x-large'])),
        toggle('private_mode', 'private_mode', 'Blur sensitive financial data (useful for screen sharing)', 'private mode hide amounts'),
        toggle('high_contrast', 'High Contrast', 'Increase text visibility for accessibility'),
        toggle('reduce_animations', 'Reduce Animations', 'Minimize motion effects in the UI')
      ]
    },
    {
      id: 'regional', title: 'Money and dates', icon: 'fa-coins', items: [
        choice('currency', 'currency', 'base_currency', CURRENCIES, { translate: false, words: 'currency rupee dollar' }),
        choice('date_format', 'dateFormat', 'date_format_label', Object.keys(DATE_STYLES).map(style => [style, dateExample(style)]), { translate: false, words: 'date format' }),
        choice('number_format', 'numberFormat', 'number_format_label', [['auto', t('Automatic')], ...same(['12,34,567.00', '1,000.00', '1.000,00', '1 000.00', '1000.00'])], { translate: false, words: 'number format lakh crore' })
      ]
    },
    {
      id: 'app', title: 'Home and adding expenses', icon: 'fa-house', items: [
        choice('default_page', 'defaultPage', 'Start page', PAGES),
        choice('default_budget_period', 'budgetPeriod', 'The dashboard starts with', [['daily', 'today'], ['weekly', 'last_7_days'], ['monthly', 'this_month'], ['yearly', 'all_time']]),
        choice('chart_type', 'chartType', 'Preferred Chart Type', capital(['bar', 'line', 'area'])),
        choice('default_payment_method', 'paymentMethod', 'Default Payment Method', same(['Cash', 'Credit Card', 'Debit Card', 'UPI', 'Net Banking', 'Other'])),
        choice('default_category', 'defaultCategory', 'Default Category', [['Other', 'Choose each time'], ...same(['Food', 'Transport', 'Shopping', 'Bills', 'Entertainment', 'Health', 'Education'])]),
        toggle('require_notes', 'Require Notes', 'Make notes mandatory when adding expenses')
      ]
    },
    {
      id: 'categories', title: 'Categories', icon: 'fa-tags', items: [
        action('Your Categories', 'Create your own spending categories to better organize your finances.', () => setSheet('categories'), { words: 'custom category add delete' })
      ]
    },
    {
      id: 'notifications', title: 'Notifications', icon: 'fa-bell', items: [
        device,
        toggle('notifications_enabled', 'All Notifications', 'Master switch for all notifications', 'alerts'),
        toggle('budget_alerts', 'Budget Alerts', 'Get notified when approaching budget limit'),
        preferences.budget_alerts && choice('budget_threshold', 'budgetThreshold', 'Warn me when this much of a budget is used', THRESHOLDS.map(value => [value, `${value}%`]), { translate: false, words: 'budget alert threshold percent' }),
        toggle('smart_alerts', 'Smart Limit Alerts', 'Weekly anomaly detection on your spending'),
        choice('bill_reminder_days', 'billReminderDays', 'Remind me about bills', REMINDER_DAYS.map(value => [value, value === 1 ? t('1 day before') : t('{0} days before', [value])]), { translate: false, words: 'due reminder' })
      ].filter(Boolean)
    },
    {
      id: 'ai', title: 'ai_assistant', icon: 'fa-robot', items: [
        action('Your Gemini key', hasKey ? 'API Key Configured' : 'Not set. FinTrack uses its own key, if it has one.', () => setSheet('key'), { words: 'api key google ai' }),
        choice('ai_response_language', 'aiLanguage', 'Response Style', capital(['english', 'simple', 'detailed', 'technical'])),
        choice('ai_chat_history_days', 'chatHistory', 'Show Chats From', CHAT_DAYS.map(days => [days, days === 0 ? t('Always') : t('The last {0} days', [days])]), { translate: false, words: 'chat history' }),
        toggle('ai_suggestions_enabled', 'AI Suggestions', 'Suggest a category while you type, and start new chats with an overview of your money')
      ]
    },
    {
      id: 'account', title: 'account_data', icon: 'fa-shield-halved', items: [
        action('Change Password', '', () => setSheet('password'), { words: 'security' }),
        action('Two-Factor Authentication (2FA)', 'A code from your phone when you log in, and backup codes', () => setSheet('2fa'), { words: 'security authenticator' }),
        choice('auto_logout_minutes', 'autoLogout', 'Log out when not used for', LOGOUT, { text: 'The installed app keeps you logged in, unless you choose 15 minutes.', words: 'auto logout security' }),
        action('Import Bank Statement', '', () => navigate('/csv-import'), { words: 'csv upload' }),
        {
          title: 'Download your data', words: 'export backup json csv',
          row: (
            <Row key="export" title={t('Download your data')} text={memberSince && `${t('Member since')} ${formatDay(memberSince)}`}>
              <div className="setting-buttons">
                <button type="button" className="btn-quiet" disabled={exporting} onClick={() => exportData('csv')}>CSV</button>
                <button type="button" className="btn-quiet" disabled={exporting} onClick={() => exportData('json')}>JSON</button>
              </div>
            </Row>
          )
        },
        action('Restore Defaults', 'Reset all your preferences to their default values. This will not delete your data or account.', restoreDefaults, { words: 'reset' }),
        action('Delete Account', '', () => setSheet('delete'), { danger: true, words: 'remove close' })
      ]
    }
  ]

  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean)
  const matches = ({ title, text = '', words: more = '' }, group) => {
    const all = [title, t(title), text, text && t(text), more, group.title, t(group.title)].join(' ').toLowerCase()
    return words.every(word => all.includes(word))
  }
  const shown = groups.map(group => ({ ...group, items: group.items.filter(item => matches(item, group)) })).filter(group => group.items.length > 0)

  const sheets = {
    password: ['Change Password', (close) => <PasswordForm onDone={close} />],
    '2fa': ['Two-Factor Authentication (2FA)', () => <TwoFactorSetup />],
    key: ['Your Gemini key', (close) => <GeminiKeyForm onDone={() => { setHasKey(true); close() }} />],
    categories: ['Your Categories', () => <CategoryList />],
    delete: ['Delete Account', () => <DeleteAccount />]
  }

  return (
    <div className="dashboard-content settings-page">
      <PageHeader title={t('settings')} subtitle="Your changes are saved automatically" />
      <div className="settings-search">
        <i className="fas fa-magnifying-glass" aria-hidden="true"></i>
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t('Search settings')} aria-label={t('Search settings')} />
      </div>

      <div className="settings-columns">
        <nav className="settings-index" aria-label={t('settings')}>
          {groups.map(({ id, title, icon }) => (
            <button key={id} type="button" onClick={() => { setQuery(''); setTimeout(() => document.getElementById(`settings-${id}`)?.scrollIntoView({ behavior: 'smooth' })) }}>
              <i className={`fas ${icon}`} aria-hidden="true"></i> {t(title)}
            </button>
          ))}
        </nav>
        <div>
          {shown.map(({ id, title, items }) => (
            <section key={id} id={`settings-${id}`} className="settings-group">
              <h2>{t(title)}</h2>
              <div className="panel">{items.map(item => item.row)}</div>
            </section>
          ))}
          {shown.length === 0 && <p className="panel-empty" role="status">{t('No setting matches "{0}"', [query])}</p>}
        </div>
      </div>

      {sheet && <Sheet title={t(sheets[sheet][0])} onClose={() => setSheet(null)} keepOpen={sheet !== 'categories'}>{sheets[sheet][1]}</Sheet>}
    </div>
  )
}

export default Settings
