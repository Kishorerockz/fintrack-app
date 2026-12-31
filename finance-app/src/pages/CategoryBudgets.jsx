import { useState } from 'react'
import PageHeader from '../components/PageHeader'
import EmptyState from '../components/EmptyState'
import RecordForm from '../components/RecordForm'
import RecordRow from '../components/RecordRow'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { useBudgetSuggestion } from '../hooks/useBudgetSuggestion'
import { useAddCategoryBudget, useCategories, useCategoryBudgets, useDeleteCategoryBudget } from '../hooks/useApi'
import { categoryIcon } from '../lib/categories'
import '../styles/dashboard-redesign.css'

const toneOf = (percentage) => percentage > 100 ? 'bad' : percentage >= 80 ? 'warn' : ''

const CategoryBudgets = () => {
  const { t } = useLanguage()
  const { showToast } = useToast()
  const { symbol, formatCurrency, toInput, toBase } = useCurrency()
  const { data: budgets = [], isLoading } = useCategoryBudgets()
  const { data: categories } = useCategories()
  const addBudget = useAddCategoryBudget()
  const deleteBudget = useDeleteCategoryBudget()
  const { suggestion, setSuggestion, loading: loadingAI, ask } = useBudgetSuggestion()
  const [form, setForm] = useState(null) // the budget being changed, {} for a new one

  const suggested = Object.entries(suggestion?.categories || {})
  const names = [...(categories?.standard || []), ...(categories?.custom || []).map(c => c.name)]
  const open = names.filter(name => !budgets.some(b => b.category === name))

  const save = (category, amount) => addBudget.mutateAsync({ category, amount, period: 'monthly' })

  const handleSave = async ({ category, amount }) => {
    await save(form.category || category, toBase(amount, form.amount))
    showToast('Budget saved', 'success')
  }

  const remove = async (budget) => {
    if (!window.confirm(t('Delete the {0} budget?', [budget.category]))) return
    try {
      await deleteBudget.mutateAsync(budget.id)
      showToast('Budget deleted', 'success')
    } catch (error) {
      console.error('Error deleting budget:', error)
      showToast('Could not delete it. Please try again.', 'error')
    }
  }

  /** Saves the chosen suggestions and leaves the ones that failed in the list */
  const apply = async (entries) => {
    const saved = []
    for (const [category, amount] of entries) {
      try {
        await save(category, amount)
        saved.push(category)
      } catch (error) {
        console.error(`Failed to save the ${category} budget:`, error)
      }
    }
    const rest = Object.fromEntries(suggested.filter(([category]) => !saved.includes(category)))
    setSuggestion(prev => ({ ...prev, categories: rest }))
    if (saved.length < entries.length) showToast('Some budgets could not be saved. Please try again.', 'error')
    else showToast(saved.length === 1 ? `${saved[0]} budget saved` : `${saved.length} budgets saved`, 'success')
  }

  return (
    <>
      <div className="dashboard-content">
        <PageHeader title={t('category_budgets')} subtitle="Spending limits for each category">
          <button className="btn-quiet" onClick={ask} disabled={loadingAI}>
            <i className={`fas ${loadingAI ? 'fa-spinner fa-spin' : 'fa-wand-magic-sparkles'}`}></i> {t(loadingAI ? 'analyzing' : 'auto_generate')}
          </button>
          {!form && (
            <button className="dash-primary-btn" onClick={() => setForm({})}>
              <i className="fas fa-plus"></i> {t('set_new_budget')}
            </button>
          )}
        </PageHeader>

        {suggested.length > 0 && (
          <section className="panel record-list">
            <div className="panel-header">
              <h2>{t('Suggested limits')}</h2>
              <button className="dash-primary-btn" onClick={() => apply(suggested)} disabled={addBudget.isPending}>{t('Use all')}</button>
            </div>
            <p>{suggestion.reasoning}</p>
            {suggested.map(([category, amount]) => (
              <RecordRow key={category} icon={categoryIcon(category)} title={t(category)} amount={formatCurrency(amount)}
                action={<button className="btn-quiet" onClick={() => apply([[category, amount]])} disabled={addBudget.isPending} aria-label={t('Use the {0} limit', [t(category)])}>{t('Use')}</button>} />
            ))}
          </section>
        )}

        {form && (
          <RecordForm
            key={form.id || 'new'}
            title={form.category || t('set_new_budget')}
            fields={[
              ...(form.category ? [] : [{ name: 'category', label: t('category'), options: open.map(c => ({ value: c, label: t(c.toLowerCase(), c) })) }]),
              { name: 'amount', label: `${t('category_limit')} (${symbol})`, type: 'number', inputMode: 'decimal', min: '0.01', step: '0.01', required: true, autoFocus: true }
            ]}
            initial={{ category: open[0] || '', amount: toInput(form.amount) }}
            onSave={handleSave}
            onClose={() => setForm(null)}
          />
        )}

        {isLoading ? <div className="panel"><ListSkeleton items={4} /></div> : budgets.length === 0 ? !form && (
          <EmptyState icon="fas fa-bullseye" title="No category budgets yet" description="Give a category like food or shopping a monthly limit and see how close you are to it."
            actionLabel={t('set_new_budget')} onAction={() => setForm({})} />
        ) : (
          <section className="panel record-list">
            {budgets.map(budget => {
              const tone = toneOf(budget.percentage)
              const left = budget.amount - budget.spent
              return (
                <RecordRow
                  key={budget.id}
                  icon={categoryIcon(budget.category)}
                  title={t(budget.category)}
                  detail={<span className="private">{t('of_limit').replace('{spent}', formatCurrency(budget.spent)).replace('{limit}', formatCurrency(budget.amount))}</span>}
                  amount={t(left < 0 ? 'amount_over' : 'amount_left').replace('{amount}', formatCurrency(Math.abs(left)))}
                  amountTone={tone}
                  onEdit={() => { setForm(budget); window.scrollTo(0, 0) }}
                  onDelete={() => remove(budget)}
                >
                  <div className="meter" role="progressbar" aria-label={t(budget.category)} aria-valuenow={Math.round(budget.percentage)} aria-valuemin={0} aria-valuemax={100}>
                    <span className={tone} style={{ width: `${Math.min(budget.percentage, 100)}%` }}></span>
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

export default CategoryBudgets
