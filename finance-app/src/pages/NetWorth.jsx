import { useState, useEffect } from 'react';
import api from '../services/api';
import EmptyState from '../components/EmptyState'
import PageHeader from '../components/PageHeader'
import { StatCard, StatRow } from '../components/StatCards'
import { useLanguage } from '../context/LanguageContext';
import { formatDate } from '../lib/dates'
import { useCurrency } from '../hooks/useCurrency';
import { DashboardSkeleton } from '../components/LoadingSkeleton';
import { useTheme } from '../context/ThemeContext';
import { chartColors, moneyChartOptions } from '../utils/charts';
import { Line } from 'react-chartjs-2';
import '../styles/dashboard-redesign.css';

export default function NetWorth() {
    const [netWorthData, setNetWorthData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const { t } = useLanguage();
    const { symbol, formatCurrency: formatAmount, fromBase } = useCurrency();
    const { isDark } = useTheme();

    useEffect(() => {
        const fetchNetWorth = async () => {
            try {
                const res = await api.get('/api/net-worth/history');
                if (res.data.success) {
                    setNetWorthData(res.data);
                } else {
                    setError(t('Failed to load net worth data'));
                }
            } catch (err) {
                console.error(err);
                setError(t('Error connecting to server fetching net worth'));
            } finally {
                setLoading(false);
            }
        };
        fetchNetWorth();
    }, []);

    const colors = chartColors(isDark);
    const chartOptions = moneyChartOptions({ isDark, symbol, maxTicks: 10 });

    const getChartData = () => {
        // One point is not a trend yet
        const savedDays = (netWorthData?.history || []).filter(item => item.net_worth !== null);
        if (savedDays.length < 2) return null;

        const labels = netWorthData.history.map(item => formatDate(item.date, { day: 'numeric', month: 'short' }));

        return {
            labels,
            datasets: [
                {
                    fill: true,
                    label: 'Net Worth',
                    data: netWorthData.history.map(item => item.net_worth === null ? null : fromBase(item.net_worth)),
                    spanGaps: true,
                    borderColor: colors.income,
                    backgroundColor: `${colors.income}22`,
                    tension: 0.4,
                    borderWidth: 2.5,
                    pointRadius: 3,
                    pointHoverRadius: 6,
                    pointBackgroundColor: colors.income,
                    pointBorderColor: '#fff',
                    pointBorderWidth: 2,
                }
            ],
        };
    };

    const chartData = getChartData();

    return (
        <>
            <div className="dashboard-content">
                <PageHeader title={t('net_worth')} subtitle="Everything you own, minus everything you owe" />

                {loading ? (
                    <DashboardSkeleton />
                ) : error ? (
                    <EmptyState icon="fas fa-circle-exclamation" title="Could not load your net worth" description="Please check your connection and reload the page." />
                ) : (
                    <>
                        <StatRow>
                            <StatCard label={t('net_worth')} value={formatAmount(netWorthData.current_net_worth)} icon="fa-scale-balanced"
                                tone={netWorthData.current_net_worth >= 0 ? 'good' : 'bad'} hint="Assets minus debts" />
                            <StatCard label="Assets" value={formatAmount(netWorthData.current_assets)} icon="fa-arrow-up"
                                hint="Accounts, savings, investments and money lent" />
                            <StatCard label="Debts" value={formatAmount(netWorthData.current_liabilities)} icon="fa-arrow-down"
                                hint="Money borrowed, EMIs and overdrawn accounts" />
                        </StatRow>

                        <section className="panel">
                            <div className="panel-header"><h2>{t('Last 30 days')}</h2></div>
                            {chartData ? (
                                <div className="chart-box tall">
                                    <Line options={chartOptions} data={chartData} role="img" aria-label={t('Net worth in the last 30 days')} />
                                </div>
                            ) : (
                                <p className="panel-empty">{t('We started tracking your net worth today. The trend appears once there are at least two days of data.')}</p>
                            )}
                        </section>
                    </>
                )}
            </div>
        </>
    );
}

