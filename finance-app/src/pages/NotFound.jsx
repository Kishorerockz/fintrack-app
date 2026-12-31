import { Link } from 'react-router-dom'
import PublicPage from '../components/PublicPage'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'

const NotFound = () => {
    const { t } = useLanguage()
  const { isAuthenticated } = useAuth()
  return (
    <PublicPage title="Page not found">
      <p>{t('There is nothing at this address. The link may be old or mistyped.')}</p>
      <Link to={isAuthenticated ? '/dashboard' : '/'} className="public-page-button">
        {isAuthenticated ? t('Go to your dashboard') : t('Go to the homepage')}
      </Link>
    </PublicPage>
  )
}

export default NotFound
