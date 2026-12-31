import { usePreferences } from '../context/PreferencesContext'
import { useExchangeRates } from '../context/ExchangeRateContext'
import { useFormattedNumber } from './useFormattedNumber'
import { useEffect, useCallback, useMemo } from 'react'

// Currency symbol mapping
const CURRENCY_SYMBOLS = {
    'USD': '$',
    'EUR': '€',
    'GBP': '£',
    'INR': '₹',
    'JPY': '¥',
    'CNY': '¥',
    'AUD': 'A$',
    'CAD': 'C$'
}

/**
 * Custom hook to get currency symbol and formatting based on user preferences
 * Now includes real-time currency conversion using exchange rates
 */
export const useCurrency = () => {
    const { preferences } = usePreferences()
    const { formatNumber } = useFormattedNumber()
    const { convert, fetchAllRates, getRate, rates } = useExchangeRates()

    const baseCurrency = preferences?.base_currency || 'INR'
    const displayCurrency = preferences?.currency || 'USD'
    // Undefined until the rate has loaded. Until then amounts stay in the base currency, symbol included.
    const rate = baseCurrency === displayCurrency ? 1 : rates[`${baseCurrency}_${displayCurrency}`]
    const symbol = CURRENCY_SYMBOLS[rate ? displayCurrency : baseCurrency] || '$'

    // Fetch exchange rates when base or display currency changes
    useEffect(() => {
        if (baseCurrency && displayCurrency && baseCurrency !== displayCurrency) {
            fetchAllRates(baseCurrency)
        }
    }, [baseCurrency, displayCurrency, fetchAllRates])

    /** Convert a stored amount (base currency) to the currency the user sees */
    const fromBase = useCallback((amount) => (Number(amount) || 0) * (rate || 1), [rate])

    /** Format a stored amount (base currency) in the currency and number format the user chose */
    const formatCurrency = useCallback((amount, showSymbol = true) => {
        const value = fromBase(amount)
        const formatted = formatNumber(Math.abs(value))
        // The minus sign goes in front of the currency symbol: −$5.00
        return (value <= -0.005 ? '−' : '') + (showSymbol ? symbol : '') + formatted
    }, [formatNumber, fromBase, symbol])

    /** Stored amount as a form field value, in the currency the user sees */
    const toInput = useCallback((amount) => {
        if (amount === null || amount === undefined || amount === '') return ''
        return rate === 1 ? amount : Number(fromBase(amount).toFixed(2))
    }, [fromBase, rate])

    /**
     * Convert a typed amount back to the base currency before saving it.
     * Pass the stored amount as `original` when editing, so an unchanged field isn't altered by rounding.
     */
    const toBase = useCallback((value, original) => {
        if (value === '' || value === null || value === undefined || rate === 1) return value
        if (!rate) throw new Error('Exchange rate is not available')
        if (original !== undefined && original !== null && Number(value) === toInput(original)) return original
        return Number((Number(value) / rate).toFixed(2))
    }, [rate, toInput])

    return useMemo(() => ({
        currency: displayCurrency,
        baseCurrency,
        symbol,
        formatCurrency,
        fromBase,
        toInput,
        toBase,
        convert,
        getRate,
        rates
    }), [
        displayCurrency,
        baseCurrency,
        symbol,
        formatCurrency,
        fromBase,
        toInput,
        toBase,
        convert,
        getRate,
        rates
    ])
}

export default useCurrency
