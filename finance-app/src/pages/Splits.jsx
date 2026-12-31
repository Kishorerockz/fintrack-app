import { useCallback, useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import PageHeader from '../components/PageHeader'
import EmptyState from '../components/EmptyState'
import RecordRow from '../components/RecordRow'
import { StatCard, StatRow } from '../components/StatCards'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import { categoryIcon } from '../lib/categories'
import { queryKeys } from '../lib/queryClient'
import { refreshMoney } from '../lib/queryClient'
import api from '../services/api'
import '../styles/dashboard-redesign.css'

const total = (splits) => splits.reduce((sum, split) => sum + Number(split.amount), 0)

const Splits = () => {
    const { showToast } = useToast()
    const queryClient = useQueryClient()
    const { t } = useLanguage()
    const { formatCurrency } = useCurrency()
    const [splits, setSplits] = useState({ owed: [], owing: [] })
    const [loading, setLoading] = useState(true)
    const [chosenTab, setTab] = useState(null)
    // 'owed' to the user, or 'owing' by the user. Opens on the one that has something.
    const tab = chosenTab || (splits.owed.length === 0 && splits.owing.length > 0 ? 'owing' : 'owed')

    const load = useCallback(async () => {
        try {
            const [owed, owing] = await Promise.all([api.get('/api/splits/owed'), api.get('/api/splits/owing')])
            setSplits({ owed: owed.data.splits || [], owing: owing.data.splits || [] })
        } catch (error) {
            console.error('Failed to load splits:', error)
            showToast('Could not load your splits. Please reload the page.', 'error')
        } finally {
            setLoading(false)
        }
    }, [showToast])

    useEffect(() => { load() }, [load])

    const answer = async (split, action, done) => {
        try {
            await api.post(`/api/splits/${split.id}/${action}`)
            showToast(done, 'success')
            load()
            queryClient.invalidateQueries({ queryKey: queryKeys.alerts })
            refreshMoney(queryClient)
        } catch (error) {
            console.error('Failed to update a split:', error)
            showToast(error.response?.data?.message || 'Something went wrong. Please try again.', 'error')
        }
    }

    const isOwed = tab === 'owed'
    const nothing = splits.owed.length + splits.owing.length === 0

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('bill_splits')} subtitle="Who owes whom, and settling up" />
                {loading ? <div className="panel"><ListSkeleton items={3} /></div> : nothing ? (
                    <EmptyState icon="fas fa-check" title="All settled up"
                        description="Nobody owes you and you owe nobody. To split a bill with someone from a shared workspace, choose “Split this expense” when you add it." />
                ) : (
                    <>
                        <StatRow>
                            <StatCard label={t('owed_to_you')} value={formatCurrency(total(splits.owed))} tone="good" />
                            <StatCard label={t('you_owe')} value={formatCurrency(total(splits.owing))} tone="bad" />
                        </StatRow>
                        <div className="segmented" role="group" aria-label={t('bill_splits')}>
                            {[['owed', 'owed_to_you'], ['owing', 'you_owe']].map(([key, label]) => (
                                <button key={key} className={tab === key ? 'active' : ''} aria-pressed={tab === key} onClick={() => setTab(key)}>
                                    {t(label)} ({splits[key].length})
                                </button>
                            ))}
                        </div>
                        {splits[tab].length === 0 ? (
                            <EmptyState icon="fas fa-check" title={t(isOwed ? 'nobody_owes_you' : 'you_owe_nobody')} />
                        ) : (
                            <section className="panel record-list">
                                {splits[tab].map(split => {
                                    const person = split.partner
                                    return (
                                        <RecordRow
                                            key={split.id}
                                            icon={categoryIcon(split.expense.category)}
                                            title={isOwed ? t('{0} owes you', [person.name]) : t('You owe {0}', [person.name])}
                                            detail={[
                                                split.expense.note || split.expense.category,
                                                split.is_paid && (isOwed ? t('{0} says it is paid. Did you get it?', [person.name]) : t('Waiting for {0} to confirm', [person.name]))
                                            ].filter(Boolean).join('. ')}
                                            amount={formatCurrency(split.amount)}
                                            amountTone={isOwed ? 'good' : 'bad'}
                                            action={isOwed ? (
                                                <>
                                                    {split.is_paid && (
                                                        <button className="btn-quiet" onClick={() => answer(split, 'not-received', 'They will be asked again')} aria-label={`${t('Not received')} ${person.name}`}>
                                                            {t('Not received')}
                                                        </button>
                                                    )}
                                                    <button className="btn-quiet" onClick={() => answer(split, 'settle', 'Settled. Only your own share counts as your spending now.')} aria-label={`${t('I got it')} ${person.name}`}>
                                                        <i className="fas fa-check" aria-hidden="true"></i> {t('I got it')}
                                                    </button>
                                                </>
                                            ) : !split.is_paid && (
                                                <button className="btn-quiet" onClick={() => answer(split, 'settle', 'Marked as paid. It is settled once they confirm it.')} aria-label={`${t("I've paid")} ${person.name}`}>
                                                    <i className="fas fa-check" aria-hidden="true"></i> {t("I've paid")}
                                                </button>
                                            )}
                                        />
                                    )
                                })}
                            </section>
                        )}
                    </>
                )}
            </div>
        </>
    )
}

export default Splits
