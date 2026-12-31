import { useLanguage } from '../context/LanguageContext'

/**
 * One line in a list: what it is, how much, and what can be done with it.
 * `label` names the row for screen readers when the title isn't plain text, `icon` is a Font Awesome name, `children` go under the text (a progress bar, for example).
 */
const RecordRow = ({ icon, title, label = title, detail, detailTone = '', amount, amountTone = '', amountDetail, action, onEdit, onDelete, children }) => {
    const { t } = useLanguage()
    return (
        <div className="record-row">
            {icon && <span className="list-row-icon" aria-hidden="true"><i className={`fas ${icon}`}></i></span>}
            <div className="record-text">
                <strong>{title}</strong>
                {detail && <span className={detailTone}>{detail}</span>}
                {children}
            </div>
            {amount && (
                <div className="list-row-end">
                    <strong className={`record-amount ${amountTone}`}>{amount}</strong>
                    {amountDetail && <small>{amountDetail}</small>}
                </div>
            )}
            {(action || onEdit || onDelete) && (
                <div className="record-actions">
                    {action}
                    {onEdit && (
                        <button className="icon-button" onClick={onEdit} title={t('edit')} aria-label={`${t('edit')} ${label}`}>
                            <i className="fas fa-pen"></i>
                        </button>
                    )}
                    {onDelete && (
                        <button className="icon-button" onClick={onDelete} title={t('delete')} aria-label={`${t('delete')} ${label}`}>
                            <i className="fas fa-trash"></i>
                        </button>
                    )}
                </div>
            )}
        </div>
    )
}

export default RecordRow
