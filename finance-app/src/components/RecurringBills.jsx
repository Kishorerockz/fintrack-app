import { useState } from 'react'
import RecordForm from './RecordForm'
import RecordRow from './RecordRow'
import AccountSelect from './AccountSelect'
import { ListSkeleton } from './LoadingSkeleton'
import { useToast } from './Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { useCategories, useRecurringBills, useSaveRecord } from '../hooks/useApi'
import { categoryIcon } from '../lib/categories'
import { formatDay, todayISO } from '../lib/dates'

const URL = '/api/recurring-expenses'

/** Bills the user pays again and again. Marking one as paid adds the expense and moves the date on. */
const RecurringBills = ({ adding, onAddingChange }) => {
    const { t } = useLanguage()
    const { showToast } = useToast()
    const { symbol, formatCurrency, toInput, toBase } = useCurrency()
    const { data: bills = [], isLoading } = useRecurringBills()
    const { data: categories } = useCategories()
    const save = useSaveRecord()
    const [editing, setEditing] = useState(null)

    const close = () => { setEditing(null); onAddingChange(false) }
    const bill = editing || {}
    const names = [...(categories?.standard || []), ...(categories?.custom || []).map(c => c.name)]
    const categoryNames = [...new Set([...names, bill.category || 'Bills'])]

    const fields = [
        { name: 'name', label: t('name_label'), type: 'text', required: true, maxLength: 100, placeholder: 'Rent, Netflix...' },
        { name: 'amount', label: `${t('amount')} (${symbol})`, type: 'number', inputMode: 'decimal', min: '0.01', step: '0.01', required: true },
        {
            name: 'frequency', label: t('frequency'),
            options: ['weekly', 'monthly', 'yearly', ...(bill.frequency === 'daily' ? ['daily'] : [])].map(f => ({ value: f, label: t(f) }))
        },
        { name: 'due', label: t('next_due_label'), type: 'date', required: true },
        { name: 'category', label: t('category'), options: categoryNames.map(c => ({ value: c, label: t(c.toLowerCase(), c) })) }
    ]

    const handleSave = async ({ due, ...values }) => {
        const data = { ...values, amount: toBase(values.amount, editing?.amount) }
        // An unchanged date isn't sent, so a bill on the 31st stays on the last day of the month
        if (!editing) data.start_date = due
        else if (due !== editing.next_due_date) data.next_due_date = due
        await save.mutateAsync({ method: editing ? 'put' : 'post', url: editing ? `${URL}/${editing.id}` : URL, data })
        showToast('Bill saved', 'success')
    }

    const run = async (request, message) => {
        try {
            const data = await save.mutateAsync(request)
            showToast(typeof message === 'function' ? message(data) : message, 'success')
        } catch (error) {
            showToast(error.response?.data?.message || 'Something went wrong. Please try again.', 'error')
        }
    }

    const pay = (b) => run(
        { method: 'post', url: `${URL}/${b.id}/process`, data: { due_date: b.next_due_date } },
        ({ from_phone: found }) => found
            ? t('{0} paid. Your phone already added this payment ({1}), so it is counted once.', [b.name, found])
            : t('{0} paid and added to your expenses', [b.name]))

    const remove = (b) => window.confirm(t('Delete the bill "{0}"? Expenses already recorded stay.', [b.name]))
        && run({ method: 'delete', url: `${URL}/${b.id}` }, 'Bill deleted')

    const detail = (b) => {
        if (!b.is_active) return t('ended')
        const overdue = b.next_due_date < todayISO()
        return `${t(b.frequency)}, ${overdue ? t('overdue_since') : t('due_on')} ${formatDay(b.next_due_date)}`
    }

    return (
        <>
            {(adding || editing) && (
                <RecordForm
                    key={editing?.id || 'new'}
                    title={editing ? t('edit_bill') : t('add_bill')}
                    fields={fields}
                    initial={{
                        name: bill.name || '',
                        amount: toInput(bill.amount),
                        frequency: bill.frequency || 'monthly',
                        due: bill.next_due_date || todayISO(),
                        category: bill.category || 'Bills',
                        account_id: bill.account_id || ''
                    }}
                    onSave={handleSave}
                    onClose={close}
                    extra={(values, onChange) => <AccountSelect value={values.account_id} onChange={onChange} />}
                />
            )}
            <section className="panel record-list">
                <h2>{t('your_bills')}</h2>
                {isLoading ? <ListSkeleton items={3} /> : bills.length === 0 ? (
                    <p className="record-empty">{t('no_bills')}</p>
                ) : bills.map(b => (
                    <RecordRow
                        key={b.id}
                        icon={categoryIcon(`${b.name} ${b.category}`)}
                        title={b.name}
                        detail={detail(b)}
                        detailTone={b.is_active && b.next_due_date < todayISO() ? 'bad' : ''}
                        amount={formatCurrency(b.amount)}
                        action={b.is_active && (
                            <button className="btn-quiet" onClick={() => pay(b)} disabled={save.isPending} aria-label={`${t('mark_paid')} ${b.name}`}>
                                <i className="fas fa-check" aria-hidden="true"></i> {t('mark_paid')}
                            </button>
                        )}
                        onEdit={() => { setEditing(b); onAddingChange(false) }}
                        onDelete={() => remove(b)}
                    />
                ))}
            </section>
        </>
    )
}

export default RecurringBills
