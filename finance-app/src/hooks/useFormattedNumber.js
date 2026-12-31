import { useCallback, useMemo } from 'react'
import { usePreferences } from '../context/PreferencesContext'

const INDIAN = '12,34,567.00'

/**
 * Hook for formatting numbers according to user's number format preference
 * 'auto' follows the currency: rupees are grouped as 12,34,567.00
 */
export const useFormattedNumber = () => {
    const { preferences } = usePreferences()
    const chosen = preferences?.number_format || 'auto'
    const numberFormat = chosen !== 'auto' ? chosen : (preferences?.currency || 'INR') === 'INR' ? INDIAN : '1,000.00'
    const isIndian = numberFormat === INDIAN

    // Parse separators from format preference
    const { thousandSeparator, decimalSeparator } = useMemo(() => {
        const formatMap = {
            [INDIAN]: { thousand: ',', decimal: '.' },
            '1,000.00': { thousand: ',', decimal: '.' },
            '1.000,00': { thousand: '.', decimal: ',' },
            '1 000.00': { thousand: ' ', decimal: '.' },
            '1000.00': { thousand: '', decimal: '.' }
        }
        const separators = formatMap[numberFormat] || formatMap['1,000.00']
        return {
            thousandSeparator: separators.thousand,
            decimalSeparator: separators.decimal
        }
    }, [numberFormat])

    /**
     * Format number with thousand separators and decimal places
     * @param {number} value - Number to format
     * @param {number} decimals - Number of decimal places (default: 2)
     * @param {object} options - Additional options
     * @returns {string} Formatted number string
     */
    const formatNumber = useCallback((value, decimals = 2, options = {}) => {
        if (value === null || value === undefined || isNaN(value)) {
            return options.fallback || '0'
        }

        try {
            const num = Number(value)

            // Handle special cases
            if (!isFinite(num)) return options.fallback || '0'

            // Split into integer and decimal parts
            const fixed = num.toFixed(decimals)
            const [integerPart, decimalPart] = fixed.split('.')

            // Add thousand separators
            const formattedInteger = integerPart.replace(isIndian ? /\B(?=(\d{2})*\d{3}$)/g : /\B(?=(\d{3})+$)/g, thousandSeparator)

            // Combine with decimal part if needed
            if (decimals > 0 && decimalPart) {
                return `${formattedInteger}${decimalSeparator}${decimalPart}`
            }

            return formattedInteger
        } catch (error) {
            console.error('Number formatting error:', error)
            return options.fallback || '0'
        }
    }, [thousandSeparator, decimalSeparator, isIndian])

    /**
     * Format as percentage
     * @param {number} value - Number to format as percentage (0-100)
     * @param {number} decimals - Decimal places (default: 1)
     * @returns {string} Formatted percentage string
     */
    const formatPercentage = (value, decimals = 1) => {
        if (value === null || value === undefined || isNaN(value)) {
            return '0%'
        }

        try {
            const formatted = formatNumber(value, decimals)
            return `${formatted}%`
        } catch (error) {
            console.error('Percentage formatting error:', error)
            return '0%'
        }
    }

    /**
     * Format number in compact form (1.2K, 3.5M, 1.2B)
     * @param {number} value - Number to format
     * @param {number} decimals - Decimal places (default: 1)
     * @returns {string} Compact formatted number
     */
    const formatCompactNumber = (value, decimals = 1) => {
        if (value === null || value === undefined || isNaN(value)) {
            return '0'
        }

        try {
            const num = Math.abs(Number(value))
            const sign = value < 0 ? '-' : ''

            if (num >= 1e9) {
                return sign + formatNumber(num / 1e9, decimals) + 'B'
            }
            if (num >= 1e6) {
                return sign + formatNumber(num / 1e6, decimals) + 'M'
            }
            if (num >= 1e3) {
                return sign + formatNumber(num / 1e3, decimals) + 'K'
            }

            return sign + formatNumber(num, decimals)
        } catch (error) {
            console.error('Compact number formatting error:', error)
            return '0'
        }
    }

    /**
     * Parse formatted number string back to number
     * @param {string} formattedValue - Formatted number string
     * @returns {number} Parsed number
     */
    const parseNumber = (formattedValue) => {
        if (!formattedValue) return 0

        try {
            // Remove thousand separators and replace decimal separator with '.'
            const normalized = formattedValue
                .replace(new RegExp(`\\${thousandSeparator}`, 'g'), '')
                .replace(decimalSeparator, '.')
                .replace(/[^\d.-]/g, '') // Remove any non-numeric characters except - and .

            const parsed = parseFloat(normalized)
            return isNaN(parsed) ? 0 : parsed
        } catch (error) {
            console.error('Number parsing error:', error)
            return 0
        }
    }

    /**
     * Format integer (no decimals)
     * @param {number} value - Number to format
     * @returns {string} Formatted integer string
     */
    const formatInteger = (value) => {
        return formatNumber(value, 0)
    }

    return {
        formatNumber,
        formatPercentage,
        formatCompactNumber,
        formatInteger,
        parseNumber,
        thousandSeparator,
        decimalSeparator
    }
}

export default useFormattedNumber
