import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import ExpenseForm, { paymentMethod } from '../components/ExpenseForm'
import ReceiptScanner from '../components/ReceiptScanner'
import { FormSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import { usePreferences } from '../context/PreferencesContext'
import { useAccounts, useAddExpense, useCategories, useExpenseTemplates, useWorkspaces } from '../hooks/useApi'
import { useCurrency } from '../hooks/useCurrency'
import { useGoBack } from '../hooks/useGoBack'
import { categoryIcon } from '../lib/categories'
import { todayISO } from '../lib/dates'
import api from '../services/api'
import '../styles/dashboard-redesign.css'

// Kept until it is saved, so leaving the page by accident loses nothing
const DRAFT = 'expense-draft'
const readDraft = () => {
  try { return JSON.parse(sessionStorage.getItem(DRAFT)) || {} } catch { return {} }
}
const isWorthKeeping = ({ amount, note }) => Boolean(amount || note?.trim())

const vibrate = (pattern) => navigator.vibrate?.(pattern)

/** Everyone the user shares a workspace with, from the first 5 workspaces */
const usePeopleToSplitWith = () => {
  const { user } = useAuth()
  const { data: workspaces } = useWorkspaces()
  const [people, setPeople] = useState([])

  useEffect(() => {
    if (!user || !workspaces?.length) return
    let isMounted = true
    Promise.all(workspaces.slice(0, 5).map(w => api.get(`/api/workspaces/${w.id}/members`).catch(() => null))).then(results => {
      if (!isMounted) return
      const members = results.flatMap(result => result?.data?.success ? result.data.members : [])
      setPeople([...new Map(members.filter(m => m.id !== user.id).map(m => [m.id, m])).values()])
    })
    return () => { isMounted = false }
  }, [user, workspaces])

  return people
}

/** A category that fits the note, asked for after a short pause */
const useCategorySuggestion = (note, category, isOn) => {
  const [suggestion, setSuggestion] = useState(null)

  useEffect(() => {
    setSuggestion(null)
    if (!isOn || note.length < 3) return
    let isCurrent = true
    const timer = setTimeout(async () => {
      try {
        const { data } = await api.post('/api/smart/suggest-category', { description: note })
        if (isCurrent && data.category !== category && data.confidence > 50) setSuggestion(data.category)
      } catch (error) {
        console.error('Category suggestion failed:', error)
      }
    }, 500)
    return () => { isCurrent = false; clearTimeout(timer) }
  }, [note, category, isOn])

  return suggestion
}

const AddExpense = () => {
  const { t } = useLanguage()
  const { preferences } = usePreferences()
  const { showToast } = useToast()
  const { symbol, formatCurrency, toInput, toBase } = useCurrency()
  const [searchParams] = useSearchParams()
  const openedFrom = searchParams.get('workspace') // Set when coming from a workspace page
  const goBack = useGoBack(openedFrom ? `/shared-workspaces/${openedFrom}` : '/dashboard')

  const { data: categories = { standard: [], custom: [] }, isLoading: loadingCategories } = useCategories()
  const { data: templates = [], isLoading: loadingTemplates } = useExpenseTemplates()
  const { data: accounts = [] } = useAccounts()
  const people = usePeopleToSplitWith()
  const addExpense = useAddExpense()

  const [changes, setChanges] = useState(readDraft) // What the user filled in, on top of the defaults
  const [isRestored, setIsRestored] = useState(() => isWorthKeeping(readDraft()))
  const [saving, setSaving] = useState(false)
  const [showScanner, setShowScanner] = useState(false)
  const [receipt, setReceipt] = useState(null) // What the scanner read

  const values = {
    amount: '',
    date: todayISO(),
    category: preferences?.default_category === 'Other' ? '' : preferences?.default_category || '', // 'Other' means none was chosen in Settings
    payment_method: paymentMethod(preferences?.default_payment_method),
    note: '',
    is_essential: false,
    is_tax_deductible: false,
    splitWith: '',
    splitAmount: '',
    account_id: (accounts.find(a => a.is_default) || accounts[0])?.id ?? '',
    workspace_id: openedFrom || '',
    ...changes
  }
  const change = (fields) => setChanges(prev => ({ ...prev, ...fields }))
  useEffect(() => {
    if (isWorthKeeping(changes)) sessionStorage.setItem(DRAFT, JSON.stringify(changes))
    else sessionStorage.removeItem(DRAFT)
  }, [changes])
  const startOver = () => {
    setChanges({})
    setReceipt(null)
    setIsRestored(false)
  }
  const suggestion = useCategorySuggestion(values.note, values.category, preferences?.ai_suggestions_enabled !== false)

  const refuse = (message) => {
    showToast(message, 'error')
    vibrate([50, 50, 50])
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (preferences?.require_notes && !values.note.trim()) return refuse('Please add a note (required by settings)')
    if (!values.category) return refuse('Choose a category')
    if (values.splitWith && !(Number(values.splitAmount) > 0)) return refuse("Enter how much they owe you, or choose “Don't split”")
    if (values.splitWith && Number(values.splitAmount) > Number(values.amount)) return refuse('The split is more than the expense')

    vibrate(50)
    setSaving(true) // Until the page closes, so a second tap can't save it again
    try {
      const { splitWith, splitAmount, ...expense } = values
      const response = await addExpense.mutateAsync({ ...expense, amount: toBase(values.amount) })
      const id = response.expense?.id || response.id

      sessionStorage.removeItem(DRAFT)
      if (splitWith && id) {
        await api.post('/api/splits', { expense_id: id, owed_by_user_id: splitWith, amount: parseFloat(toBase(splitAmount)) }).catch(err => {
          console.error('Failed to split', err)
          showToast(t('Expense saved, but not split: {0}', [err.response?.data?.message || 'please try again']), 'error', 8000)
        })
      }

      showToast(t('Expense of {0}{1} added successfully!', [symbol, values.amount]), 'success')
      goBack()
    } catch (error) {
      console.error('Failed to add expense:', error)
      setSaving(false)
      refuse(error.response?.data?.message || 'Failed to add expense')
    }
  }

  const handleScan = (scanned) => {
    vibrate(50)
    change(Object.fromEntries(['amount', 'date', 'category', 'note'].filter(field => scanned[field]).map(field => [field, scanned[field]])))
    setReceipt(scanned)
    setShowScanner(false)
  }

  const applyTemplate = (template) => {
    vibrate(20)
    change({ amount: template.amount ? toInput(template.amount) : '', category: template.category || values.category, note: template.note || '' })
  }

  const names = new Map([...categories.standard.map(name => [name, t(name)]), ...categories.custom.map(({ name }) => [name, name])])
  if (values.category && !names.has(values.category)) names.set(values.category, t(values.category)) // The scanner or a recent expense may use another one
  const unread = receipt && [!receipt.date && t('date'), !receipt.category && t('category')].filter(Boolean)

  return (
    <div className="dashboard-content task-page">
      <PageHeader title={t('add_expense')}>
        <Link to="/income" state={{ add: true }} replace className="btn-quiet"><i className="fas fa-arrow-down" aria-hidden="true"></i> {t('add_income')}</Link>
        <button type="button" className="btn-quiet" onClick={() => setShowScanner(!showScanner)} aria-expanded={showScanner}>
          <i className="fas fa-camera" aria-hidden="true"></i> {showScanner ? t('Hide Scanner') : t('Scan Receipt')}
        </button>
      </PageHeader>

      {isRestored && (
        <p className="notice draft-notice">
          <span>{t('This is the expense you started before.')}</span>
          <button type="button" className="link-button" onClick={startOver}>{t('Start over')}</button>
        </p>
      )}

      {showScanner && <ReceiptScanner onScan={handleScan} />}

      {receipt && !showScanner && (
        <div className="scanner scanner-check" role="status">
          <a href={receipt.photo} target="_blank" rel="noopener noreferrer" aria-label={t('Open the photo')}><img src={receipt.photo} alt="" /></a>
          <div className="scanner-body">
            <strong>{t('Check these details before you save')}</strong>
            <p>
              {t('FinTrack filled in what it could read on your receipt.')}{' '}
              {unread.length > 0 && t('It could not read: {0}.', [unread.join(', ').toLowerCase()])}
            </p>
          </div>
        </div>
      )}

      {loadingCategories || loadingTemplates ? <FormSkeleton /> : (
        <ExpenseForm
          values={values}
          onChange={change}
          onSubmit={handleSubmit}
          categories={[...names].map(([value, label]) => ({ value, label }))}
          saving={saving}
          saveLabel={t('add_expense')}
          openDetails={Boolean(openedFrom)}
          autoFocus
          onCancel={goBack}
          afterAmount={templates.length > 0 && (
            <div className="recent-expenses" role="group" aria-label={t('Add again')}>
              {templates.map((template, index) => (
                <button key={index} type="button" className="btn-quiet" onClick={() => applyTemplate(template)}>
                  <i className={`fas ${categoryIcon(template.category)}`} aria-hidden="true"></i>
                  {template.note || t(template.category)} <span className="private">{formatCurrency(template.amount)}</span>
                </button>
              ))}
            </div>
          )}
          afterNote={suggestion && (
            <button type="button" className="category-hint" onClick={() => change({ category: suggestion })}>
              <i className="fas fa-wand-magic-sparkles" aria-hidden="true"></i> {t('Use the category {0}', [t(suggestion)])}
            </button>
          )}
          extra={people.length > 0 && (
            <div className="form-columns">
              <div className="form-group">
                <label htmlFor="expense-split">{t('Split this expense')}</label>
                <select id="expense-split" name="splitWith" value={values.splitWith} onChange={(e) => change({ splitWith: e.target.value })}>
                  <option value="">{t("Don't split")}</option>
                  {people.map(p => <option key={p.id} value={p.id}>{t('Split with')} {p.full_name || p.username}</option>)}
                </select>
              </div>
              {values.splitWith && (
                <div className="form-group">
                  <label htmlFor="expense-split-amount">{t('Amount they owe (')}{symbol})</label>
                  <input
                    type="number" inputMode="decimal" id="expense-split-amount" name="splitAmount" min="0.01" step="0.01"
                    value={values.splitAmount} onChange={(e) => change({ splitAmount: e.target.value })}
                  />
                </div>
              )}
            </div>
          )}
        />
      )}
    </div>
  )
}

export default AddExpense
