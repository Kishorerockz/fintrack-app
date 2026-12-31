import { useCallback, useEffect, useState } from 'react'
import PageHeader from '../components/PageHeader'
import EmptyState from '../components/EmptyState'
import RecordForm from '../components/RecordForm'
import RecordRow from '../components/RecordRow'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { categoryIcon } from '../lib/categories'
import { formatDay } from '../lib/dates'
import api from '../services/api'
import '../styles/dashboard-redesign.css'

const CATEGORIES = [
  'Emergency Fund', 'Vacation', 'New Car', 'Home', 'Education',
  'Retirement', 'Investment', 'Gadgets', 'Wedding', 'Other'
]
const PRIORITIES = [['low', 'Low'], ['medium', 'Medium'], ['high', 'High']]
const FILTERS = ['active', 'completed', 'all']

export default function BudgetGoals() {
  const { showToast } = useToast()
  const { t } = useLanguage()
  const { symbol, formatCurrency, toInput, toBase } = useCurrency()
  const [goals, setGoals] = useState([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('active')
  const [form, setForm] = useState(null) // the goal being edited, {} for a new one
  const [funding, setFunding] = useState(null) // the goal money is being added to

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/api/budget-goals')
      setGoals(data.goals || [])
    } catch (error) {
      console.error('Error fetching goals:', error)
      showToast('Could not load your goals. Please reload the page.', 'error')
    } finally {
      setLoading(false)
    }
  }, [showToast])

  useEffect(() => { load() }, [load])

  const openForm = (goal) => { setFunding(null); setForm(goal); window.scrollTo(0, 0) }

  const handleSave = async (values) => {
    const goal = {
      description: form.description || '',
      icon: form.icon || '🎯',
      ...values,
      target_amount: Number(toBase(values.target_amount, form.target_amount)),
      current_amount: Number(toBase(values.current_amount || 0, form.current_amount))
    }
    goal.status = goal.current_amount >= goal.target_amount ? 'completed' : 'active'
    await (form.id ? api.put(`/api/budget-goals/${form.id}`, goal) : api.post('/api/budget-goals', goal))
    showToast('Goal saved', 'success')
    load()
  }

  const addMoney = async ({ amount }) => {
    await api.post(`/api/budget-goals/${funding.id}/deposit`, { amount: Number(toBase(amount, funding.target_amount - funding.current_amount)) })
    showToast(t('Money added to {0}', [funding.name]), 'success')
    load()
  }

  const remove = async (goal) => {
    if (!window.confirm(t('Delete the goal "{0}"?', [goal.name]))) return
    try {
      await api.delete(`/api/budget-goals/${goal.id}`)
      showToast('Goal deleted', 'success')
      load()
    } catch (error) {
      console.error('Error deleting goal:', error)
      showToast('Could not delete it. Please try again.', 'error')
    }
  }

  const amount = { type: 'number', inputMode: 'decimal', step: '0.01' }
  const shown = goals.filter(goal => filter === 'all' || goal.status === filter)

  const detail = (goal) => [
    goal.category,
    goal.deadline && t('by_date').replace('{date}', formatDay(goal.deadline)),
    goal.priority === 'high' && t('high_priority')
  ].filter(Boolean).join(', ')

  return (
    <>
      <div className="dashboard-content">
        <PageHeader title={t('budget_goals')} subtitle="Save up for something, step by step">
          {!form && (
            <button className="dash-primary-btn" onClick={() => openForm({})}>
              <i className="fas fa-plus"></i> {t('create_goal')}
            </button>
          )}
        </PageHeader>

        {form && (
          <RecordForm
            key={form.id || 'new'}
            title={t(form.id ? 'edit_goal' : 'new_goal')}
            fields={[
              { name: 'name', label: t('goal_name'), type: 'text', required: true, maxLength: 100 },
              { name: 'target_amount', label: `${t('target_amount')} (${symbol})`, min: '0.01', required: true, ...amount },
              { name: 'current_amount', label: `${t('saved_so_far')} (${symbol})`, min: '0', placeholder: '0.00', ...amount },
              { name: 'deadline', label: t('deadline'), type: 'date' },
              { name: 'category', label: t('category'), options: [...new Set([...CATEGORIES, form.category || 'Other'])].map(c => ({ value: c, label: c })) },
              { name: 'priority', label: t('priority'), options: PRIORITIES.map(([value, label]) => ({ value, label })) }
            ]}
            initial={{
              name: form.name || '', target_amount: toInput(form.target_amount), current_amount: form.current_amount ? toInput(form.current_amount) : '',
              deadline: form.deadline ? String(form.deadline).slice(0, 10) : '', category: form.category || 'Emergency Fund', priority: form.priority || 'medium'
            }}
            onSave={handleSave}
            onClose={() => setForm(null)}
          />
        )}

        {funding && (
          <RecordForm
            key={`fund-${funding.id}`}
            title={`${t('contribute_to')} ${funding.name}`}
            saveLabel={t('add_money')}
            fields={[{
              name: 'amount', label: `${t('amount_to_add')} (${symbol})`, min: '0.01', required: true, autoFocus: true,
              max: toInput(funding.target_amount - funding.current_amount), ...amount
            }]}
            initial={{ amount: '' }}
            onSave={addMoney}
            onClose={() => setFunding(null)}
          />
        )}

        {goals.length > 0 && (
          <div className="segmented" role="group" aria-label={t('status')}>
            {FILTERS.map(option => (
              <button key={option} className={filter === option ? 'active' : ''} aria-pressed={filter === option} onClick={() => setFilter(option)}>{t(option)}</button>
            ))}
          </div>
        )}

        {loading ? <div className="panel"><ListSkeleton items={3} /></div> : goals.length === 0 ? !form && (
          <EmptyState icon="fas fa-bullseye" title="No goals yet" description="Pick something to save for, like a trip or an emergency fund, and add money to it over time."
            actionLabel={t('create_goal')} onAction={() => openForm({})} />
        ) : shown.length === 0 ? (
          <EmptyState icon="fas fa-bullseye" title={t('no_goals_found')} />
        ) : (
          <section className="panel record-list">
            {shown.map(goal => {
              const progress = goal.target_amount > 0 ? (goal.current_amount / goal.target_amount) * 100 : 0
              const done = progress >= 100
              return (
                <RecordRow
                  key={goal.id}
                  icon={categoryIcon(goal.category)}
                  title={goal.name}
                  detail={detail(goal)}
                  amount={formatCurrency(goal.current_amount)}
                  amountDetail={<span className="private">{t('of_target').replace('{target}', formatCurrency(goal.target_amount))}</span>}
                  action={done ? <span className="tag good">{t('goal_reached')}</span> : (
                    <button className="btn-quiet" onClick={() => { setForm(null); setFunding(goal); window.scrollTo(0, 0) }} aria-label={`${t('add_money')}: ${goal.name}`}>
                      <i className="fas fa-plus" aria-hidden="true"></i> {t('add_money')}
                    </button>
                  )}
                  onEdit={() => openForm(goal)}
                  onDelete={() => remove(goal)}
                >
                  <div className="meter" role="progressbar" aria-label={goal.name} aria-valuenow={Math.round(progress)} aria-valuemin={0} aria-valuemax={100}>
                    <span style={{ width: `${Math.min(progress, 100)}%` }}></span>
                  </div>
                </RecordRow>
              )
            })}
          </section>
        )}
      </div>
    </>
  )
}
