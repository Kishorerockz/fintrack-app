import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, Line } from 'react-chartjs-2'
import PageHeader from '../components/PageHeader'
import ProfileNote from '../components/ProfileNote'
import { StatCard, StatRow } from '../components/StatCards'
import MonthHero from '../components/MonthHero'
import ComingUp from '../components/ComingUp'
import EmptyState from '../components/EmptyState'
import { DashboardSkeleton } from '../components/LoadingSkeleton'
import { useLanguage } from '../context/LanguageContext'
import { useAuth } from '../context/AuthContext'
import { usePreferences } from '../context/PreferencesContext'
import { useTheme } from '../context/ThemeContext'
import { useDashboard } from '../hooks/useApi'
import { useCurrency } from '../hooks/useCurrency'
import { categoryIcon } from '../lib/categories'
import { chartColors, dailyAmounts, moneyChartOptions, monthlyAmounts, spendingThisMonth } from '../utils/charts'
import { formatDate, formatDay, formatRecentDay } from '../lib/dates'

const PERIODS = [['all', 'all_time'], ['today', 'today'], ['week', 'last_7_days'], ['month', 'this_month'], ['last_month', 'last_month']]
const DEFAULT_PERIODS = { daily: 'today', weekly: 'week', monthly: 'month' }
const MAX_CATEGORIES = 6

/** Change since last month in percent, or null when there is nothing to compare with */
const changeSince = (current, last) => last ? ((current - last) / Math.abs(last)) * 100 : null

/** The biggest categories, with the rest added up as "Other" */
const topCategories = (breakdown, otherLabel) => {
  const sorted = Object.entries(breakdown || {}).sort((a, b) => b[1] - a[1])
  if (sorted.length <= MAX_CATEGORIES) return sorted
  const rest = sorted.slice(MAX_CATEGORIES - 1).reduce((sum, [, amount]) => sum + amount, 0)
  return [...sorted.slice(0, MAX_CATEGORIES - 1), [otherLabel, rest]]
}

const Dashboard = () => {
  const { t } = useLanguage()
  const { user } = useAuth()
  const { preferences } = usePreferences()
  const { isDark } = useTheme()
  const { symbol, formatCurrency: money, fromBase } = useCurrency()
  const [period, setPeriod] = useState(() => DEFAULT_PERIODS[preferences?.default_budget_period] || 'all')
  const [chartPeriod, setChartPeriod] = useState('week')
  const { data, isLoading } = useDashboard(period)

  const renderChange = (change, increaseIsGood = true) => {
    if (change === null) return null
    const isUp = change >= 0
    return (
      <span className={isUp === increaseIsGood || change === 0 ? 'good' : 'bad'}>
        <i className={`fas fa-arrow-${isUp ? 'up' : 'down'}`}></i> {Math.abs(change).toFixed(1)}% {t('vs_last_month')}
      </span>
    )
  }

  const renderStats = () => {
    const { income = 0, spent = 0, total_savings: savings = 0, month_savings: monthSavings = 0 } = data
    const { month_income: monthIncome = 0, last_month_income: lastIncome = 0, month_spent: monthSpent = 0, last_month_spent: lastSpent = 0 } = data
    return (
      <StatRow>
        <StatCard label={t('balance')} value={money(income - spent)} to="/analytics"
          hint={renderChange(changeSince(monthIncome - monthSpent, lastIncome - lastSpent))} />
        <StatCard label={t('income')} value={money(income)} to="/income"
          hint={renderChange(changeSince(monthIncome, lastIncome))} />
        <StatCard label={t('expenses')} value={money(spent)} to="/transactions"
          hint={renderChange(changeSince(monthSpent, lastSpent), false)} />
        <StatCard label={t('factor_savings')} value={money(savings)} to="/savings"
          hint={renderChange(changeSince(savings, savings - monthSavings))} />
      </StatRow>
    )
  }

  const renderTrend = () => {
    const colors = chartColors(isDark)
    let labels, spending, income
    if (chartPeriod === 'year') {
      ({ labels, amounts: spending } = monthlyAmounts(data.spending_trend, fromBase))
      income = monthlyAmounts(data.income_trend, fromBase).amounts
    } else {
      const days = chartPeriod === 'week' ? 7 : 30
      const daily = dailyAmounts(data.spending_trend, days, fromBase)
      labels = daily.dates.map(date => formatDate(date, chartPeriod === 'week' ? { weekday: 'short' } : { day: 'numeric', month: 'short' }))
      spending = daily.amounts
      income = dailyAmounts(data.income_trend, days, fromBase).amounts
    }

    // "Chart type" in Settings
    const isLine = ['line', 'area'].includes(preferences?.chart_type)
    const Chart = isLine ? Line : Bar
    const series = (label, amounts, color) => ({
      label,
      data: amounts,
      backgroundColor: isLine ? `${color}22` : color,
      borderColor: color,
      ...(isLine
        ? { fill: preferences.chart_type === 'area', cubicInterpolationMode: 'monotone', borderWidth: 2, pointRadius: 0, pointHoverRadius: 5 }
        : { borderRadius: 4, maxBarThickness: 18 })
    })

    return (
      <section className="panel">
        <div className="panel-header">
          <h2>{t('income_and_spending')}</h2>
          <div className="segmented" role="group" aria-label={t('Chart period')}>
            {['week', 'month', 'year'].map(option => (
              <button key={option} className={chartPeriod === option ? 'active' : ''} aria-pressed={chartPeriod === option} onClick={() => setChartPeriod(option)}>
                {t(option)}
              </button>
            ))}
          </div>
        </div>
        <div className="chart-box">
          <Chart
            role="img"
            aria-label={`${t('income_and_spending')}, ${t(chartPeriod)}`}
            data={{ labels, datasets: [series(t('income'), income, colors.income), series(t('expenses'), spending, colors.expense)] }}
            options={moneyChartOptions({ isDark, symbol, legend: true, maxTicks: chartPeriod === 'year' ? 12 : 8 })}
          />
        </div>
      </section>
    )
  }

  const renderRecent = () => {
    const recent = (data.expenses || []).slice(0, 5)
    return (
      <section className="panel panel-list">
        <div className="panel-header">
          <h2>{t('recent_expenses')}</h2>
          <Link to="/transactions">{t('view_all')}</Link>
        </div>
        {recent.length === 0 && <p className="panel-empty">{t('no_expenses')}</p>}
        {recent.map(expense => (
          <Link key={expense.id} to={`/edit_expense/${expense.id}`} className="list-row">
            <span className="list-row-icon" aria-hidden="true"><i className={`fas ${categoryIcon(expense.category)}`}></i></span>
            <div className="list-row-main">
              <strong>{expense.note || t(expense.category)}</strong>
              <span>{expense.note ? `${t(expense.category)}, ` : ''}{formatRecentDay(expense.date) || formatDay(expense.date)}</span>
            </div>
            <strong className="list-row-amount">{money(expense.amount)}</strong>
          </Link>
        ))}
      </section>
    )
  }

  const renderCategories = () => {
    const categories = topCategories(data.category_breakdown, t('other'))
    const biggest = Math.max(...categories.map(([, amount]) => amount))
    return (
      <section className="panel">
        <div className="panel-header">
          <h2>{t('category_breakdown')}</h2>
          <Link to="/analytics">{t('view_more')}</Link>
        </div>
        {categories.length === 0 ? <p className="panel-empty">{t('no_expenses')}</p> : (
          <ul className="bar-list">
            {categories.map(([name, amount]) => (
              <li key={name}>
                <span className="name">{t(name)}</span>
                <strong className="private">{money(amount)}</strong>
                <div className="meter" aria-hidden="true"><span style={{ width: `${(amount / biggest) * 100}%` }}></span></div>
              </li>
            ))}
          </ul>
        )}
      </section>
    )
  }

  return (
    <>
      <div className="dashboard-content">
        <PageHeader title={t('dashboard')} subtitle={user?.full_name ? `${t('welcome')}, ${user.full_name}` : undefined}>
          <select className="period-select" value={period} onChange={(e) => setPeriod(e.target.value)} aria-label={t('Period')}>
            {PERIODS.map(([value, label]) => <option key={value} value={value}>{t(label)}</option>)}
          </select>
        </PageHeader>

        {isLoading ? <DashboardSkeleton /> : !data ? (
          <EmptyState icon="fas fa-exclamation-circle" title="Could not load your dashboard" description="Please check your connection and reload the page." />
        ) : (
          <>
            <MonthHero budget={data.budget} spent={data.month_spent || 0} daily={spendingThisMonth(data.spending_trend)} money={money} />
            {renderStats()}
            <div className="panel-grid">
              {renderTrend()}
              {renderCategories()}
              {renderRecent()}
              <ComingUp />
            </div>
            <ProfileNote />
          </>
        )}
      </div>
    </>
  )
}

export default Dashboard
