import { Link } from 'react-router-dom'
import { useLanguage } from '../context/LanguageContext'

export const StatRow = ({ children }) => <div className="stat-row">{children}</div>

/**
 * One figure with its label.
 * tone colours the value: 'good', 'bad' or none. `to` makes the card a link.
 */
export const StatCard = ({ label, value, icon, tone = '', hint, to }) => {
  const { t } = useLanguage()
  const content = (
    <>
      <span className="stat-tile-label">
        {icon && <i className={`fas ${icon}`} aria-hidden="true"></i>}
        {t(label)}
      </span>
      <strong className={`stat-tile-value ${tone}`} style={{ '--length': String(value).length }}><span key={String(value)} className="roll">{value}</span></strong>
      {hint && <span className="stat-tile-hint">{t(hint)}</span>}
    </>
  )
  return to ? <Link to={to} className="stat-tile">{content}</Link> : <div className="stat-tile">{content}</div>
}
