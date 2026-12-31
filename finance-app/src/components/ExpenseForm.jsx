import { useEffect, useRef } from 'react'
import { format, subDays } from 'date-fns'
import AccountSelect from './AccountSelect'
import ShareSelect from './ShareSelect'
import { useLanguage } from '../context/LanguageContext'
import { usePreferences } from '../context/PreferencesContext'
import { useAccounts } from '../hooks/useApi'
import { useCurrency } from '../hooks/useCurrency'
import { categoryIcon } from '../lib/categories'

const PAYMENT_METHODS = ['Cash', 'Credit Card', 'Debit Card', 'UPI', 'Net Banking', 'Other']
const DAY = 'yyyy-MM-dd'

/** Settings used to save "cash" */
export const paymentMethod = (name) => PAYMENT_METHODS.find(method => method.toLowerCase() === String(name || '').toLowerCase()) || 'Cash'

/**
 * Amount, category, note and day first; the rest is folded under "More details".
 * `onCancel` adds a cancel button on computers: phones have the cross at the top. `values` are the fields and `onChange` gets the changed ones. `extra` are fields at the end of "More details".
 */
const ExpenseForm = ({ values, onChange, onSubmit, categories, saving, saveLabel, afterAmount, afterNote, extra, openDetails = false, autoFocus = false, minAmount = '0.01', onCancel, actions }) => {
  const { t } = useLanguage()
  const { preferences } = usePreferences()
  const { symbol } = useCurrency()
  const { data: accounts = [] } = useAccounts()
  const amount = useRef(null)

  useEffect(() => {
    if (autoFocus) amount.current.focus({ preventScroll: true })
  }, [autoFocus])

  const handleChange = ({ target }) => onChange({ [target.name]: target.type === 'checkbox' ? target.checked : target.value })

  const days = [[format(new Date(), DAY), t('today')], [format(subDays(new Date(), 1), DAY), t('Yesterday')]]
  const account = accounts.find(a => a.id === Number(values.account_id))

  return (
    <form className="expense-form" onSubmit={onSubmit}>
      <div className="expense-amount">
        <label htmlFor="expense-amount">{t('amount')}</label>
        <div>
          <span aria-hidden="true">{symbol}</span>
          <input
            ref={amount} id="expense-amount" name="amount" type="number" inputMode="decimal" min={minAmount} step="0.01"
            value={values.amount} onChange={handleChange} required placeholder="0" enterKeyHint="next" autoComplete="off"
          />
        </div>
      </div>
      {afterAmount}

      <fieldset className="category-picker">
        <legend>{t('category')}</legend>
        <div>
          {categories.map(({ value, label }) => (
            <label key={value}>
              <input type="radio" name="category" value={value} checked={values.category === value} onChange={handleChange} required />
              <i className={`fas ${categoryIcon(value)}`} aria-hidden="true"></i>
              <span>{label}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="form-group">
        <label htmlFor="expense-note">{t('note')}{preferences?.require_notes && <span className="bad"> *</span>}</label>
        <input
          id="expense-note" name="note" type="text" value={values.note || ''} onChange={handleChange} enterKeyHint="done"
          required={preferences?.require_notes} placeholder={t('add_note_placeholder')}
        />
        {afterNote}
      </div>

      <div className="form-group">
        <label htmlFor="expense-date">{t('date')}</label>
        <div className="day-picker">
          {days.map(([day, label]) => (
            <button key={day} type="button" className="btn-quiet" aria-pressed={values.date === day} onClick={() => onChange({ date: day })}>{label}</button>
          ))}
          <input id="expense-date" name="date" type="date" value={values.date || ''} onChange={handleChange} required />
        </div>
      </div>

      <details className="expense-details" open={openDetails || undefined}>
        <summary>
          <span>{t('More details')}</span>
          <small>{[t(paymentMethod(values.payment_method)), account?.name].filter(Boolean).join(', ')}</small>
        </summary>
        <div className="form-columns">
          <div className="form-group">
            <label htmlFor="expense-payment_method">{t('payment_method')}</label>
            <select id="expense-payment_method" name="payment_method" value={paymentMethod(values.payment_method)} onChange={handleChange}>
              {PAYMENT_METHODS.map(method => <option key={method} value={method}>{t(method)}</option>)}
            </select>
          </div>
          <AccountSelect value={values.account_id} onChange={handleChange} />
        </div>
        <ShareSelect value={values.workspace_id || ''} onChange={handleChange} />
        {extra}
        <div className="expense-ticks">
          <label className="form-check"><input type="checkbox" name="is_essential" checked={Boolean(values.is_essential)} onChange={handleChange} /> {t('essential_expense')}</label>
          <label className="form-check"><input type="checkbox" name="is_tax_deductible" checked={Boolean(values.is_tax_deductible)} onChange={handleChange} /> {t('Tax Deductible')}</label>
        </div>
      </details>

      <div className="save-bar">
        <button type="submit" className="dash-primary-btn" disabled={saving}>{saving ? t('Saving...') : saveLabel}</button>
        {onCancel && <button type="button" className="dash-secondary-btn cancel" onClick={onCancel}>{t('cancel')}</button>}
        {actions}
      </div>
    </form>
  )
}

export default ExpenseForm
