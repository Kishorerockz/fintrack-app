import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import MobileBottomNav from '../components/MobileBottomNav'
import RecordForm from '../components/RecordForm'
import Sheet from '../components/Sheet'
import { openBook } from '../lib/openBook'
import { MORE, SECTIONS, findMainTab, pageMove } from '../navigation'

vi.mock('../context/LanguageContext', () => ({ useLanguage: () => ({ t: (key) => key }) }))

describe('the way around the app', () => {
  it('lights up the main tab a page belongs to', () => {
    expect(findMainTab('/dashboard').to).toBe('/dashboard')
    expect(findMainTab('/category-budgets').to).toBe('/budget')
    expect(findMainTab('/phone-payments').to).toBe('/transactions')
    expect(findMainTab('/shared-workspaces/5').to).toBe('/more')
    expect(findMainTab('/settings').to).toBe('/more')
  })

  it('reaches every page from the bottom menu, its tabs or More', () => {
    const more = MORE.flatMap(group => group.items.map(item => item.to))
    const missing = SECTIONS.filter(section => findMainTab(section.tabs[0].to).to === '/more')
      .flatMap(section => section.tabs.map(tab => tab.to)).filter(to => !more.includes(to))
    expect(missing).toEqual([])
  })

  it('moves pages in the direction of the menu', () => {
    expect(pageMove(null, '/dashboard')).toBe('none')
    expect(pageMove('/dashboard', '/budget')).toBe('next')
    expect(pageMove('/more', '/transactions')).toBe('back')
    expect(pageMove('/more', '/settings')).toBe('next')
    expect(pageMove('/settings', '/more')).toBe('back')
    expect(pageMove('/shared-workspaces', '/shared-workspaces/5')).toBe('next')
    expect(pageMove('/budget', '/add_expense')).toBe('up')
  })

  it('makes room for the save button on the expense form', () => {
    const { container, unmount } = render(<MemoryRouter initialEntries={['/add_expense']}><MobileBottomNav /></MemoryRouter>)
    expect(container).toBeEmptyDOMElement()
    unmount()
    render(<MemoryRouter initialEntries={['/savings']}><MobileBottomNav /></MemoryRouter>)
    expect(screen.getByRole('link', { current: 'page' })).toHaveTextContent('budget')
  })
})

describe('Sheet', () => {
  it('closes with the button, but keeps typed text when tapped next to it', async () => {
    const onClose = vi.fn()
    render(<RecordForm title="Add" fields={[{ name: 'name', label: 'Name', type: 'text' }]} initial={{ name: '' }} onSave={() => {}} onClose={onClose} />)
    const dialog = screen.getByRole('dialog', { name: 'Add' })
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Rent' } })
    fireEvent.mouseDown(dialog)
    await new Promise(done => setTimeout(done, 250))
    expect(onClose).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Close' }))
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1))
  })

  it('closes when tapped next to it', async () => {
    const onClose = vi.fn()
    render(<Sheet title="x" onClose={onClose}>text</Sheet>)
    fireEvent.mouseDown(screen.getByText('text')) // Inside
    fireEvent.mouseDown(screen.getByRole('dialog'))
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1))
  })

  it('stays open with a message when saving fails', async () => {
    const onClose = vi.fn()
    vi.spyOn(console, 'error').mockImplementation(() => {})
    render(<RecordForm title="Add" fields={[]} initial={{}} onSave={() => Promise.reject({ response: { data: { message: 'No' } } })} onClose={onClose} />)
    fireEvent.click(screen.getByRole('button', { name: 'save_label' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No')
    expect(onClose).not.toHaveBeenCalled()
  })
})

describe('the opening cover', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('is taken away once, and nothing happens without one', () => {
    openBook()
    document.body.insertAdjacentHTML('beforeend', '<div id="cover"></div>')
    openBook()
    act(() => vi.advanceTimersByTime(2000))
    expect(document.getElementById('cover')).toBeNull()
  })
})
