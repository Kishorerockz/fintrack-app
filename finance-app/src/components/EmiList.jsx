import { useState } from 'react'
import RecordForm from './RecordForm'
import RecordRow from './RecordRow'
import AccountSelect from './AccountSelect'
import { ListSkeleton } from './LoadingSkeleton'
import { StatCard, StatRow } from './StatCards'
import { useToast } from './Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { useEMIs, useSaveRecord } from '../hooks/useApi'
import { formatDay, todayISO } from '../lib/dates'

/** Things bought in monthly installments. Marking a month as paid adds the expense and counts it down. */
const EmiList = ({ adding, onAddingChange }) => {
    const { t } = useLanguage()
    const { showToast } = useToast()
    const { symbol, formatCurrency, toInput, toBase } = useCurrency()
    const { data: emis = [], isLoading } = useEMIs()
    const save = useSaveRecord()
    const [editing, setEditing] = useState(null)

    const emi = editing || {}
    const active = emis.filter(e => e.remaining_tenure > 0)
    const perMonth = active.reduce((sum, e) => sum + Number(e.monthly_installment), 0)
    const left = active.reduce((sum, e) => sum + e.monthly_installment * e.remaining_tenure, 0)

    const money = { type: 'number', inputMode: 'decimal', min: '0.01', step: '0.01', required: true }
    const fields = [
        { name: 'name', label: t('name_label'), type: 'text', required: true, maxLength: 100, placeholder: 'Phone, car...' },
        { name: 'total_amount', label: `${t('total_price')} (${symbol})`, ...money },
        { name: 'monthly_installment', label: `${t('monthly_installment')} (${symbol})`, ...money },
        { name: 'remaining_tenure', label: t('months_left'), type: 'number', inputMode: 'numeric', min: '0', max: '600', step: '1', required: true },
        { name: 'start_date', label: t('next_due_label'), type: 'date', required: true }
    ]

    const handleSave = async (values) => {
        await save.mutateAsync({
            method: editing ? 'put' : 'post',
            url: editing ? `/api/emis/${editing.id}` : '/api/emis',
            data: {
                ...values,
                total_amount: toBase(values.total_amount, editing?.total_amount),
                monthly_installment: toBase(values.monthly_installment, editing?.monthly_installment)
            }
        })
        showToast('EMI saved', 'success')
    }

    const run = async (request, message) => {
        try {
            const data = await save.mutateAsync(request)
            showToast(typeof message === 'function' ? message(data) : message, 'success')
        } catch (error) {
            showToast(error.response?.data?.message || 'Something went wrong. Please try again.', 'error')
        }
    }

    const pay = (e) => run(
        { method: 'post', url: `/api/emis/${e.id}/pay`, data: { remaining_tenure: e.remaining_tenure } },
        ({ from_phone: found }) => found
            ? t('{0} paid. Your phone already added this payment ({1}), so it is counted once.', [e.name, found])
            : t('{0} installment added to your expenses', [e.name]))

    const remove = (e) => window.confirm(t('Delete the EMI "{0}"? Installments already recorded stay in your expenses.', [e.name]))
        && run({ method: 'delete', url: `/api/emis/${e.id}` }, 'EMI deleted')

    const isOverdue = (e) => e.remaining_tenure > 0 && e.start_date && String(e.start_date).slice(0, 10) < todayISO()

    const detail = (e) => {
        if (!(e.remaining_tenure > 0)) return t('paid_off')
        const due = e.start_date ? `, ${isOverdue(e) ? t('overdue_since') : t('due_on')} ${formatDay(e.start_date)}` : ''
        return `${e.remaining_tenure} ${t('months_left').toLowerCase()}${due}`
    }

    return (
        <>
            <StatRow>
                <StatCard label={t('emis_per_month')} value={formatCurrency(perMonth)} icon="fa-calendar" />
                <StatCard label={t('left_to_pay')} value={formatCurrency(left)} icon="fa-hourglass-half" />
            </StatRow>
            {(adding || editing) && (
                <RecordForm
                    key={editing?.id || 'new'}
                    title={editing ? t('edit_emi') : t('add_emi')}
                    fields={fields}
                    initial={{
                        name: emi.name || '',
                        total_amount: toInput(emi.total_amount),
                        monthly_installment: toInput(emi.monthly_installment),
                        remaining_tenure: emi.remaining_tenure ?? '',
                        start_date: emi.start_date ? String(emi.start_date).slice(0, 10) : todayISO(),
                        account_id: emi.account_id || ''
                    }}
                    onSave={handleSave}
                    onClose={() => { setEditing(null); onAddingChange(false) }}
                    extra={(values, onChange) => <AccountSelect value={values.account_id} onChange={onChange} />}
                />
            )}
            <section className="panel record-list">
                <h2>{t('emis')}</h2>
                {isLoading ? <ListSkeleton items={3} /> : emis.length === 0 ? (
                    <p className="record-empty">{t('no_emis')}</p>
                ) : emis.map(e => (
                    <RecordRow
                        key={e.id}
                        icon="fa-calendar-check"
                        title={e.name}
                        detail={detail(e)}
                        detailTone={isOverdue(e) ? 'bad' : ''}
                        amount={formatCurrency(e.monthly_installment)}
                        action={e.remaining_tenure > 0 && (
                            <button className="btn-quiet" onClick={() => pay(e)} disabled={save.isPending} aria-label={`${t('mark_paid')} ${e.name}`}>
                                <i className="fas fa-check" aria-hidden="true"></i> {t('mark_paid')}
                            </button>
                        )}
                        onEdit={() => { setEditing(e); onAddingChange(false) }}
                        onDelete={() => remove(e)}
                    />
                ))}
            </section>
        </>
    )
}

export default EmiList
