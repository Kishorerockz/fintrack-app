import {
  Chart as ChartJS, CategoryScale, LinearScale, PointElement, LineElement, BarElement, ArcElement,
  Tooltip, Legend, Filler
} from 'chart.js'
import { format, subDays, subMonths } from 'date-fns'

ChartJS.defaults.font.family = "'Anek Latin Variable', 'Anek Tamil Variable', 'Anek Devanagari Variable', system-ui, sans-serif"
ChartJS.defaults.font.size = 13
const isStill = () => document.documentElement.dataset.reduceMotion === 'true' || window.matchMedia('(prefers-reduced-motion: reduce)').matches
ChartJS.defaults.animation = { duration: () => isStill() ? 0 : 550, easing: 'easeOutQuart' }
ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, ArcElement, Tooltip, Legend, Filler)

const CATEGORY_COLORS = ['#1f3a8a', '#e0a11b', '#a62a41', '#4f8f5b', '#7a5fb0', '#3f86c4', '#c46a2b', '#8f868b']
const CATEGORY_COLORS_DARK = ['#9db4ff', '#f0b429', '#ef7f93', '#7cc48a', '#b79be8', '#6fc3e8', '#f0935a', '#b8aeb3']
export const categoryColors = (isDark) => (isDark ? CATEGORY_COLORS_DARK : CATEGORY_COLORS)

export const chartColors = (isDark) => ({
  text: isDark ? '#b3a9af' : '#645960',
  grid: isDark ? 'rgba(255, 255, 255, 0.06)' : 'rgba(0, 0, 0, 0.06)',
  tooltipBg: isDark ? '#28232e' : '#ffffff',
  tooltipText: isDark ? '#f3eef0' : '#221a1e',
  tooltipBorder: isDark ? 'rgba(255, 255, 255, 0.12)' : 'rgba(0, 0, 0, 0.12)',
  income: isDark ? '#9db4ff' : '#1f3a8a',
  expense: isDark ? '#ef7f93' : '#b03049'
})

/** Options shared by the line and bar charts: quiet grid, money on the y axis and in the tooltip */
export const moneyChartOptions = ({ isDark, symbol, legend = false, maxTicks = 8 }) => {
  const colors = chartColors(isDark)
  const amount = (value, options) => (value < 0 ? '−' : '') + symbol + Math.abs(Number(value)).toLocaleString(undefined, options)
  const money = (value) => amount(value, { maximumFractionDigits: 2 })
  const short = (value) => amount(value, { notation: 'compact', maximumFractionDigits: 1 })
  return {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: 'index', intersect: false },
    plugins: {
      legend: {
        display: legend,
        position: 'bottom',
        labels: { color: colors.text, usePointStyle: true, pointStyle: 'circle', boxHeight: 7, padding: 16 }
      },
      tooltip: {
        backgroundColor: colors.tooltipBg,
        titleColor: colors.tooltipText,
        bodyColor: colors.tooltipText,
        borderColor: colors.tooltipBorder,
        borderWidth: 1,
        padding: 10,
        callbacks: { label: (item) => ` ${item.dataset.label}: ${money(item.parsed.y)}` }
      }
    },
    scales: {
      x: { grid: { display: false }, border: { display: false }, ticks: { color: colors.text, maxRotation: 0, autoSkip: true, maxTicksLimit: maxTicks } },
      y: { beginAtZero: true, grid: { color: colors.grid }, border: { display: false }, ticks: { color: colors.text, maxTicksLimit: 6, callback: short } }
    }
  }
}

/** What was spent on each day of this month so far, from the 1st. Not converted: the caller formats it. */
export const spendingThisMonth = (trend) => dailyAmounts(trend, new Date().getDate(), amount => amount || 0).amounts

/** One amount per day for the last `days` days, with 0 for days without data */
export const dailyAmounts = (trend, days, fromBase) => {
  const byDate = {}
  trend?.dates?.forEach((date, idx) => { byDate[date] = trend.amounts[idx] })
  const dates = Array.from({ length: days }, (_, i) => format(subDays(new Date(), days - 1 - i), 'yyyy-MM-dd'))
  return { dates, amounts: dates.map(date => fromBase(byDate[date])) }
}

/** Totals for this month and the 11 before it */
export const monthlyAmounts = (trend, fromBase) => {
  const byMonth = {}
  trend?.dates?.forEach((date, idx) => {
    const key = date.slice(0, 7)
    byMonth[key] = (byMonth[key] || 0) + trend.amounts[idx]
  })
  const months = Array.from({ length: 12 }, (_, i) => subMonths(new Date(), 11 - i))
  return {
    labels: months.map(month => format(month, 'MMM')),
    amounts: months.map(month => fromBase(byMonth[format(month, 'yyyy-MM')]))
  }
}
