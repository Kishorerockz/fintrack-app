import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import MonthHero from '../components/MonthHero'

const text = {
  left_to_spend: '{amount} left to spend this month', over_budget_by: '{amount} over budget', spent_this_month: '{amount} spent this month',
  spent_of_budget: '{spent} of {budget} spent', days_to_go: '{days} days to go', last_day: 'Last day', amount_a_day: 'about {amount} a day'
}
vi.mock('../context/LanguageContext', () => ({ useLanguage: () => ({ t: (key) => text[key] || key }) }))

const show = (props) => render(<MemoryRouter><MonthHero money={(n) => `₹${n}`} {...props} /></MemoryRouter>)

describe('MonthHero', () => {
  it('shows what is left and how much that is a day, counting today', () => {
    show({ budget: 3100, spent: 1100, today: new Date(2026, 11, 22) })
    expect(screen.getByRole('heading')).toHaveTextContent('₹2000 left to spend this month')
    expect(screen.getByText(/10 days to go/)).toHaveTextContent('about ₹200 a day')
    expect(screen.getByRole('img')).toHaveAccessibleName('₹1100 of ₹3100 spent')
  })

  it('has one mark for each day, and spreads what is left over the days to come', () => {
    const { container } = show({ budget: 3100, spent: 1100, daily: [100, 1000], today: new Date(2026, 11, 2) })
    const bars = [...container.querySelectorAll('.day > span')].map(bar => parseFloat(bar.style.height))
    expect(bars).toHaveLength(31)
    expect(bars[0]).toBe(25) // The even pace is 100 a day, and the strip is 4 times that high
    expect(bars[1]).toBe(100) // Cut off
    expect(bars[2]).toBeCloseTo(2000 / 30 / 4)
    expect(container.querySelectorAll('.day.ahead')).toHaveLength(29)
  })

  it('shows how far over budget the month is', () => {
    show({ budget: 1000, spent: 1250, today: new Date(2026, 11, 22) })
    expect(screen.getByRole('heading')).toHaveTextContent('₹250 over budget')
    expect(screen.queryByText(/a day/)).toBeNull()
  })

  it('shows the spending when there is no budget', () => {
    show({ budget: 0, spent: 40 })
    expect(screen.getByRole('heading')).toHaveTextContent('₹40 spent this month')
    expect(screen.getByRole('link')).toHaveAttribute('href', '/budget')
  })
})
