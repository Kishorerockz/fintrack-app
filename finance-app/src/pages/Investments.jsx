import { useCallback, useEffect, useState } from 'react'
import PageHeader from '../components/PageHeader'
import EmptyState from '../components/EmptyState'
import RecordForm from '../components/RecordForm'
import RecordRow from '../components/RecordRow'
import { StatCard, StatRow } from '../components/StatCards'
import { ListSkeleton } from '../components/LoadingSkeleton'
import { useToast } from '../components/Toast'
import { useLanguage } from '../context/LanguageContext'
import { useCurrency } from '../hooks/useCurrency'
import api from '../services/api'
import '../styles/dashboard-redesign.css'

const TYPES = {
    'Stock': ['Stock', 'fa-chart-line'],
    'Crypto': ['Cryptocurrency', 'fa-coins'],
    'Mutual Fund': ['Mutual fund or ETF', 'fa-layer-group'],
    'Real Estate': ['Real estate', 'fa-house']
}

const percent = (gain, invested) => invested > 0 ? ` (${Math.abs((gain / invested) * 100).toFixed(1)}%)` : ''

const Investments = () => {
    const { showToast } = useToast()
    const { t } = useLanguage()
    const { symbol, formatCurrency, toInput, toBase } = useCurrency()
    const [investments, setInvestments] = useState([])
    const [loading, setLoading] = useState(true)
    const [form, setForm] = useState(null) // the investment being edited, {} for a new one

    const load = useCallback(async () => {
        try {
            const { data } = await api.get('/api/investments')
            setInvestments(data.investments || [])
        } catch (error) {
            console.error('Error fetching investments:', error)
            showToast('Could not load your investments. Please reload the page.', 'error')
        } finally {
            setLoading(false)
        }
    }, [showToast])

    useEffect(() => { load() }, [load])

    const invested = investments.reduce((sum, inv) => sum + inv.quantity * inv.purchase_price, 0)
    const current = investments.reduce((sum, inv) => sum + inv.quantity * inv.current_price, 0)
    const signed = (amount) => (amount > 0 ? '+' : '') + formatCurrency(amount)
    const tone = (amount) => amount < 0 ? 'bad' : amount > 0 ? 'good' : ''

    const handleSave = async (values) => {
        const investment = {
            ...values,
            purchase_price: toBase(values.purchase_price, form.purchase_price),
            current_price: toBase(values.current_price, form.current_price)
        }
        await (form.id ? api.put(`/api/investments/${form.id}`, investment) : api.post('/api/investments', investment))
        showToast('Investment saved', 'success')
        load()
    }

    const remove = async (inv) => {
        if (!window.confirm(t('Delete "{0}" from your investments?', [inv.asset_name]))) return
        try {
            await api.delete(`/api/investments/${inv.id}`)
            showToast('Deleted', 'success')
            load()
        } catch (error) {
            console.error('Failed to delete investment:', error)
            showToast('Could not delete it. Please try again.', 'error')
        }
    }

    const price = { type: 'number', inputMode: 'decimal', min: '0', step: '0.01', required: true }

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('investments')} subtitle="Stocks, funds, crypto and property">
                    {!form && (
                        <button className="dash-primary-btn" onClick={() => setForm({})}>
                            <i className="fas fa-plus"></i> {t('add_asset')}
                        </button>
                    )}
                </PageHeader>

                {form && (
                    <RecordForm
                        key={form.id || 'new'}
                        title={t(form.id ? 'edit_asset' : 'add_asset')}
                        fields={[
                            { name: 'asset_name', label: t('name_label'), type: 'text', required: true, maxLength: 100, placeholder: 'Apple, Nifty 50 fund...' },
                            { name: 'asset_symbol', label: 'Short name', type: 'text', required: true, maxLength: 20, placeholder: 'AAPL' },
                            { name: 'asset_type', label: t('type_label'), options: Object.entries(TYPES).map(([value, [label]]) => ({ value, label })) },
                            { name: 'quantity', label: 'Quantity', type: 'number', inputMode: 'decimal', min: '0', step: 'any', required: true },
                            { name: 'purchase_price', label: `Price you paid for one (${symbol})`, ...price },
                            { name: 'current_price', label: `Price of one today (${symbol})`, ...price },
                            { name: 'notes', label: t('note'), type: 'text', maxLength: 500 }
                        ]}
                        initial={{
                            asset_name: form.asset_name || '', asset_symbol: form.asset_symbol || '', asset_type: form.asset_type || 'Stock',
                            quantity: form.quantity ?? '', purchase_price: toInput(form.purchase_price), current_price: toInput(form.current_price), notes: form.notes || ''
                        }}
                        onSave={handleSave}
                        onClose={() => setForm(null)}
                    />
                )}

                {loading ? <div className="panel"><ListSkeleton items={4} /></div> : investments.length === 0 ? !form && (
                    <EmptyState icon="fas fa-chart-line" title="No investments yet" description="Add a stock, fund, coin or property to see what it is worth now."
                        actionLabel={t('add_asset')} onAction={() => setForm({})} />
                ) : (
                    <>
                        <StatRow>
                            <StatCard label="Worth now" value={formatCurrency(current)} />
                            <StatCard label="Paid" value={formatCurrency(invested)} />
                            <StatCard label={current < invested ? 'Loss' : 'Gain'} value={signed(current - invested) + percent(current - invested, invested)} tone={tone(current - invested)} />
                        </StatRow>
                        <section className="panel record-list">
                            {investments.map(inv => {
                                const cost = inv.quantity * inv.purchase_price
                                const worth = inv.quantity * inv.current_price
                                return (
                                    <RecordRow
                                        key={inv.id}
                                        icon={TYPES[inv.asset_type]?.[1] || 'fa-chart-line'}
                                        title={inv.asset_name}
                                        detail={`${inv.asset_symbol}, ${inv.quantity} × ${formatCurrency(inv.current_price)}`}
                                        amount={formatCurrency(worth)}
                                        amountDetail={<span className={`private ${tone(worth - cost)}`}>{signed(worth - cost)}{percent(worth - cost, cost)}</span>}
                                        onEdit={() => { setForm(inv); window.scrollTo(0, 0) }}
                                        onDelete={() => remove(inv)}
                                    />
                                )
                            })}
                        </section>
                    </>
                )}
            </div>
        </>
    )
}

export default Investments
