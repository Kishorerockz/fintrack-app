import { Line } from 'react-chartjs-2'
import { useLanguage } from '../context/LanguageContext'
import { useTheme } from '../context/ThemeContext'
import { useForecast } from '../hooks/useApi'
import { useCurrency } from '../hooks/useCurrency'
import { chartColors, moneyChartOptions } from '../utils/charts'

/** The balance of the next 30 days, if spending goes on like now */
const ForecastChart = () => {
  const { t } = useLanguage()
  const { isDark } = useTheme()
  const { symbol, formatCurrency, fromBase } = useCurrency()
  const { data: forecastData } = useForecast()
  const forecast = forecastData?.forecast || []
  if (forecast.length === 0) return null

  const colors = chartColors(isDark)
  const area = { fill: true, cubicInterpolationMode: 'monotone', borderWidth: 2, borderColor: colors.income, backgroundColor: `${colors.income}22` }

  const forecastOptions = moneyChartOptions({ isDark, symbol })
  forecastOptions.scales.y.beginAtZero = false
  forecastOptions.plugins.tooltip.callbacks.afterBody = (items) => forecast[items[0]?.dataIndex]?.has_bills ? [t('Bill due on this day')] : []

  return (
    <section className="panel">
      <div className="panel-header">
        <h2>{t('cash_flow_forecast')}</h2>
        <span>{t('Next 30 days from what you have now, without new income, at')} {formatCurrency(forecastData.avg_daily_spend)} {t('a day')}</span>
      </div>
      <div className="chart-box">
        <Line
          role="img"
          aria-label={t('cash_flow_forecast')}
          data={{
            labels: forecast.map(day => day.display_date),
            datasets: [{
              ...area,
              label: t('balance'),
              data: forecast.map(day => fromBase(day.projected_balance)),
              pointRadius: forecast.map(day => day.has_bills ? 4 : 0),
              pointBackgroundColor: '#e0a11b',
              pointBorderColor: '#e0a11b'
            }]
          }}
          options={forecastOptions}
        />
      </div>
      {forecast.some(day => day.projected_balance < 0) && (
        <p className="notice bad"><i className="fas fa-exclamation-triangle"></i> {t('At this pace your balance drops below zero in the next 30 days.')}</p>
      )}
    </section>
  )
}

export default ForecastChart
