import { format, isValid, parse } from 'date-fns'

const ISO_DATE = 'yyyy-MM-dd'

/** Today in the user's own timezone. toISOString() is UTC, so it gives yesterday early in the morning in India. */
export const todayISO = () => format(new Date(), ISO_DATE)

const LOCALES = { ta: 'ta-IN', hi: 'hi-IN' }

/** The site language, for dates. English dates follow the browser's own style. */
const dateLocale = () => LOCALES[localStorage.getItem('language')]

/** A stored date in the site language. options are those of toLocaleDateString. */
export const formatDate = (iso, options) => {
  const [year, month, day] = String(iso).slice(0, 10).split('-').map(Number)
  return new Date(year, month - 1, day).toLocaleDateString(dateLocale(), options)
}

// The choices in Settings. The first one follows the language, and is used until another one is chosen.
export const DATE_STYLES = { 'D MMM YYYY': null, 'DD/MM/YYYY': 'dd/MM/yyyy', 'M/D/YYYY': 'M/d/yyyy', 'YYYY-MM-DD': 'yyyy-MM-dd', 'DD-MM-YYYY': 'dd-MM-yyyy' }
let numericStyle = null
export const setDateStyle = (name) => { numericStyle = DATE_STYLES[name] || null }

/** Today in one of the DATE_STYLES */
export const dateExample = (name) => DATE_STYLES[name]
  ? format(new Date(), DATE_STYLES[name])
  : formatDate(todayISO(), { day: 'numeric', month: 'short', year: 'numeric' })

/** 2026-01-05 (or a longer timestamp) as "5 Jan 2026" or in the user's style, without shifting it to another timezone */
export const formatDay = (iso) => {
  if (!numericStyle) return formatDate(iso, { day: 'numeric', month: 'short', year: 'numeric' })
  const date = parse(String(iso).slice(0, 10), ISO_DATE, new Date())
  return isValid(date) ? format(date, numericStyle) : ''
}

/** 2026-01-05 as "Monday, 5 January 2026", or "Monday, 05/01/2026" */
export const formatLongDay = (iso) => numericStyle
  ? `${formatDate(iso, { weekday: 'long' })}, ${formatDay(iso)}`
  : formatDate(iso, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

/** "Today", "Yesterday" or "3 days ago" in the site language. Empty for days longer ago than a week. */
export const formatRecentDay = (iso) => {
  const [year, month, day] = String(iso).slice(0, 10).split('-').map(Number)
  const daysAgo = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(year, month - 1, day)) / 86400000)
  if (!(daysAgo >= 0 && daysAgo < 7)) return ''
  const text = new Intl.RelativeTimeFormat(dateLocale() || 'en', { numeric: 'auto' }).format(-daysAgo, 'day')
  return text[0].toUpperCase() + text.slice(1)
}

const NUMERIC_DATE = /^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})(?!\d)/

/** Decide between DD/MM and MM/DD for a whole statement column. Ambiguous columns are read as DD/MM. */
export const isMonthFirst = (values) => {
  const parts = values.map((v) => String(v ?? '').trim().match(NUMERIC_DATE)).filter(Boolean)
  return parts.some((p) => Number(p[2]) > 12) && !parts.some((p) => Number(p[1]) > 12)
}

/** Convert a bank statement date to YYYY-MM-DD. Returns '' when it can't be read, so the user can fill it in. */
export const statementDateToISO = (value, monthFirst = false) => {
  const text = String(value ?? '').trim()
  let date = null

  const iso = text.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)/)
  const numeric = text.match(NUMERIC_DATE)
  const named = text.match(/^(\d{1,2})[-/. ]([A-Za-z]{3})[A-Za-z]*[-/., ]+(\d{2}|\d{4})(?!\d)/)

  if (iso) {
    date = parse(`${iso[1]}-${iso[2]}-${iso[3]}`, 'yyyy-M-d', new Date())
  } else if (numeric) {
    const year = numeric[3].length === 2 ? `20${numeric[3]}` : numeric[3]
    date = parse(`${numeric[1]}-${numeric[2]}-${year}`, monthFirst ? 'M-d-yyyy' : 'd-M-yyyy', new Date())
  } else if (named) {
    const year = named[3].length === 2 ? `20${named[3]}` : named[3]
    date = parse(`${named[1]}-${named[2]}-${year}`, 'd-MMM-yyyy', new Date())
  }

  return date && isValid(date) ? format(date, ISO_DATE) : ''
}
