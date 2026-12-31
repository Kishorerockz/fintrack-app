import { useEffect, useState } from 'react'
import './PWAInstallPrompt.css'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import { useInstallApp } from '../hooks/useInstallApp'

const DISMISSED = 'pwa-install-dismissed'

/** Offers the app once to people who use the site. After that, it stays under "Get the app" in the menu. */
function PWAInstallPrompt() {
  const { t } = useLanguage()
  const { isAuthenticated } = useAuth()
  const { canInstall, isInstalled, install } = useInstallApp()
  const [isDismissed, setIsDismissed] = useState(() => localStorage.getItem(DISMISSED) === 'true')
  const [isDue, setIsDue] = useState(false)

  useEffect(() => {
    if (!isAuthenticated) return
    const timer = setTimeout(() => setIsDue(true), 15000)
    return () => clearTimeout(timer)
  }, [isAuthenticated])

  if (!isAuthenticated || !canInstall || isInstalled || isDismissed || !isDue) return null

  const dismiss = () => {
    localStorage.setItem(DISMISSED, 'true')
    setIsDismissed(true)
  }

  return (
    <aside className="pwa-install-prompt" aria-label={t('Install FinTrack')}>
      <div className="pwa-install-content">
        <div className="pwa-install-text">
          <h4>{t('Install FinTrack')}</h4>
          <p>{t('Open it from your home screen, like any other app.')}</p>
        </div>
        <div className="pwa-install-actions">
          <button className="pwa-install-btn" onClick={() => { dismiss(); install() }}>{t('Install')}</button>
          <button className="pwa-dismiss-btn" onClick={dismiss} aria-label={t('Close')}>
            <i className="fas fa-times" aria-hidden="true"></i>
          </button>
        </div>
      </div>
    </aside>
  )
}

export default PWAInstallPrompt
