import { createContext, useState, useContext, useEffect, useCallback, useRef, useMemo } from 'react'
import { useAuth } from './AuthContext'
import api from '../services/api'

const ExchangeRateContext = createContext(null)

const CACHE_KEY = 'exchange_rates_cache';
const CACHE_TTL = 3600 * 1000; // 1 hour

const getCachedRates = () => {
    try {
        const cached = sessionStorage.getItem(CACHE_KEY);
        if (cached) {
            const parsed = JSON.parse(cached);
            if (Date.now() - parsed.timestamp < CACHE_TTL) {
                return parsed.rates;
            }
        }
    } catch (e) {
        console.warn('Failed to parse exchange rates cache', e);
    }
    return {};
};

const pendingRequests = new Map();

export const ExchangeRateProvider = ({ children }) => {
    const { isAuthenticated } = useAuth()
    const [rates, setRates] = useState(getCachedRates)
    const [lastUpdated, setLastUpdated] = useState(null)
    const [loading, setLoading] = useState(false)

    // Stability fix: use a ref for rates so getRate/convert never change
    const ratesRef = useRef(rates)

    // Keep ref in sync with state
    useEffect(() => {
        ratesRef.current = rates
        if (Object.keys(rates).length > 0) {
            sessionStorage.setItem(CACHE_KEY, JSON.stringify({
                rates,
                timestamp: Date.now()
            }));
        }
    }, [rates]);

    /**
     * Get exchange rate from base to target currency
     * Stable function - never changes
     */
    const getRate = useCallback(async (from, to) => {
        if (from === to) return 1

        const cacheKey = `${from}_${to}`

        // Check ref for current value
        if (ratesRef.current[cacheKey]) {
            return ratesRef.current[cacheKey]
        }

        // Check if there's already a pending request
        if (pendingRequests.has(cacheKey)) {
            return pendingRequests.get(cacheKey)
        }

        // Fetch rate from API
        const fetchPromise = (async () => {
            try {
                const response = await api.get(`/api/exchange-rates/${from}/${to}`)
                const rate = response.data.rate

                // Update state for UI
                setRates(prev => ({ ...prev, [cacheKey]: rate }))

                return rate
            } catch (error) {
                console.error(`❌ Failed to fetch exchange rate ${from} → ${to}:`, error)
                return 1
            } finally {
                pendingRequests.delete(cacheKey)
            }
        })()

        pendingRequests.set(cacheKey, fetchPromise)
        return fetchPromise
    }, []) // NO DEPENDENCIES = STABLE

    /**
     * Convert amount from one currency to another
     * Stable function - never changes
     */
    const convert = useCallback(async (amount, from, to) => {
        if (!amount || isNaN(amount)) return 0
        if (from === to) return amount

        const rate = await getRate(from, to)
        return amount * rate
    }, [getRate]) // Stable because getRate is stable

    /**
     * Fetch all rates for a base currency and cache them
     */
    const fetchAllRates = useCallback(async (baseCurrency) => {
        if (!baseCurrency) return

        setLoading(true)
        try {
            const response = await api.get(`/api/exchange-rates/${baseCurrency}`)
            const fetchedRates = response.data.rates

            const newRates = {}
            Object.keys(fetchedRates).forEach(targetCurrency => {
                const cacheKey = `${baseCurrency}_${targetCurrency}`
                newRates[cacheKey] = fetchedRates[targetCurrency]
            })

            setRates(prev => ({ ...prev, ...newRates }))

            setLastUpdated(new Date())
        } catch (error) {
            console.error('Failed to fetch exchange rates:', error)
        } finally {
            setLoading(false)
        }
    }, [])

    /**
     * Force refresh rates from API
     */
    const refreshRates = useCallback(async (baseCurrency) => {
        if (!baseCurrency) return

        setLoading(true)
        try {
            await api.post('/api/exchange-rates/refresh', { base_currency: baseCurrency })

            setRates(prev => {
                const newRates = { ...prev }
                Object.keys(newRates).forEach(key => {
                    if (key.startsWith(`${baseCurrency}_`)) {
                        delete newRates[key]
                    }
                })
                return newRates
            })

            await fetchAllRates(baseCurrency)
        } catch (error) {
            console.error('Failed to refresh exchange rates:', error)
        } finally {
            setLoading(false)
        }
    }, [fetchAllRates])

    const value = useMemo(() => ({
        rates,
        lastUpdated,
        loading,
        getRate,
        convert,
        fetchAllRates,
        refreshRates
    }), [rates, lastUpdated, loading, getRate, convert, fetchAllRates, refreshRates])

    return (
        <ExchangeRateContext.Provider value={value}>
            {children}
        </ExchangeRateContext.Provider>
    )
}

export const useExchangeRates = () => {
    const context = useContext(ExchangeRateContext)
    if (!context) {
        throw new Error('useExchangeRates must be used within an ExchangeRateProvider')
    }
    return context
}

export default ExchangeRateContext
