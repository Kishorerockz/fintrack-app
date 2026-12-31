import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import EmptyState from '../components/EmptyState'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { useTransactions } from '../hooks/useApi'
import { categoryIcon } from '../lib/categories'
import { formatLongDay } from '../lib/dates'
import { downloadFile } from '../utils/download'

const TYPES = [['', 'all'], ['expense', 'expenses'], ['income', 'income']]
const PERIODS = [['all', 'all_time'], ['today', 'today'], ['week', 'last_7_days'], ['month', 'this_month'], ['last_month', 'last_month']]

const groupByDay = (transactions) => {
  const days = new Map()
  transactions.forEach(tx => {
    if (!days.has(tx.date)) days.set(tx.date, [])
    days.get(tx.date).push(tx)
  })
  return [...days]
}


export default function Transactions() {
  const { t } = useLanguage()
  const { formatCurrency } = useCurrency()
  const { showToast } = useToast()

  // The filters are in the address: alerts link here with them, and they are still there when coming back
  const [params, setParams] = useSearchParams()
  const chosen = (name, options) => options.some(([value]) => value === params.get(name)) ? params.get(name) : options[0][0]
  const type = chosen('type', TYPES)
  const period = chosen('period', PERIODS)
  const search = params.get('search') || ''
  const setFilter = useCallback((name, value) => setParams(prev => {
    if (value) prev.set(name, value)
    else prev.delete(name)
    return prev
  }, { replace: true }), [setParams])

  const [searchInput, setSearchInput] = useState(search)
  useEffect(() => { setSearchInput(typed => typed.trim() === search ? typed : search) }, [search])
  useEffect(() => {
    if (searchInput.trim() === search) return
    const timer = setTimeout(() => setFilter('search', searchInput.trim()), 300)
    return () => clearTimeout(timer)
  }, [searchInput])

  const { data, isLoading, isError, hasNextPage, fetchNextPage, isFetchingNextPage } = useTransactions({
    type, period, search, limit: 20
  })
  const transactions = data?.pages.flatMap(page => page.transactions) || []
  const isFiltered = type || search || period !== 'all'

  const handleExport = async (fileType) => {
    try {
      const query = new URLSearchParams({ filter: period, type: type || 'all', search })
      await downloadFile(`/api/export/${fileType}?${query}`, `transactions_${period}.${fileType}`)
    } catch (error) {
      console.error('Export failed:', error)
      showToast('Export failed. Please try again.', 'error')
    }
  }

  const renderList = () => {
    if (isLoading) return <div className="panel"><ListSkeleton items={6} /></div>
    if (isError) return <EmptyState icon="fas fa-exclamation-circle" title="Could not load your transactions" description="Please check your connection and reload the page." />
    if (transactions.length === 0) {
      return (
        <EmptyState
          icon="fas fa-receipt"
          title={isFiltered ? 'Nothing matches' : 'No transactions yet'}
          description={isFiltered ? 'Try another search or period.' : 'Your expenses and income will appear here.'}
        />
      )
    }
    return (
      <div className="panel panel-list ledger">
        <div className="ledger-head" aria-hidden="true">
          <span>{t('income')}</span>
          <span>{t('expenses')}</span>
        </div>
        {groupByDay(transactions).map(([day, items]) => (
          <section key={day} className="day-group">
            <h2>{day ? formatLongDay(day) : '—'}</h2>
            {items.map(tx => (
            <Link
              key={tx.tx_type + tx.id}
              className="list-row"
              to={tx.tx_type === 'income' ? '/income' : `/edit_expense/${tx.id}`}
              state={tx.tx_type === 'income' ? { edit: tx.id } : undefined}
            >
              <span className="list-row-icon" aria-hidden="true">
                <i className={`fas ${tx.tx_type === 'income' ? 'fa-money-bill-wave' : categoryIcon(tx.title)}`}></i>
              </span>
              <div className="list-row-main">
                <strong>{t(tx.title)}</strong>
                <span>{[tx.note, t(tx.source)].filter(Boolean).join(' · ') || t(tx.tx_type === 'income' ? 'income' : 'expense')}</span>
              </div>
              <strong className={`list-row-amount ${tx.tx_type}`}>
                {tx.tx_type === 'income' ? '+' : '−'}{formatCurrency(tx.amount)}
              </strong>
            </Link>
            ))}
          </section>
        ))}
      </div>
    )
  }

  return (
    <>
      <div className="dashboard-content">
        <PageHeader title={t('transactions')} subtitle="Your income and expenses in one list">
          <button className="btn-quiet" onClick={() => handleExport('csv')} title={t('Download this list')}>
            <i className="fas fa-file-csv"></i> {t('export_csv')}
          </button>
          <button className="btn-quiet" onClick={() => handleExport('pdf')} title={t('Download this list')}>
            <i className="fas fa-file-pdf"></i> {t('export_pdf')}
          </button>
        </PageHeader>

        <div className="filter-bar">
          <div className="segmented" role="group" aria-label={t('type')}>
            {TYPES.map(([value, label]) => (
              <button key={label} className={type === value ? 'active' : ''} aria-pressed={type === value} onClick={() => setFilter('type', value)}>
                {t(label)}
              </button>
            ))}
          </div>
          <select value={period} onChange={(e) => setFilter('period', e.target.value)} aria-label={t('Period')}>
            {PERIODS.map(([value, label]) => <option key={value} value={value}>{t(label)}</option>)}
          </select>
          <input
            type="search"
            placeholder={t('Search note, category or source')}
            aria-label={t('Search transactions')}
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
          />
        </div>

        {renderList()}

        {hasNextPage && (
          <button className="btn-quiet load-more" onClick={() => fetchNextPage()} disabled={isFetchingNextPage}>
            {isFetchingNextPage ? t('loading') : t('Show more ({0} of {1})', [transactions.length, data.pages[0].total])}
          </button>
        )}
      </div>
    </>
  )
}
