import { useState } from 'react'
import PageHeader from '../components/PageHeader'
import RecordForm from '../components/RecordForm'
import RecordRow from '../components/RecordRow'
import { StatCard, StatRow } from '../components/StatCards'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { useAccounts, useSavings, useSaveRecord } from '../hooks/useApi'
import { formatDay, todayISO } from '../lib/dates'
import '../styles/dashboard-redesign.css'

const Savings = () => {
    const { t } = useLanguage()
    const { showToast } = useToast()
    const { symbol, formatCurrency, toInput, toBase } = useCurrency()
    const { data: savings = [], isLoading } = useSavings()
    const { data: accounts = [] } = useAccounts()
    const save = useSaveRecord()
    const [adding, setAdding] = useState(false)
    const [editing, setEditing] = useState(null)

    const total = savings.reduce((sum, s) => sum + Number(s.amount), 0)
    const month = todayISO().slice(0, 7)
    const thisMonth = savings.filter(s => String(s.date).startsWith(month)).reduce((sum, s) => sum + Number(s.amount), 0)

    const handleSave = async (values) => {
        await save.mutateAsync({
            method: editing ? 'put' : 'post',
            url: editing ? `/api/savings/${editing.id}` : '/api/savings',
            data: { ...values, amount: toBase(values.amount, editing?.amount) }
        })
        showToast('Savings saved', 'success')
    }

    const remove = async (s) => {
        if (!window.confirm(t('Delete {0} from your savings?', [formatCurrency(s.amount)]))) return
        try {
            await save.mutateAsync({ method: 'delete', url: `/api/savings/${s.id}` })
            showToast('Deleted', 'success')
        } catch (error) {
            console.error('Failed to delete savings:', error)
            showToast('Could not delete it. Please try again.', 'error')
        }
    }

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('savings_label')} subtitle="Money you put aside">
                    {!adding && !editing && (
                        <button className="dash-primary-btn" onClick={() => setAdding(true)}>
                            <i className="fas fa-plus"></i> {t('add_savings')}
                        </button>
                    )}
                </PageHeader>
                <StatRow>
                    <StatCard label={t('total_saved')} value={formatCurrency(total)} icon="fa-piggy-bank" tone="good" />
                    <StatCard label={t('this_month')} value={formatCurrency(thisMonth)} icon="fa-calendar" />
                </StatRow>
                {(adding || editing) && (
                    <RecordForm
                        key={editing?.id || 'new'}
                        title={editing ? t('edit_savings') : t('add_savings')}
                        fields={[
                            { name: 'amount', label: `${t('amount')} (${symbol})`, type: 'number', inputMode: 'decimal', min: '0.01', step: '0.01', required: true },
                            { name: 'date', label: t('date'), type: 'date', required: true },
                            { name: 'note', label: t('note'), type: 'text', maxLength: 200, placeholder: 'Bank deposit, cash...' },
                            // Money in an account is already part of its balance, so net worth must not count it again
                            ...(accounts.length ? [{
                                name: 'account_id', label: t('Kept in'),
                                options: [{ value: '', label: t('Somewhere else') }, ...accounts.map(a => ({ value: a.id, label: a.name }))]
                            }] : [])
                        ]}
                        initial={{
                            amount: toInput(editing?.amount),
                            date: editing?.date ? String(editing.date).slice(0, 10) : todayISO(),
                            note: editing?.note || '',
                            account_id: accounts.find(a => a.id === editing?.account_id)?.id || '' // It may have been deleted
                        }}
                        onSave={handleSave}
                        onClose={() => { setAdding(false); setEditing(null) }}
                    />
                )}
                <section className="panel record-list">
                    {isLoading ? <ListSkeleton items={4} /> : savings.length === 0 ? (
                        <p className="record-empty">{t('no_savings_yet')}</p>
                    ) : savings.map(s => (
                        <RecordRow
                            key={s.id}
                            icon="fa-piggy-bank"
                            title={s.note || t('savings_label')}
                            detail={[s.date && formatDay(s.date), accounts.find(a => a.id === s.account_id)?.name].filter(Boolean).join(', ')}
                            amount={formatCurrency(s.amount)}
                            onEdit={() => { setEditing(s); setAdding(false) }}
                            onDelete={() => remove(s)}
                        />
                    ))}
                </section>
            </div>
        </>
    )
}

export default Savings
