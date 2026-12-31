import { describe, expect, it } from 'vitest'
import { isMonthFirst, statementDateToISO, todayISO } from '../lib/dates'

describe('statement dates', () => {
  it.each([
    ['25/12/2025', false, '2025-12-25'],
    ['12/25/2025', true, '2025-12-25'],
    ['03/04/2026', false, '2026-04-03'],
    ['03/04/2026', true, '2026-03-04'],
    ['5-1-26', false, '2026-01-05'],
    ['05.01.2026', false, '2026-01-05'],
    ['2026-01-05', true, '2026-01-05'],
    ['2026-01-05T10:20:00Z', false, '2026-01-05'],
    ['05/01/2026 10:20', false, '2026-01-05'],
    ['05-Jan-2026', false, '2026-01-05'],
    ['5 January 2026', false, '2026-01-05'],
    ['05-SEP-26', false, '2026-09-05'],
  ])('reads %s (month first: %s)', (value, monthFirst, expected) => {
    expect(statementDateToISO(value, monthFirst)).toBe(expected)
  })

  it.each(['12/25/2025', '31/02/2026', 'Opening balance', '', undefined])('leaves %s empty', (value) => {
    expect(statementDateToISO(value)).toBe('')
  })

  it('detects month-first columns', () => {
    expect(isMonthFirst(['03/04/2026', '12/25/2025'])).toBe(true)
    expect(isMonthFirst(['03/04/2026', '25/12/2025'])).toBe(false)
    expect(isMonthFirst(['03/04/2026'])).toBe(false)
  })

  it('formats today as YYYY-MM-DD', () => {
    expect(todayISO()).toMatch(/^\d{4}-\d{2}-\d{2}$/)
  })
})
