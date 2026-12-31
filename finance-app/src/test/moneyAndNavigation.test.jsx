import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import AddExpense from '../pages/AddExpense'
import EditExpense from '../pages/EditExpense'
import { panelIsOpen, useBackToClose } from '../hooks/useBackToClose'
import { useFormattedNumber } from '../hooks/useFormattedNumber'
import { usePageTitle } from '../hooks/usePageTitle'
import { budgetDays, healthScore, savingsRate } from '../lib/healthScore'
import api from '../services/api'

const preferences = { currency: 'INR' }
const toast = vi.fn()
vi.mock('../services/api', () => ({ default: { get: vi.fn(), post: vi.fn(), put: vi.fn() } }))
const user = { id: 1, username: 'anna' }
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ user }) }))
vi.mock('../components/Toast', () => ({ useToast: () => ({ showToast: toast }) }))
vi.mock('../context/LanguageContext', () => ({ useLanguage: () => ({ language: 'en', t: (key) => key }) }))
vi.mock('../context/PreferencesContext', () => ({ usePreferences: () => ({ preferences }) }))
vi.mock('../context/ExchangeRateContext', () => ({ useExchangeRates: () => ({ rates: {}, convert: vi.fn(), getRate: vi.fn(), fetchAllRates: vi.fn() }) }))

const ANSWERS = {
  '/api/workspaces': { success: true, workspaces: [{ id: 1, name: 'Trip', role: 'owner' }] },
  '/api/workspaces/1/members': { success: true, members: [{ id: 2, user_id: 2, username: 'benn', role: 'member', status: 'accepted' }] }
}
beforeEach(() => {
  toast.mockClear()
  sessionStorage.clear()
  api.get.mockImplementation(async (url) => ({ data: ANSWERS[url] || { success: true, categories: [], custom: [], standard: [], templates: [], accounts: [] } }))
  api.post.mockResolvedValue({ data: { success: true, id: 7 } })
})

const open = (path, page) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}>
      <Routes><Route path="/add_expense" element={page} /><Route path="/edit_expense/:id" element={page} /><Route path="*" element="elsewhere" /></Routes>
    </MemoryRouter>
  </QueryClientProvider>
)

describe('adding an expense', () => {
  const amount = () => screen.findByRole('spinbutton', { name: /amount/i })

  it('keeps what was typed until it is saved or cleared', async () => {
    const first = open('/add_expense', <AddExpense />)
    expect(screen.queryByText('Start over')).toBeNull()
    fireEvent.change(await amount(), { target: { value: '450' } })
    first.unmount()

    open('/add_expense', <AddExpense />)
    expect(await amount()).toHaveValue(450)
    fireEvent.click(screen.getByText('Start over'))
    expect(await amount()).toHaveValue(null)
    expect(sessionStorage.getItem('expense-draft')).toBeNull()
  })

  it('asks for a category instead of choosing Other', async () => {
    const { container } = open('/add_expense', <AddExpense />)
    fireEvent.change(await amount(), { target: { value: '450' } })
    expect(screen.queryAllByRole('radio', { checked: true })).toEqual([])
    fireEvent.submit(container.querySelector('form'))
    expect(toast).toHaveBeenCalledWith('Choose a category', 'error')
    expect(api.post).not.toHaveBeenCalled()
  })
})

describe('editing an expense', () => {
  it.each([[404, 'This expense no longer exists'], [500, 'Could not load this expense']])('says what is wrong after a %i', async (status, title) => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    api.get.mockImplementation(async (url) => {
      if (url.startsWith('/api/expenses/')) throw Object.assign(new Error('x'), { response: { status } })
      return { data: { categories: { standard: [], custom: [] } } }
    })
    open('/edit_expense/9', <EditExpense />)
    expect(await screen.findByText(title)).toBeInTheDocument()
  })
})

describe('the back button', () => {
  it('closes an open panel and takes its step out of the history', async () => {
    const onClose = vi.fn()
    const before = window.history.length
    const { rerender } = renderHook(({ isOpen }) => useBackToClose(isOpen, onClose), { initialProps: { isOpen: true } })
    expect(panelIsOpen()).toBe(true)
    expect(window.history.length).toBe(before + 1)
    window.history.back()
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1))
    expect(panelIsOpen()).toBe(false)

    rerender({ isOpen: false })
    rerender({ isOpen: true })
    expect(panelIsOpen()).toBe(true)
    rerender({ isOpen: false }) // Closed with the cross
    await waitFor(() => expect(panelIsOpen()).toBe(false))
  })
})

describe('page titles', () => {
  it('name the page and its address', () => {
    renderHook(() => usePageTitle('Budgets'))
    expect(document.title).toBe('Budgets | FinTrack')
    renderHook(() => usePageTitle(null))
    expect(document.title).toBe('FinTrack - Personal Finance Tracker')
    expect(document.querySelectorAll('link[rel="canonical"]')).toHaveLength(1)
  })
})

describe('number style', () => {
  afterEach(() => { Object.assign(preferences, { currency: 'INR', number_format: undefined }) })
  const show = (settings, amount) => {
    Object.assign(preferences, settings)
    return renderHook(() => useFormattedNumber()).result.current.formatNumber(amount)
  }

  it.each([
    [{}, 1234567.5, '12,34,567.50'], [{}, 99999, '99,999.00'], [{}, 100000, '1,00,000.00'], [{}, 999, '999.00'], [{}, 123456789, '12,34,56,789.00'],
    [{ currency: 'USD' }, 1234567.5, '1,234,567.50'], [{ number_format: '1,000.00' }, 1234567.5, '1,234,567.50'],
    [{ number_format: '1 000.00' }, 1234567.5, '1 234 567.50'], [{ number_format: '1000.00' }, 1234567.5, '1234567.50']
  ])('%o shows %d as %s', (settings, amount, text) => expect(show(settings, amount)).toBe(text))
})

describe('the figures in Statistics', () => {
  const person = { budget: 10000, spent: 5000, income: 20000, monthlySpending: 5000, savings: 20000, debt: 0, avgDaily: 300, highest: 500 }

  it('measure savings and debts against what someone earns and spends', () => {
    expect(healthScore(person).score).toBe(100)
    const richer = { ...person, budget: 1e6, spent: 5e5, income: 2e6, monthlySpending: 5e5 }
    expect(healthScore(richer).score).toBeLessThan(100) // The same savings last a few days
    expect(healthScore({ ...person, debt: 40000 }).score).toBeGreaterThan(healthScore({ ...person, debt: 400000 }).score)
    const nobody = healthScore({ budget: 0, spent: 0, income: 0, monthlySpending: 0, savings: 0, debt: 0, avgDaily: 0, highest: 0 })
    expect(nobody.score).toBe(nobody.factors.reduce((sum, factor) => sum + factor.score, 0))
  })

  it('use this month\'s income and the usual spending', () => {
    expect(savingsRate(10000, 2500)).toBe(75)
    expect(savingsRate(0, 2500)).toBeNull()
    expect(budgetDays(10000, 1000, 1000)).toBe(9)
    expect(budgetDays(1000, 5000, 100)).toBe(0)
    expect(budgetDays(0, 100, 100)).toBeNull()
  })
})
