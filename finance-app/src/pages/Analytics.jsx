import { useState, useEffect } from 'react'
import { Line } from 'react-chartjs-2'
import { useLanguage } from '../context/LanguageContext'
import { useTheme } from '../context/ThemeContext'
import { useToast } from '../components/Toast'
import api from '../services/api'
import { useForecast } from '../hooks/useApi'
import { budgetDays, healthScore, savingsRate } from '../lib/healthScore'
import { useCurrency } from '../hooks/useCurrency'
import { AnalyticsSkeleton } from '../components/LoadingSkeleton'
import { categoryColors, moneyChartOptions } from '../utils/charts'
import PageHeader from '../components/PageHeader'
import ForecastChart from '../components/ForecastChart'
import { StatCard, StatRow } from '../components/StatCards'
import { downloadFile } from '../utils/download'
import { format } from 'date-fns'
import { formatDate } from '../lib/dates'
import { showProblem } from '../lib/loadProblems'

const Analytics = () => {
    const { t } = useLanguage()
    const { isDark } = useTheme()
    const { showToast } = useToast()
    const { symbol, formatCurrency, fromBase } = useCurrency()
    const { data: forecast } = useForecast()
    const [loading, setLoading] = useState(true)
    const [predictions, setPredictions] = useState([])
    const [categoryTrends, setCategoryTrends] = useState([])
    const [dashboardData, setDashboardData] = useState({
        current: {},
        last: {},
        all: {}
    })

    useEffect(() => {
        const controller = new AbortController()
        fetchAnalyticsData(controller.signal)
        return () => controller.abort()
    }, [])

    const fetchAnalyticsData = async (signal) => {
        try {
            setLoading(true)

            // Calculate start date for 6-month trends
            const now = new Date()
            const startDate = new Date(now.getFullYear(), now.getMonth() - 5, 1)
            const startDateStr = `${startDate.getFullYear()}-${String(startDate.getMonth() + 1).padStart(2, '0')}-01`

            // Batch all requests concurrently for better performance
            const results = await Promise.allSettled([
                api.get('/api/predictions', { signal }),
                api.get('/api/dashboard?filter=month', { signal }),
                api.get('/api/dashboard?filter=last_month', { signal }),
                api.get('/api/dashboard?filter=all', { signal }),
                api.get(`/api/expenses?start_date=${startDateStr}&per_page=2000`, { signal }) // For category trends
            ])

            const [predictionsRes, currentRes, lastRes, allRes, expensesRes] = results

            // 1. Predictions
            if (predictionsRes.status === 'fulfilled') {
                setPredictions(predictionsRes.value.data.predictions || [])
            }

            // Without it the page would be full of zeros
            if (allRes.status === 'rejected' && !signal.aborted) showProblem('/api/dashboard')

            // 2. Dashboard Data
            const currentData = currentRes.status === 'fulfilled' ? currentRes.value.data : {}
            const lastData = lastRes.status === 'fulfilled' ? lastRes.value.data : {}
            const allData = allRes.status === 'fulfilled' ? allRes.value.data : {}

            setDashboardData({
                current: currentData,
                last: lastData,
                all: allData
            })

            // 3. Category Trends (Process the fetched expenses)
            if (expensesRes.status === 'fulfilled') {
                processCategoryTrends(expensesRes.value.data.expenses || [])
            }

        } catch (error) {
            console.error('Error fetching analytics:', error)
            showToast(t('error_general'), 'error')
        } finally {
            setLoading(false)
        }
    }

    const processCategoryTrends = (allExpenses) => {
        const now = new Date()
        const months = []

        // 1. Pre-group expenses by 'year-month' key in a single pass O(N)
        const expensesByMonth = {}
        allExpenses.forEach(exp => {
            const expDate = new Date(exp.date)
            if (isNaN(expDate.getTime())) return

            const key = `${expDate.getFullYear()}-${expDate.getMonth() + 1}`
            if (!expensesByMonth[key]) {
                expensesByMonth[key] = {}
            }

            const cat = exp.category || 'Other'
            expensesByMonth[key][cat] = (expensesByMonth[key][cat] || 0) + (Number(exp.amount) || 0)
        })

        // 2. Build the last 6 months list
        for (let i = 5; i >= 0; i--) {
            const d = new Date(now.getFullYear(), now.getMonth() - i, 1)
            months.push({
                label: formatDate(format(d, 'yyyy-MM-dd'), { month: 'short', year: 'numeric' }),
                year: d.getFullYear(),
                month: d.getMonth() + 1
            })
        }

        // 3. Map the pre-grouped data to the months O(M)
        const trendsData = months.map(m => {
            const key = `${m.year}-${m.month}`
            return {
                label: m.label,
                categories: expensesByMonth[key] || {}
            }
        })

        setCategoryTrends(trendsData)
    }

    const getScoreColor = (score) => {
        if (score >= 80) return 'var(--good)'
        if (score >= 60) return 'var(--warn)'
        return '#ef4444'
    }

    const getScoreLabel = (score) => {
        if (score >= 80) return t('score_excellent')
        if (score >= 60) return t('score_good')
        if (score >= 40) return t('score_fair')
        return t('score_needs_improvement')
    }

    const exportReport = async (format) => {
        try {
            let endpoint = `/api/export/${format}?filter=all&detailed=true`
            if (format === 'csv') {
                endpoint = '/api/reports/export' // Use the new advanced report builder
            }

            await downloadFile(endpoint, `financial_report_${new Date().toISOString().split('T')[0]}.${format}`)
        } catch (error) {
            console.error(`Error exporting ${format}:`, error)
            showToast(t('Failed to export {0} report', [format.toUpperCase()]), 'error')
        }
    }

    const getTrendChartData = () => {
        if (!categoryTrends.length) return null

        const totals = {}
        categoryTrends.forEach(month => {
            Object.entries(month.categories).forEach(([category, amount]) => {
                totals[category] = (totals[category] || 0) + amount
            })
        })

        const colors = categoryColors(isDark)
        // Biggest first, like the dashboard, so the main categories keep their colours
        const datasets = Object.keys(totals).sort((a, b) => totals[b] - totals[a]).map((category, index) => {
            const color = colors[index % colors.length]
            return {
                label: t(category),
                data: categoryTrends.map(month => fromBase(month.categories[category])),
                borderColor: color,
                backgroundColor: color,
                cubicInterpolationMode: 'monotone',
                borderWidth: 2,
                pointRadius: 3,
                pointHoverRadius: 5
            }
        })

        return {
            labels: categoryTrends.map(month => month.label),
            datasets
        }
    }


    const trendChartData = getTrendChartData()
    const { current, last, all } = dashboardData

    const spendingGrowth = () => {
        const { month_spent: spent, last_month_spent: before } = current
        if (spent === undefined || !before) return 'N/A'
        const growth = ((spent - before) / before) * 100
        return `${growth > 0 ? '+' : ''}${growth.toFixed(1)}%`
    }
    const rate = savingsRate(current.month_income, current.month_spent)
    const days = budgetDays(current.budget, current.month_spent, forecast?.avg_daily_spend)
    const health = all.month_spent !== undefined && healthScore({
        budget: all.budget,
        spent: all.month_spent,
        income: Math.max(all.month_income || 0, last.income || 0),
        monthlySpending: Math.max(all.month_spent || 0, last.spent || 0),
        savings: all.total_savings || 0,
        debt: Math.abs(all.total_debt || 0),
        avgDaily: all.avg_daily_spending || 0,
        highest: all.highest_expense || 0
    })

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('statistics')} subtitle="Where your money goes, and where it is heading">
                    <button onClick={() => exportReport('csv')} className="btn-quiet">
                        <i className="fas fa-file-csv"></i> {t('export_csv')}
                    </button>
                    <button onClick={() => exportReport('pdf')} className="btn-quiet">
                        <i className="fas fa-file-pdf"></i> {t('export_pdf')}
                    </button>
                </PageHeader>

                {loading ? <AnalyticsSkeleton /> : (
                    <>
                        <StatRow>
                            <StatCard label={t('spending_growth')} value={spendingGrowth()} hint={t('vs_last_month')} />
                            <StatCard
                                label={t('predicted_next_month')}
                                value={predictions.length > 0 ? formatCurrency(predictions.reduce((sum, p) => sum + p.predicted_amount, 0)) : 'N/A'}
                                hint={t('expenses')}
                            />
                            <StatCard label={t('savings_rate')} value={rate === null ? 'N/A' : `${rate.toFixed(1)}%`} hint={t(rate === null ? 'Add your income to see it' : "of this month's income")} />
                            <StatCard label={t('budget_runway')} value={days === null ? 'N/A' : `${days} ${t('days_label')}`} hint={t('at your usual daily spending')} />
                        </StatRow>

                        <section className="panel">
                            <div className="panel-header"><h2>{t('category_trends')}</h2></div>
                            {trendChartData?.datasets.length ? (
                                <div className="chart-box tall">
                                    <Line role="img" aria-label={t('category_trends')} data={trendChartData} options={moneyChartOptions({ isDark, symbol, legend: true })} />
                                </div>
                            ) : <p className="panel-empty">{t('no_trend_data')}</p>}
                        </section>

                        <ForecastChart />

                        {health && (
                            <section className="panel">
                                <div className="panel-header">
                                    <h2>{t('financial_health_score')}</h2>
                                    <strong style={{ color: getScoreColor(health.score) }}>
                                        {Math.round(health.score)} / 100 · {getScoreLabel(health.score)}
                                    </strong>
                                </div>
                                {health.factors.map(factor => (
                                    <div key={factor.name} className="factor-row">
                                        <span>{t(factor.name)}</span>
                                        <div className="meter"><span className="good" style={{ width: `${(factor.score / factor.max) * 100}%` }}></span></div>
                                    </div>
                                ))}
                            </section>
                        )}

                        <details className="panel more-figures">
                            <summary><h2>{t('More figures')}</h2></summary>
                            <dl className="figure-list">
                                <div><dt>{t('highest_expense')}</dt><dd>{formatCurrency(all.highest_expense)}</dd></div>
                                <div><dt>{t('avg_daily')}</dt><dd>{formatCurrency(all.avg_daily_spending)}</dd></div>
                            </dl>
                            <h3>{t('next_month_predictions')}</h3>
                            {predictions.length > 0 ? (
                                <dl className="figure-list">
                                    {predictions.slice(0, 6).map(prediction => (
                                        <div key={prediction.category}>
                                            <dt>{t(prediction.category)}</dt>
                                            <dd>{formatCurrency(prediction.predicted_amount)}</dd>
                                        </div>
                                    ))}
                                </dl>
                            ) : <p className="panel-empty">{t('no_predictions_data')}</p>}
                        </details>
                    </>
                )}
            </div>
        </>
    )
}

export default Analytics
