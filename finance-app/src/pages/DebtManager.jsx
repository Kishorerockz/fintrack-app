import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import EmiList from '../components/EmiList'
import LoanList from '../components/LoanList'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import api from '../services/api'
import '../styles/dashboard-redesign.css'

const VIEWS = [['lent', 'money_owed_to_me'], ['borrowed', 'money_i_owe'], ['emis', 'emis']]

const DebtManager = () => {
  const { showToast } = useToast()
  const { t } = useLanguage()
  const [searchParams] = useSearchParams()
  const [view, setView] = useState(searchParams.get('view') === 'emis' ? 'emis' : 'lent')
  const [loans, setLoans] = useState([])
  const [loading, setLoading] = useState(true)
  const [addingEmi, setAddingEmi] = useState(false)
  const [loanForm, setLoanForm] = useState(null)

  const load = useCallback(async () => {
    try {
      const { data } = await api.get('/api/loans')
      setLoans(data.loans || [])
    } catch (error) {
      console.error('Failed to fetch loans:', error)
      showToast('Could not load your loans. Please reload the page.', 'error')
    } finally {
      setLoading(false)
    }
  }, [showToast])

  useEffect(() => { load() }, [load])

  const isEmis = view === 'emis'

  return (
    <>
      <div className="dashboard-content">
        <PageHeader title={t('debt_manager')} subtitle="Loans, installments, money you owe and money owed to you">
          {!(isEmis ? addingEmi : loanForm) && (
            <button className="dash-primary-btn" onClick={() => isEmis ? setAddingEmi(true) : setLoanForm({})}>
              <i className="fas fa-plus"></i> {t(isEmis ? 'add_emi' : 'add_loan')}
            </button>
          )}
        </PageHeader>
        <div className="segmented" role="group" aria-label={t('debt_manager')}>
          {VIEWS.map(([key, label]) => (
            <button key={key} className={view === key ? 'active' : ''} aria-pressed={view === key} onClick={() => setView(key)}>{t(label)}</button>
          ))}
        </div>
        {isEmis ? <EmiList adding={addingEmi} onAddingChange={setAddingEmi} />
          : loading ? <div className="panel"><ListSkeleton items={3} /></div>
          : <LoanList loans={loans} type={view === 'lent' ? 'Lent' : 'Borrowed'} form={loanForm} onForm={setLoanForm} onChange={load} />}
      </div>
    </>
  )
}

export default DebtManager
