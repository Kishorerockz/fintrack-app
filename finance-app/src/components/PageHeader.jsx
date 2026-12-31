import { useLanguage } from '../context/LanguageContext'
import { usePageTitle } from '../hooks/usePageTitle'

/** Title, one-line description and main buttons. Every page starts with one. */
const PageHeader = ({ title, subtitle, children }) => {
  const { t } = useLanguage()
  usePageTitle(title)
  return (
  <div className="page-heading">
    <div>
      <h1>{t(title)}</h1>
      {subtitle && <p>{t(subtitle)}</p>}
    </div>
    {children && <div className="page-heading-actions">{children}</div>}
  </div>
  )
}

export default PageHeader
