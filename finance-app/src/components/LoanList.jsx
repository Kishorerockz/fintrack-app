import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { addMonths, format, parseISO } from 'date-fns'
import AccountSelect from './AccountSelect'
import EmptyState from './EmptyState'
import RecordForm from './RecordForm'
import RecordRow from './RecordRow'
import { StatCard, StatRow } from './StatCards'
import { useToast } from './Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { todayISO } from '../lib/dates'
import { refreshMoney } from '../lib/queryClient'
import api from '../services/api'

/** Money lent to others, or borrowed from them. `form` is the loan being edited, {} for a new one. */
const LoanList = ({ loans, type, form, onForm, onChange }) => {
    const { t } = useLanguage()
    const { showToast } = useToast()
    const { symbol, formatCurrency, toInput, toBase } = useCurrency()
    const queryClient = useQueryClient()
    const [busy, setBusy] = useState(false)
    const [paying, setPaying] = useState(null) // The loan a part is paid back of

    const active = loans.filter(loan => loan.status === 'Active')
    const total = (kind) => active.filter(loan => loan.type === kind).reduce((sum, loan) => sum + Number(loan.left), 0)
    const shown = loans.filter(loan => loan.type === type)

    const handleSave = async (values) => {
        const loan = { ...values, status: form.status || 'Active', principal_amount: toBase(values.principal_amount, form.principal_amount), repaid_amount: toBase(values.repaid_amount || 0, form.repaid_amount || 0) }
        await (form.id ? api.put(`/api/loans/${form.id}`, loan) : api.post('/api/loans', loan))
        showToast('Loan saved', 'success')
        onChange()
    }

    const handlePay = async ({ amount, account_id }) => {
        const { data } = await api.post(`/api/loans/${paying.id}/payments`, { amount: toBase(amount, paying.left), account_id })
        showToast(data.left > 0 ? t('Payment saved. {0} left.', [formatCurrency(data.left)]) : 'Everything is paid back', 'success')
        refreshMoney(queryClient) // The account's balance too
        onChange()
    }

    const run = async (request, message) => {
        setBusy(true)
        try {
            await api.request(request)
            showToast(message, 'success')
            onChange()
        } catch (error) {
            console.error('Failed to update the loan:', error)
            showToast(error.response?.data?.message || 'Something went wrong. Please try again.', 'error')
        } finally {
            setBusy(false)
        }
    }

    const setPaid = (loan, paid) => run(
        { method: 'put', url: `/api/loans/${loan.id}`, data: { status: paid ? 'Paid' : 'Active' } },
        paid ? 'Marked as paid' : 'Marked as not paid')

    const remove = (loan) => window.confirm(t('delete_loan_confirmation'))
        && run({ method: 'delete', url: `/api/loans/${loan.id}` }, 'Loan deleted')

    const detail = (loan) => [
        loan.start_date && loan.duration > 0 && t('until_date').replace('{date}', format(addMonths(parseISO(String(loan.start_date).slice(0, 10)), Number(loan.duration)), 'MMM yyyy')),
        loan.interest_rate > 0 && t('percent_interest').replace('{rate}', loan.interest_rate)
    ].filter(Boolean).join(', ')

    return (
        <>
            {form && (
                <RecordForm
                    key={form.id || 'new'}
                    title={t(form.id ? 'edit_loan' : 'add_loan')}
                    fields={[
                        { name: 'type', label: t('type'), options: [{ value: 'Lent', label: t('lent') }, { value: 'Borrowed', label: t('borrowed') }] },
                        { name: 'entity_name', label: t('person_or_bank'), type: 'text', required: true, maxLength: 100 },
                        { name: 'principal_amount', label: `${t('amount')} (${symbol})`, type: 'number', inputMode: 'decimal', min: '0.01', step: '0.01', required: true },
                        { name: 'interest_rate', label: t('interest_rate'), type: 'number', inputMode: 'decimal', min: '0', step: 'any', required: true },
                        { name: 'duration', label: t('duration'), type: 'number', inputMode: 'numeric', min: '1', step: '1', required: true },
                        { name: 'start_date', label: t('start_date'), type: 'date', required: true },
                        form.id && { name: 'repaid_amount', label: `${t('Paid back so far')} (${symbol})`, type: 'number', inputMode: 'decimal', min: '0', step: '0.01' }
                    ].filter(Boolean)}
                    initial={{
                        type: form.type || type, entity_name: form.entity_name || '', principal_amount: toInput(form.principal_amount),
                        interest_rate: form.interest_rate ?? 0, duration: form.duration || '', start_date: form.start_date ? String(form.start_date).slice(0, 10) : todayISO(),
                        repaid_amount: toInput(form.repaid_amount || 0)
                    }}
                    onSave={handleSave}
                    onClose={() => onForm(null)}
                />
            )}

            {paying && (
                <RecordForm
                    title={t(paying.type === 'Lent' ? '{0} paid you back' : 'Pay back {0}', [paying.entity_name])}
                    fields={[{ name: 'amount', label: `${t('amount')} (${symbol})`, type: 'number', inputMode: 'decimal', min: '0.01', step: '0.01', required: true, autoFocus: true }]}
                    initial={{ amount: '', account_id: '' }}
                    extra={(values, onChange) => <AccountSelect label={paying.type === 'Lent' ? 'Money goes to' : 'paid_from'} value={values.account_id} onChange={onChange} />}
                    onSave={handlePay}
                    onClose={() => setPaying(null)}
                />
            )}

            {loans.length > 0 && (
                <StatRow>
                    <StatCard label={t('total_owed_to_me')} value={formatCurrency(total('Lent'))} tone="good" />
                    <StatCard label={t('total_i_owe')} value={formatCurrency(total('Borrowed'))} tone="bad" />
                </StatRow>
            )}

            {shown.length === 0 ? !form && (
                <EmptyState icon="fas fa-handshake" title={t(type === 'Lent' ? 'nobody_owes_you' : 'you_owe_nobody')} description={t('loans_hint')}
                    actionLabel={t('add_loan')} onAction={() => onForm({})} />
            ) : (
                <section className="panel record-list">
                    {shown.map(loan => {
                        const paid = loan.status !== 'Active'
                        return (
                            <RecordRow
                                key={loan.id}
                                icon={loan.type === 'Lent' ? 'fa-arrow-down' : 'fa-arrow-up'}
                                title={<>{loan.entity_name}{paid && <span className="tag">{t('paid')}</span>}</>}
                                label={loan.entity_name}
                                detail={detail(loan)}
                                amount={formatCurrency(paid ? loan.total : loan.left)}
                                amountDetail={!paid && <span className="private">{loan.repaid_amount > 0
                                    ? t('left of {0}', [formatCurrency(loan.total)])
                                    : loan.total > loan.principal_amount && t('with {0} interest', [formatCurrency(loan.total - loan.principal_amount)])}</span>}
                                action={(
                                    <>
                                    {!paid && (
                                        <button className="btn-quiet" onClick={() => setPaying(loan)} aria-label={`${t('Add payment')} ${loan.entity_name}`}>
                                            {t('Add payment')}
                                        </button>
                                    )}
                                    <button className="btn-quiet" onClick={() => setPaid(loan, !paid)} disabled={busy} aria-label={`${t(paid ? 'not_paid_yet' : 'mark_paid')} ${loan.entity_name}`}>
                                        {t(paid ? 'not_paid_yet' : 'mark_paid')}
                                    </button>
                                    </>
                                )}
                                onEdit={() => { onForm(loan); window.scrollTo(0, 0) }}
                                onDelete={() => remove(loan)}
                            />
                        )
                    })}
                </section>
            )}
        </>
    )
}

export default LoanList
