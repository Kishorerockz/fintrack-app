import { useLanguage } from '../context/LanguageContext'

/** Shown instead of an empty list: what will appear here and the button that starts it */
const EmptyState = ({ icon = 'fas fa-inbox', title, description, actionLabel, onAction }) => {
  const { t } = useLanguage()
  return (
  <div className="empty">
    <i className={icon} aria-hidden="true"></i>
    <h2>{t(title)}</h2>
    {description && <p>{t(description)}</p>}
    {actionLabel && onAction && (
      <button type="button" className="dash-primary-btn" onClick={onAction}>{t(actionLabel)}</button>
    )}
  </div>
  )
}

export default EmptyState
