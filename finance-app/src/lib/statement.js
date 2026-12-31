import { isMonthFirst, statementDateToISO } from './dates'

/**
 * Finds the table in a bank statement. Banks put the name, address and account number above
 * it, so the headings are the first row with a date column, not always the first row.
 */
export const readStatement = (lines) => {
  const cells = lines.map(line => line.map(cell => String(cell ?? '').trim()))
  const found = cells.findIndex(line => line.filter(Boolean).length >= 3 && line.some(cell => /\bdate\b/i.test(cell) && cell.length < 30))
  const start = Math.max(found, 0)
  const headers = (cells[start] || []).map((name, index, all) => {
    const label = name || `Column ${index + 1}`
    return all.indexOf(name) === index || !name ? label : `${label} (${index + 1})`
  })
  const rows = cells.slice(start + 1)
    .filter(line => line.some(Boolean))
    .map(line => Object.fromEntries(headers.map((header, index) => [header, line[index] || ''])))
  return { headers, rows }
}

/** The columns most banks use, so that people only have to check them */
export const guessColumns = (headers) => {
  const find = (...patterns) => patterns.map(pattern => headers.find(header => pattern.test(header))).find(Boolean) || ''
  return {
    date: find(/^(txn|transaction|tran|posting)?\s*date/i, /\bdate\b/i),
    description: find(/narration|description|particulars|details|remarks|merchant/i),
    amount: find(/withdrawal/i, /^debit(?!\s*\/)/i, /amount/i),
    type: find(/^(type|dr\s*\/\s*cr|cr\s*\/\s*dr|debit\s*\/\s*credit|transaction type)/i),
  }
}

/** "₹1,250.00", "Rs.500", "(300)", "-45" and "1,000.00 Cr" to a number. Money going out is negative if the text says so. */
export const parseStatementAmount = (text) => {
  const value = String(text || '')
  const digits = value.match(/\d[\d,]*(\.\d+)?/) // Not the dot of "Rs."
  if (!digits) return { amount: 0, direction: '' }
  const amount = parseFloat(digits[0].replace(/,/g, ''))
  const isNegative = value.slice(0, digits.index).includes('-') || /^\s*\(.*\)\s*$/.test(value)
  const direction = isNegative || /\bdr\b|debit/i.test(value) ? 'out' : /\bcr\b|credit/i.test(value) ? 'in' : ''
  return { amount, direction }
}

/** The money that went out. Deposits are left out as far as the file tells them apart. */
export const statementToExpenses = (rows, columns) => {
  const monthFirst = isMonthFirst(rows.map(row => row[columns.date]))
  const parsed = rows.map(row => {
    const { amount, direction } = parseStatementAmount(row[columns.amount])
    const type = columns.type ? row[columns.type] : ''
    return {
      date: statementDateToISO(row[columns.date], monthFirst),
      note: row[columns.description] || 'Bank Transaction',
      amount,
      direction: /^\s*(cr|credit|deposit)/i.test(type) ? 'in' : /^\s*(dr|debit|withdraw)/i.test(type) ? 'out' : direction,
    }
  })
  // When some amounts are marked as going out, the unmarked ones came in
  const marksSpending = parsed.some(row => row.direction === 'out')
  return parsed
    .filter(row => row.amount > 0 && (marksSpending ? row.direction === 'out' : row.direction !== 'in'))
    .map(({ direction, ...expense }) => expense)
}

const key = (date, amount, note) => [String(date).slice(0, 10), Number(amount).toFixed(2), String(note || '').trim().toLowerCase()].join('|')

/** Marks what is already saved, so that importing a file twice does not count it twice */
export const markAlreadySaved = (expenses, saved, toBase) => {
  const left = new Map()
  saved.forEach(item => {
    const k = key(item.date, item.amount, item.note)
    left.set(k, (left.get(k) || 0) + 1)
  })
  return expenses.map(expense => {
    const k = key(expense.date, toBase(expense.amount), expense.note)
    const isSaved = left.get(k) > 0
    if (isSaved) left.set(k, left.get(k) - 1)
    return { ...expense, isSaved }
  })
}
