import { useState, useEffect } from 'react'
import '../styles/offline-indicator.css'
import { useLanguage } from '../context/LanguageContext'

const OfflineIndicator = () => {
  const { t } = useLanguage()
  const [isOnline, setIsOnline] = useState(navigator.onLine)
  const [showToast, setShowToast] = useState(false)

  useEffect(() => {
    const handleOnline = () => {
      setIsOnline(true)
      setShowToast(true)
      setTimeout(() => setShowToast(false), 3000)
    }

    const handleOffline = () => {
      setIsOnline(false)
      setShowToast(true)
    }

    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)

    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
    }
  }, [])

  if (!showToast && isOnline) return null

  return (
    <>
      {/* Persistent offline banner */}
      {!isOnline && (
        <div className="offline-banner">
          <i className="fas fa-wifi-slash"></i>
          <span>{t('You\'re offline. Some features may be limited.')}</span>
        </div>
      )}

      {/* Toast notification */}
      {showToast && (
        <div className={`offline-toast ${isOnline ? 'online' : 'offline'}`}>
          <i className={`fas fa-${isOnline ? 'wifi' : 'wifi-slash'}`}></i>
          <span>{isOnline ? t('Back online!') : t('You are offline')}</span>
        </div>
      )}
    </>
  )
}

export default OfflineIndicator
