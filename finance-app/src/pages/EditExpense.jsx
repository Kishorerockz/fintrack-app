import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import EmptyState from '../components/EmptyState'
import PageHeader from '../components/PageHeader'
import ExpenseForm from '../components/ExpenseForm'
import { FormSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { usePreferences } from '../context/PreferencesContext'
import { useCategories, useUpdateExpense } from '../hooks/useApi'
import { useCurrency } from '../hooks/useCurrency'
import { useGoBack } from '../hooks/useGoBack'
import { refreshMoney } from '../lib/queryClient'
import api from '../services/api'
import '../styles/dashboard-redesign.css'

const EditExpense = () => {
  const { id } = useParams()
  const navigate = useNavigate()
  const { t } = useLanguage()
  const { preferences } = usePreferences()
  const { showToast } = useToast()
  const { symbol, formatCurrency, toInput, toBase } = useCurrency()
  const queryClient = useQueryClient()
  const updateExpense = useUpdateExpense()
  const goBack = useGoBack('/transactions')
  const { data: categories = { standard: [], custom: [] }, isLoading: loadingCategories } = useCategories()
  const [saved, setSaved] = useState(null)
  const [changes, setChanges] = useState({})
  const [problem, setProblem] = useState(null) // 'gone' or 'failed'
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    api.get(`/api/expenses/${id}`).then(({ data }) => setSaved(data)).catch(error => {
      console.error('Failed to fetch expense:', error)
      setProblem(error.response?.status === 404 ? 'gone' : 'failed')
    })
  }, [id, attempt])

  if (problem) {
    return (
      <div className="dashboard-content task-page">
        <PageHeader title={t('edit_expense')} />
        {problem === 'gone' ? (
          <EmptyState icon="fas fa-receipt" title="This expense no longer exists" description="It may have been deleted." actionLabel="See all transactions" onAction={() => navigate('/transactions', { replace: true })} />
        ) : (
          <EmptyState icon="fas fa-triangle-exclamation" title="Could not load this expense" description="Your data is safe. Check your internet connection and try again."
            actionLabel="Try again" onAction={() => { setProblem(null); setAttempt(count => count + 1) }} />
        )}
      </div>
    )
  }

  if (!saved || loadingCategories) return <div className="dashboard-content task-page"><PageHeader title={t('edit_expense')} /><FormSkeleton /></div>

  const values = { ...saved, amount: toInput(saved.amount), ...changes }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (preferences?.require_notes && !values.note?.trim()) {
      navigator.vibrate?.([50, 50, 50])
      return showToast('Please add a note (required by settings)', 'error')
    }
    try {
      await updateExpense.mutateAsync({ ...values, id, amount: toBase(values.amount, saved.amount) })
      showToast('Expense updated successfully!', 'success')
      goBack()
    } catch (error) {
      console.error('Failed to update expense:', error)
      showToast(error.response?.data?.message || 'Failed to update expense', 'error')
    }
  }

  const handleDelete = async () => {
    if (!window.confirm(t('Delete this expense of {0}?', [`${symbol}${values.amount}`]))) return
    try {
      await api.delete(`/api/expenses/${id}`)
      refreshMoney(queryClient) // Totals, charts and account balances depend on it too
      showToast('Deleted', 'success')
      goBack()
    } catch (error) {
      console.error('Failed to delete expense:', error)
      showToast('Could not delete it. Please try again.', 'error')
    }
  }

  // A deleted custom category isn't in the list anymore, so it is added
  const names = new Map([...categories.standard.map(name => [name, t(name)]), ...categories.custom.map(({ name }) => [name, name])])
  if (saved.category && !names.has(saved.category)) names.set(saved.category, t(saved.category))

  return (
    <div className="dashboard-content task-page">
      <PageHeader title={t('edit_expense')} />
      {saved.paid_back > 0 && <p className="notice">{t('Others paid you back {0} for this expense, so only your own share is counted.', [formatCurrency(saved.paid_back)])}</p>}
      <ExpenseForm
        minAmount={Number(saved.amount) === 0 ? '0' : undefined}
        onCancel={goBack}
        values={values}
        onChange={(fields) => setChanges(prev => ({ ...prev, ...fields }))}
        onSubmit={handleSubmit}
        categories={[...names].map(([value, label]) => ({ value, label }))}
        saving={updateExpense.isPending}
        saveLabel={t('Save changes')}
        actions={<button type="button" onClick={handleDelete} className="btn-delete"><i className="fas fa-trash" aria-hidden="true"></i> {t('Delete expense')}</button>}
      />
    </div>
  )
}

export default EditExpense
