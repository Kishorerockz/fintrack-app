import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import PublicPage from './PublicPage'
import { PageLoader } from './LoadingSkeleton'

const ProtectedRoute = ({ children }) => {
  const { isAuthenticated, loading, unreachable, checkAuth } = useAuth()
  const { t } = useLanguage()
  const location = useLocation()

  if (loading) {
    return <PageLoader />
  }

  if (unreachable) {
    const isOnline = navigator.onLine
    return (
      <PublicPage title={isOnline ? "Can't reach FinTrack" : "You're offline"}>
        <p>{t(isOnline ? 'Your data is safe. Please try again in a minute.' : 'Connect to the internet to see your money. You are still logged in.')}</p>
        <button type="button" className="public-page-button" onClick={checkAuth}>{t('Try again')}</button>
      </PublicPage>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />
  }

  return children
}

export default ProtectedRoute
