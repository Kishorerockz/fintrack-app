import { useLanguage } from '../context/LanguageContext'
import { useWorkspaces } from '../hooks/useApi'

/** Lets the user share an expense with one of their workspaces. Hidden for users without any. */
const ShareSelect = ({ value, onChange }) => {
    const { t } = useLanguage()
    const { data: workspaces = [] } = useWorkspaces()
    const selected = workspaces.find(w => w.id === Number(value))

    if (workspaces.length === 0) return null

    return (
        <div className="form-group">
            <label htmlFor="expense-workspace">{t('share_with')}</label>
            <select id="expense-workspace" name="workspace_id" value={selected ? selected.id : ''} onChange={onChange}>
                <option value="">{t('only_me')}</option>
                {workspaces.map(w => <option key={w.id} value={w.id}>{w.name}</option>)}
            </select>
            {selected && (
                <small style={{ color: 'var(--muted-foreground)' }}>
                    {t('Everyone in {0} will see this expense, including its note.', [selected.name])}
                </small>
            )}
        </div>
    )
}

export default ShareSelect
