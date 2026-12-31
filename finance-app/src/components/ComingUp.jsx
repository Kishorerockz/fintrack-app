import { Link } from 'react-router-dom'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { useEMIs, useRecurringBills } from '../hooks/useApi'
import { categoryIcon } from '../lib/categories'
import { formatDay, todayISO } from '../lib/dates'

const MAX_ITEMS = 5

/** The next bills and installments, soonest first */
const ComingUp = () => {
  const { t } = useLanguage()
  const { formatCurrency } = useCurrency()
  const { data: bills = [], isLoading } = useRecurringBills()
  const { data: emis = [] } = useEMIs()

  const items = [
    ...bills.filter(b => b.is_active).map(b => ({
      key: `bill-${b.id}`, to: '/subscriptions', name: b.name, amount: b.amount, due: b.next_due_date, icon: categoryIcon(`${b.name} ${b.category}`)
    })),
    ...emis.filter(e => e.remaining_tenure > 0).map(e => ({
      key: `emi-${e.id}`, to: '/debt-manager?view=emis', name: e.name, amount: e.monthly_installment, due: e.start_date, icon: 'fa-calendar-check'
    }))
  ].filter(item => item.due)
    .map(item => ({ ...item, due: String(item.due).slice(0, 10) }))
    .sort((a, b) => a.due.localeCompare(b.due)).slice(0, MAX_ITEMS)

  return (
    <section className="panel panel-list">
      <div className="panel-header">
        <h2>{t('coming_up')}</h2>
        <Link to="/subscriptions">{t(items.length ? 'view_all' : 'add_bill')}</Link>
      </div>
      {!isLoading && items.length === 0 && <p className="panel-empty">{t('no_bills')}</p>}
      {items.map(item => {
        const overdue = item.due < todayISO()
        return (
          <Link key={item.key} to={item.to} className="list-row">
            <span className="list-row-icon" aria-hidden="true"><i className={`fas ${item.icon}`}></i></span>
            <div className="list-row-main">
              <strong>{item.name}</strong>
              <span className={overdue ? 'bad' : ''}>{t(overdue ? 'overdue_since' : 'due_on')} {formatDay(item.due)}</span>
            </div>
            <strong className="list-row-amount">{formatCurrency(item.amount)}</strong>
          </Link>
        )
      })}
    </section>
  )
}

export default ComingUp
