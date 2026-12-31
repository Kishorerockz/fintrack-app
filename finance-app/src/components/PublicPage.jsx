import { Link } from 'react-router-dom'
import Logo from './Logo'
import { useLanguage } from '../context/LanguageContext'
import { usePageTitle } from '../hooks/usePageTitle'
import '../styles/public-page.css'

/** Plain layout for the pages anyone can open: privacy, terms, contact and "not found" */
const PublicPage = ({ title, children }) => {
  const { t } = useLanguage()
  usePageTitle(title)
  return (
  <div className="public-page">
    <header>
      <Link to="/" className="public-page-logo"><Logo /> FinTrack</Link>
    </header>
    <main>
      <h1>{t(title)}</h1>
      {children}
    </main>
    <footer>
      <Link to="/">{t('Home')}</Link>
      <Link to="/privacy">{t('Privacy')}</Link>
      <Link to="/terms">{t('Terms')}</Link>
      <Link to="/contact">{t('Support')}</Link>
    </footer>
  </div>
  )
}

export default PublicPage
