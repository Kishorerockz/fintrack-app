// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { renderHook } from '@testing-library/react'
import { useCurrency } from '../hooks/useCurrency'

let currency
let numberFormat
let rates

vi.mock('../context/PreferencesContext', () => ({ usePreferences: () => ({ preferences: { currency, number_format: numberFormat } }) }))
vi.mock('../context/ExchangeRateContext', () => ({
  useExchangeRates: () => ({ rates, convert: vi.fn(), getRate: vi.fn(), fetchAllRates: vi.fn() })
}))

const setup = (newCurrency, newRates = {}) => {
  currency = newCurrency
  rates = newRates
  return renderHook(() => useCurrency()).result.current
}

describe('useCurrency', () => {
  it('leaves rupee amounts alone', () => {
    const { formatCurrency, toInput, toBase } = setup('INR')
    expect(formatCurrency(1500)).toBe('₹1,500.00')
    expect(toInput(1500.555)).toBe(1500.555)
    expect(toBase('1500.55')).toBe('1500.55')
  })

  it('uses the number format from Settings', () => {
    numberFormat = '1.000,00'
    expect(setup('INR').formatCurrency(1500)).toBe('₹1.500,00')
    numberFormat = undefined
  })

  it('converts what is shown and what is typed', () => {
    const { formatCurrency, toInput, toBase } = setup('USD', { INR_USD: 0.0125 })
    expect(formatCurrency(1500)).toBe('$18.75')
    expect(formatCurrency(null)).toBe('$0.00')
    expect(toInput(1500)).toBe(18.75)
    expect(toBase('10')).toBe(800)
  })

  it('does not change a stored amount when the field is left as it was', () => {
    const { toInput, toBase } = setup('USD', { INR_USD: 0.012 })
    expect(toInput(77)).toBe(0.92)
    expect(toBase('0.92', 77)).toBe(77)
    expect(toBase('0.93', 77)).toBe(77.5)
  })

  it('shows rupees and refuses to save until the rate is known', () => {
    const { formatCurrency, toBase } = setup('USD')
    expect(formatCurrency(1500)).toBe('₹1,500.00')
    expect(() => toBase('10')).toThrow('Exchange rate')
  })
})
