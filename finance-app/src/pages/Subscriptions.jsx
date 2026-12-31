import { useState, useEffect } from 'react';
import api from '../services/api';
import PageHeader from '../components/PageHeader'
import { useLanguage } from '../context/LanguageContext';
import { useCurrency } from '../hooks/useCurrency';
import { ListSkeleton } from '../components/LoadingSkeleton';
import RecurringBills from '../components/RecurringBills';
import RecordRow from '../components/RecordRow';
import { categoryIcon } from '../lib/categories';
import { formatDay } from '../lib/dates';
import '../styles/dashboard-redesign.css';

export default function Subscriptions() {
    const [subscriptions, setSubscriptions] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [adding, setAdding] = useState(false);
    const { t } = useLanguage();
    const { formatCurrency: formatAmount } = useCurrency();

    // Track dismissed subscriptions in localStorage
    const [dismissed, setDismissed] = useState(() => {
        try {
            return JSON.parse(localStorage.getItem('dismissed_subscriptions') || '[]');
        } catch { return []; }
    });

    useEffect(() => {
        const fetchSubscriptions = async () => {
            try {
                const res = await api.get('/api/subscriptions/auto-detect');
                if (res.data.success) {
                    setSubscriptions(res.data.subscriptions);
                } else {
                    setError(t('Could not check your expenses. Please reload the page.'));
                }
            } catch (err) {
                console.error(err);
                setError(t('Could not check your expenses. Please reload the page.'));
            } finally {
                setLoading(false);
            }
        };
        fetchSubscriptions();
    }, []);

    const visibleSubs = subscriptions.filter(s => !dismissed.includes(s.merchant));

    const handleDismiss = (merchant) => {
        const updated = [...dismissed, merchant];
        setDismissed(updated);
        localStorage.setItem('dismissed_subscriptions', JSON.stringify(updated));
    };

    const getTotalMonthly = () => {
        return visibleSubs.reduce((total, sub) => {
            if (sub.cycle === 'Weekly') return total + (sub.avg_amount * 4.33);
            if (sub.cycle === 'Yearly') return total + (sub.avg_amount / 12);
            return total + sub.avg_amount;
        }, 0);
    };

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('bills_and_subscriptions')} subtitle="Rent, phone, streaming and anything else you pay regularly">
                    {!adding && (
                        <button className="dash-primary-btn" onClick={() => setAdding(true)}>
                            <i className="fas fa-plus"></i> {t('add_bill')}
                        </button>
                    )}
                </PageHeader>
                <RecurringBills adding={adding} onAddingChange={setAdding} />

                {loading ? (
                    <div className="panel"><ListSkeleton items={3} /></div>
                ) : (
                    <section className="panel record-list">
                        <div className="panel-header">
                            <h2>{t('found_in_expenses')}</h2>
                            {visibleSubs.length > 0 && <span className="private">{formatAmount(getTotalMonthly())} {t('per_month')}</span>}
                        </div>
                        {error && <p className="record-empty">{error}</p>}
                        {!error && visibleSubs.length === 0 && <p className="record-empty">{t('none_found_in_expenses')}</p>}
                        {visibleSubs.map(sub => (
                            <RecordRow
                                key={sub.merchant}
                                icon={categoryIcon(`${sub.merchant} subscription`)}
                                title={sub.merchant}
                                detail={t('found_every').replace('{cycle}', t(sub.cycle.toLowerCase(), sub.cycle)).replace('{date}', formatDay(sub.next_expected))}
                                amount={formatAmount(sub.avg_amount)}
                                action={<button className="btn-quiet" onClick={() => handleDismiss(sub.merchant)} aria-label={`${t('hide')} ${sub.merchant}`}>{t('hide')}</button>}
                            />
                        ))}
                        {dismissed.length > 0 && (
                            <div className="workspace-manage">
                                <button className="btn-quiet" onClick={() => { setDismissed([]); localStorage.removeItem('dismissed_subscriptions') }}>
                                    <i className="fas fa-rotate-left" aria-hidden="true"></i> {t('Show hidden (')}{dismissed.length})
                                </button>
                            </div>
                        )}
                    </section>
                )}
            </div>
        </>
    );
}
