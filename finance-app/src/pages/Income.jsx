import { useState } from 'react'
import { useLocation } from 'react-router-dom'
import PageHeader from '../components/PageHeader'
import EmptyState from '../components/EmptyState'
import RecordForm from '../components/RecordForm'
import RecordRow from '../components/RecordRow'
import { StatCard, StatRow } from '../components/StatCards'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { useIncome, useAddIncome, useUpdateIncome, useDeleteIncome, useAccounts } from '../hooks/useApi'
import { formatDay, todayISO } from '../lib/dates'
import '../styles/dashboard-redesign.css'

export default function Income() {
    const { t } = useLanguage()
    const { symbol, formatCurrency, toInput, toBase } = useCurrency()
    const { showToast } = useToast()
    const { data: incomes = [], isLoading } = useIncome()
    const { data: accounts = [], isLoading: loadingAccounts } = useAccounts()
    const addIncome = useAddIncome()
    const updateIncome = useUpdateIncome()
    const deleteIncome = useDeleteIncome()
    const { state } = useLocation()
    const [adding, setAdding] = useState(Boolean(state?.add)) // "Add income" in the phone menu opens the form
    const [editingId, setEditingId] = useState(state?.edit) // From the transactions list

    const month = todayISO().slice(0, 7)
    const sum = (list) => list.reduce((total, inc) => total + Number(inc.amount), 0)
    const thisMonth = sum(incomes.filter(inc => String(inc.date).startsWith(month)))
    const thisYear = sum(incomes.filter(inc => String(inc.date).startsWith(month.slice(0, 4))))
    const defaultAccount = accounts.find(a => a.is_default) || accounts[0]

    const editing = incomes.find(inc => inc.id === editingId)

    const handleSave = async (values) => {
        const income = { ...values, amount: toBase(values.amount, editing?.amount) }
        await (editing ? updateIncome.mutateAsync({ id: editing.id, ...income }) : addIncome.mutateAsync(income))
        showToast('Income saved', 'success')
    }

    const remove = async (inc) => {
        if (!window.confirm(t('Delete "{0}" ({1})?', [inc.source, formatCurrency(inc.amount)]))) return
        try {
            await deleteIncome.mutateAsync(inc.id)
            showToast('Deleted', 'success')
        } catch (error) {
            console.error('Failed to delete income:', error)
            showToast('Could not delete it. Please try again.', 'error')
        }
    }

    const detail = (inc) => [
        formatDay(inc.date),
        accounts.find(a => a.id === inc.account_id)?.name,
        inc.note
    ].filter(Boolean).join(', ')

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('income')} subtitle="Salaries and other money coming in">
                    {!adding && !editing && (
                        <button className="dash-primary-btn" onClick={() => setAdding(true)} disabled={loadingAccounts}>
                            <i className="fas fa-plus"></i> {t('add_income')}
                        </button>
                    )}
                </PageHeader>

                {(adding || editing) && !loadingAccounts && (
                    <RecordForm
                        key={editing?.id || 'new'}
                        title={editing ? t('Edit income') : t('add_income')}
                        saveLabel={editing ? undefined : t('log_income')}
                        fields={[
                            { name: 'amount', label: `${t('amount')} (${symbol})`, type: 'number', inputMode: 'decimal', min: '0.01', step: '0.01', required: true, autoFocus: true },
                            { name: 'source', label: t('income_source'), type: 'text', required: true, maxLength: 100, placeholder: 'Salary, dividend, gift...' },
                            { name: 'date', label: t('date'), type: 'date', required: true },
                            {
                                name: 'account_id', label: t('deposit_to'),
                                options: [...(editing || !accounts.length ? [{ value: '', label: t('no_account') }] : []), ...accounts.map(a => ({ value: a.id, label: a.name }))]
                            },
                            { name: 'note', label: t('note'), type: 'text', maxLength: 500 }
                        ]}
                        initial={editing ? {
                            amount: toInput(editing.amount), source: editing.source || '', date: String(editing.date).slice(0, 10),
                            account_id: accounts.find(a => a.id === editing.account_id)?.id || '', note: editing.note || ''
                        } : { amount: '', source: '', date: todayISO(), account_id: defaultAccount?.id || '', note: '' }}
                        onSave={handleSave}
                        onClose={() => { setAdding(false); setEditingId(null) }}
                    />
                )}

                {isLoading || loadingAccounts ? <div className="panel"><ListSkeleton items={5} /></div> : incomes.length === 0 ? !adding && (
                    <EmptyState icon="fas fa-money-bill-wave" title={t('no_income_yet')} description={t('no_income_hint')} actionLabel={t('add_income')} onAction={() => setAdding(true)} />
                ) : (
                    <>
                        <StatRow>
                            <StatCard label={t('this_month')} value={formatCurrency(thisMonth)} tone="good" />
                            <StatCard label={t('this_year')} value={formatCurrency(thisYear)} />
                        </StatRow>
                        <section className="panel record-list">
                            <h2>{t('income_history')}</h2>
                            {incomes.map(inc => (
                                <RecordRow
                                    key={inc.id}
                                    icon="fa-arrow-down"
                                    title={inc.source}
                                    detail={detail(inc)}
                                    amount={`+${formatCurrency(inc.amount)}`}
                                    amountTone="good"
                                    onEdit={() => { setEditingId(inc.id); setAdding(false); window.scrollTo({ top: 0, behavior: 'smooth' }) }}
                                    onDelete={() => remove(inc)}
                                />
                            ))}
                        </section>
                    </>
                )}
            </div>
        </>
    )
}
