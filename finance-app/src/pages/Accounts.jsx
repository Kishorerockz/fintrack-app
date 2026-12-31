import { useState } from 'react'
import PageHeader from '../components/PageHeader'
import EmptyState from '../components/EmptyState'
import RecordForm from '../components/RecordForm'
import RecordRow from '../components/RecordRow'
import { StatCard, StatRow } from '../components/StatCards'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { useAccounts, useAddAccount, useUpdateAccount, useDeleteAccount } from '../hooks/useApi'
import '../styles/dashboard-redesign.css'

const TYPES = {
    'Bank Account': 'fa-building-columns',
    'Savings Account': 'fa-piggy-bank',
    'Credit Card': 'fa-credit-card',
    'Cash/Wallet': 'fa-wallet',
    'Investment': 'fa-chart-line'
}

export default function Accounts() {
    const { t } = useLanguage()
    const { symbol, formatCurrency, toInput, toBase } = useCurrency()
    const { showToast } = useToast()
    const { data: accounts = [], isLoading } = useAccounts()
    const addAccount = useAddAccount()
    const updateAccount = useUpdateAccount()
    const deleteAccount = useDeleteAccount()
    const [form, setForm] = useState(null) // the account being edited, {} for a new one

    const total = accounts.reduce((sum, acc) => sum + Number(acc.balance || 0), 0)

    const handleSave = async (values) => {
        const account = { ...values, currency: form.currency || 'INR', balance: toBase(values.balance, form.balance) }
        await (form.id ? updateAccount.mutateAsync({ id: form.id, ...account }) : addAccount.mutateAsync(account))
        showToast('Account saved', 'success')
    }

    const remove = async (acc) => {
        if (!window.confirm(t('Delete the account "{0}"? Its expenses and income stay in your lists.', [acc.name]))) return
        try {
            await deleteAccount.mutateAsync(acc.id)
            showToast('Account deleted', 'success')
        } catch (error) {
            console.error('Error deleting account:', error)
            showToast(error.response?.data?.message || 'Could not delete it. Please try again.', 'error')
        }
    }

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('accounts')} subtitle="Your bank accounts, cards and cash">
                    {!form && (
                        <button className="dash-primary-btn" onClick={() => setForm({})}>
                            <i className="fas fa-plus"></i> {t('add_account')}
                        </button>
                    )}
                </PageHeader>

                {form && (
                    <RecordForm
                        key={form.id || 'new'}
                        title={t(form.id ? 'edit_account' : 'add_account')}
                        fields={[
                            { name: 'name', label: t('name_label'), type: 'text', required: true, maxLength: 100, placeholder: 'HDFC savings, cash...' },
                            { name: 'type', label: t('type_label'), options: [...new Set([...Object.keys(TYPES), form.type || 'Bank Account'])].map(type => ({ value: type, label: type })) },
                            { name: 'balance', label: `${t('current_balance')} (${symbol})`, type: 'number', step: '0.01', required: true, placeholder: '0.00' },
                            { name: 'is_default', label: t('use_as_default'), type: 'checkbox' }
                        ]}
                        initial={{ name: form.name || '', type: form.type || 'Bank Account', balance: toInput(form.balance), is_default: Boolean(form.is_default) }}
                        onSave={handleSave}
                        onClose={() => setForm(null)}
                    />
                )}

                {isLoading ? <div className="panel"><ListSkeleton items={4} /></div> : accounts.length === 0 ? !form && (
                    <EmptyState icon="fas fa-building-columns" title="No accounts yet" description="Add a bank account, card or wallet. Its balance then follows your expenses and income."
                        actionLabel={t('add_account')} onAction={() => setForm({})} />
                ) : (
                    <>
                        <StatRow>
                            <StatCard label={t('total_balance')} value={formatCurrency(total)} tone={total < 0 ? 'bad' : ''} />
                        </StatRow>
                        <section className="panel record-list">
                            {accounts.map(acc => (
                                <RecordRow
                                    key={acc.id}
                                    icon={TYPES[acc.type] || 'fa-building-columns'}
                                    title={<>{acc.name}{acc.is_default && <span className="tag">{t('default_account')}</span>}</>}
                                    label={acc.name}
                                    detail={t(acc.type)}
                                    amount={formatCurrency(acc.balance)}
                                    amountTone={acc.balance < 0 ? 'bad' : ''}
                                    onEdit={() => { setForm(acc); window.scrollTo(0, 0) }}
                                    onDelete={() => remove(acc)}
                                />
                            ))}
                        </section>
                    </>
                )}
            </div>
        </>
    )
}
