import { useLanguage } from '../context/LanguageContext'
import { useAccounts } from '../hooks/useApi'

/** The account money leaves. Its balance follows the expense. Hidden for users without any account. */
const AccountSelect = ({ value, onChange, label = 'paid_from' }) => {
    const { t } = useLanguage()
    const { data: accounts = [] } = useAccounts()
    const selected = accounts.find(a => a.id === Number(value))

    if (accounts.length === 0) return null

    return (
        <div className="form-group">
            <label htmlFor="paid-from">{t(label)}</label>
            <select id="paid-from" name="account_id" value={selected ? selected.id : ''} onChange={onChange}>
                <option value="">{t('no_account')}</option>
                {accounts.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
        </div>
    )
}

export default AccountSelect
