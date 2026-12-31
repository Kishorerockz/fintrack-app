import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import PageHeader from '../components/PageHeader'
import MonthHero from '../components/MonthHero'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useBudget, useDashboard } from '../hooks/useApi'
import { useBudgetSuggestion } from '../hooks/useBudgetSuggestion'
import { useCurrency } from '../hooks/useCurrency'
import { refreshMoney } from '../lib/queryClient'
import api from '../services/api'
import { spendingThisMonth } from '../utils/charts'
import '../styles/dashboard-redesign.css'

const SetBudget = () => {
    const navigate = useNavigate()
    const queryClient = useQueryClient()
    const { t } = useLanguage()
    const { showToast } = useToast()
    const { symbol, formatCurrency, toInput, toBase } = useCurrency()
    const { data: saved } = useBudget()
    const { data: dashboard } = useDashboard('month')
    const { suggestion, loading: loadingAI, ask } = useBudgetSuggestion()
    const [budget, setBudget] = useState('')
    const [saving, setSaving] = useState(false)
    const current = Number(saved?.amount) || 0

    // Runs again once the exchange rate has loaded
    useEffect(() => {
        setBudget(current ? toInput(current) : '')
    }, [current, toInput])

    const handleSubmit = async (e) => {
        e.preventDefault()
        setSaving(true)
        try {
            await api.post('/api/budget', { amount: Number(toBase(budget, current)) })
            refreshMoney(queryClient)
            showToast('Budget saved', 'success')
            navigate('/dashboard')
        } catch (error) {
            console.error('Failed to set budget:', error)
            showToast(error.response?.data?.message || 'Could not save your budget. Please try again.', 'error')
            setSaving(false)
        }
    }

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('monthly_budget')} subtitle="How much you want to spend each month" />
                {current > 0 && dashboard && <MonthHero budget={current} spent={dashboard.month_spent || 0} daily={spendingThisMonth(dashboard.spending_trend)} money={formatCurrency} editable={false} />}

                <div className="panel-grid even">
                    <form className="panel" onSubmit={handleSubmit}>
                        <div className="form-group">
                            <label htmlFor="monthly-budget">{t('new_monthly_budget')} ({symbol})</label>
                            <input id="monthly-budget" type="number" inputMode="decimal" min="0" step="0.01" required
                                value={budget} onChange={(e) => setBudget(e.target.value)} placeholder={t('enter_budget_amount')} />
                        </div>
                        <button type="submit" className="dash-primary-btn" disabled={saving}>{t('save_budget')}</button>
                    </form>

                    <section className="panel">
                        <div className="panel-header"><h2>{t('auto_budgeting')}</h2></div>
                        {suggestion ? (
                            <>
                                <p className="stat-tile-value private">{formatCurrency(suggestion.total_suggested)}</p>
                                <p>{suggestion.reasoning}</p>
                                <button type="button" className="dash-secondary-btn" onClick={() => setBudget(toInput(suggestion.total_suggested))}>{t('Fill in this amount')}</button>
                            </>
                        ) : (
                            <>
                                <p>{t('auto_budget_desc')}</p>
                                <button type="button" className="dash-secondary-btn" onClick={ask} disabled={loadingAI}>
                                    <i className={`fas ${loadingAI ? 'fa-spinner fa-spin' : 'fa-wand-magic-sparkles'}`}></i> {t(loadingAI ? 'analyzing' : 'generate_with_ai')}
                                </button>
                            </>
                        )}
                    </section>
                </div>
            </div>
        </>
    )
}

export default SetBudget
