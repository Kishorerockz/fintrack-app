import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { renderHook } from '@testing-library/react'

const state = vi.hoisted(() => ({ alerts: [], isPrivate: false }))
vi.mock('../hooks/useApi', () => ({ useAlerts: () => ({ data: { alerts: state.alerts } }) }))
vi.mock('../context/LanguageContext', () => ({ useLanguage: () => ({ language: 'en', t: text => text }) }))
vi.mock('../context/PreferencesContext', () => ({ usePreferences: () => ({ preferences: { private_mode: state.isPrivate } }) }))

const { useBrowserNotifications } = await import('../hooks/useBrowserNotifications')

const shown = vi.fn()
class FakeNotification {
  static permission = 'granted'
  constructor(title, options) { shown(title, options.body, options.data.url) }
}

beforeEach(() => {
  localStorage.clear()
  state.isPrivate = false
  shown.mockClear()
  FakeNotification.permission = 'granted'
  vi.stubGlobal('Notification', FakeNotification)
  state.alerts = [
    { id: 'recurring-1-2026-01-01-late', title: 'Bill Overdue', message: 'Rent', notify: true, action_url: '/subscriptions', action_label: 'View bills' },
    { id: 'left-1', title: 'Money Left Over', message: 'Save', priority: 'low', type: 'info' }
  ]
})
afterEach(() => vi.unstubAllGlobals())

it('shows an important alert once and opens its page', async () => {
  renderHook(() => useBrowserNotifications())
  await vi.waitFor(() => expect(shown).toHaveBeenCalledWith('Bill Overdue', 'Rent', '/subscriptions'))
  renderHook(() => useBrowserNotifications())
  await new Promise(done => setTimeout(done, 20))
  expect(shown).toHaveBeenCalledTimes(1)
})

it('stays quiet without permission, or after the alert was read', async () => {
  FakeNotification.permission = 'default'
  renderHook(() => useBrowserNotifications())
  FakeNotification.permission = 'granted'
  state.alerts[0].read = true
  renderHook(() => useBrowserNotifications())
  await new Promise(done => setTimeout(done, 20))
  expect(shown).not.toHaveBeenCalled()
})

it('leaves the amounts out in Private Mode', async () => {
  state.isPrivate = true
  renderHook(() => useBrowserNotifications())
  await vi.waitFor(() => expect(shown).toHaveBeenCalledWith('Bill Overdue', '', '/subscriptions'))
})

it('leaves them to the server on a connected device', async () => {
  localStorage.setItem('push-device', 'https://fcm.googleapis.com/x')
  vi.stubGlobal('navigator', { ...navigator, serviceWorker: undefined })
  renderHook(() => useBrowserNotifications())
  await new Promise(done => setTimeout(done, 20))
  expect(shown).not.toHaveBeenCalled()
})
