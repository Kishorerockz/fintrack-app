import { describe, expect, it } from 'vitest'
import { guessColumns, markAlreadySaved, parseStatementAmount, readStatement, statementToExpenses } from '../lib/statement'

const read = (lines) => {
  const { headers, rows } = readStatement(lines)
  return statementToExpenses(rows, guessColumns(headers))
}

describe('bank statements', () => {
  it('finds the table under the address and leaves out deposits', () => {
    const expenses = read([
      ['Account Name', 'A Person'],
      ['Statement from', '01/12/2026', 'to', '31/12/2026'],
      [],
      ['Date', 'Narration', 'Chq./Ref.No.', 'Value Dt', 'Withdrawal Amt.', 'Deposit Amt.', 'Closing Balance'],
      ['03/12/2026', 'UPI-GROCERIES', '1', '03/12/2026', '1,250.50', '', '8,749.50'],
      ['25/12/2026', 'SALARY', '2', '25/12/2026', '', '52,000.00', '60,749.50'],
    ])
    expect(expenses).toEqual([{ date: '2026-12-03', note: 'UPI-GROCERIES', amount: 1250.5 }])
  })

  it('takes only the negative amounts when a file has both', () => {
    const expenses = read([['Date', 'Description', 'Amount'], ['2026-12-01', 'Salary', '52000'], ['2026-12-02', 'Rent', '-12000']])
    expect(expenses.map(e => [e.note, e.amount])).toEqual([['Rent', 12000]])
  })

  it('takes every amount when nothing says which way the money went', () => {
    const expenses = read([['Date', 'Description', 'Amount'], ['2026-12-01', 'Tea', '20'], ['2026-12-02', 'Bus', '35']])
    expect(expenses).toHaveLength(2)
  })

  it('uses the debit or credit column', () => {
    const expenses = read([['Txn Date', 'Particulars', 'Amount', 'Dr/Cr'], ['01/12/2026', 'Refund', '400', 'CR'], ['02/12/2026', 'Credit card bill', '900', 'DR']])
    expect(expenses.map(e => e.note)).toEqual(['Credit card bill'])
  })

  it.each([['₹1,250.00', 1250, ''], ['Rs.500', 500, ''], ['(300)', 300, 'out'], ['-₹45', 45, 'out'], ['1,000.00 Cr', 1000, 'in'], ['75.5 DR', 75.5, 'out'], ['', 0, '']])(
    'reads %s', (text, amount, direction) => expect(parseStatementAmount(text)).toEqual({ amount, direction }))

  it('marks what is saved already, once for each saved expense', () => {
    const tea = { date: '2026-12-01', note: 'Tea', amount: 20 }
    const marked = markAlreadySaved([tea, tea, { ...tea, amount: 25 }], [{ date: '2026-12-01T00:00:00', note: 'tea', amount: '20.00' }], a => a)
    expect(marked.map(e => e.isSaved)).toEqual([true, false, false])
  })
})
