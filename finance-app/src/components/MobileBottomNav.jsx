import { Link, useLocation } from 'react-router-dom'
import { useLanguage } from '../context/LanguageContext'
import { MAIN_TABS, findMainTab, isTaskPage } from '../navigation'
import '../styles/mobile-bottom-nav.css'

/** The main menu on phones */
const MobileBottomNav = () => {
  const { pathname } = useLocation()
  const { t } = useLanguage()
  const current = findMainTab(pathname) // Every page of a section counts, so Category Budgets lights up Budget

  if (isTaskPage(pathname)) return null

  return (
    <nav className="mobile-bottom-nav" aria-label={t('main_menu')}>
      {MAIN_TABS.map(({ to, icon, label, isAdd }) => isAdd ? (
        <Link key={to} to={to} className="center-fab" aria-label={t(label)}>
          <i className={`fas ${icon}`} aria-hidden="true"></i>
        </Link>
      ) : (
        <Link key={to} to={to} className={`mobile-nav-item ${current.to === to ? 'active' : ''}`} aria-current={current.to === to ? 'page' : undefined}>
          <i className={`fas ${icon}`} aria-hidden="true"></i>
          <span>{t(label)}</span>
        </Link>
      ))}
    </nav>
  )
}

export default MobileBottomNav
