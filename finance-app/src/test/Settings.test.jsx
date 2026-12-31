import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import Settings from '../pages/Settings'

const updatePreferences = vi.fn()
const preferences = { currency: 'INR', date_format: 'D MMM YYYY', default_payment_method: 'cash', budget_alerts: true, budget_threshold: 77, auto_logout_minutes: 30, reduce_animations: false }

vi.mock('../context/LanguageContext', () => ({ useLanguage: () => ({ t: (key, values = []) => key.replace(/\{(\d)\}/g, (_, i) => values[i]), language: 'en', setLanguage: vi.fn() }) }))
vi.mock('../context/ThemeContext', () => ({ useTheme: () => ({ theme: 'dark', changeTheme: vi.fn() }) }))
vi.mock('../context/PreferencesContext', () => ({ usePreferences: () => ({ preferences, updatePreferences, refreshPreferences: vi.fn(), loading: false }) }))
vi.mock('../components/Toast', () => ({ useToast: () => ({ showToast: vi.fn() }) }))
vi.mock('../components/TwoFactorSetup', () => ({ default: () => null }))
vi.mock('../components/settings/CategoryList', () => ({ default: () => null }))
vi.mock('../components/settings/DeleteAccount', () => ({ default: () => null }))
vi.mock('../services/api', () => ({ default: { get: vi.fn(() => Promise.resolve({ data: {} })), post: vi.fn() } }))

describe('Settings', () => {
  beforeEach(() => {
    updatePreferences.mockClear()
    render(<MemoryRouter><Settings /></MemoryRouter>)
  })

  it('finds a setting by its name or by another word for it', () => {
    const search = (text) => fireEvent.change(screen.getByRole('searchbox'), { target: { value: text } })
    search('rupee')
    expect(screen.getAllByRole('combobox').map(select => select.id)).toEqual(['currency'])
    search('password')
    expect(screen.getByRole('button', { name: /Change Password/ })).toBeInTheDocument()
    expect(screen.queryByRole('combobox')).toBeNull()
    search('zzz')
    expect(screen.getByRole('status')).toHaveTextContent('No setting matches "zzz"')
  })

  it('saves each change by itself, numbers as numbers', () => {
    fireEvent.change(screen.getByLabelText('Log out when not used for'), { target: { value: '0' } })
    expect(updatePreferences).toHaveBeenLastCalledWith({ auto_logout_minutes: 0 }, expect.anything())
    fireEvent.click(screen.getByRole('switch', { name: 'Reduce Animations' }))
    expect(updatePreferences).toHaveBeenLastCalledWith({ reduce_animations: true }, expect.anything())
  })

  it('shows values saved by earlier versions', () => {
    expect(screen.getByLabelText('Default Payment Method')).toHaveValue('Cash')
    expect(screen.getByLabelText('Warn me when this much of a budget is used')).toHaveValue('77')
  })
})
