import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import './UpdateNotification.css'
import { useLanguage } from '../context/LanguageContext'

const HOUR = 60 * 60 * 1000

/**
 * Installs new versions of the site. The page has to reload for that, so it happens when the user goes to another
 * page, or presses the button, and never while they are filling in a form.
 */
function UpdateNotification() {
  const { t } = useLanguage()
  const { pathname } = useLocation()
  const [install, setInstall] = useState(null)
  const [dismissed, setDismissed] = useState(false)
  const readyOn = useRef(null)

  useEffect(() => {
    if (!import.meta.env.PROD || !('serviceWorker' in navigator)) return
    let timer
    import('virtual:pwa-register').then(({ registerSW }) => {
      const update = registerSW({
        immediate: true,
        onNeedRefresh: () => setInstall(() => () => update(true)),
        // The installed app can stay open for days
        onRegisteredSW: (_url, registration) => {
          timer = setInterval(() => { registration?.update().catch(() => {}) }, HOUR)
        }
      })
    }).catch(error => console.error('Could not check for updates:', error))
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!install) return
    readyOn.current ??= pathname
    if (readyOn.current !== pathname) install()
  }, [install, pathname])

  if (!install || dismissed) return null

  return (
    <div className="update-notification" role="status">
      <div className="update-content">
        <div className="update-icon">
          <i className="fas fa-sync-alt" aria-hidden="true"></i>
        </div>
        <div className="update-text">
          <h4>{t('Update Available')}</h4>
          <p>{t('A new version of FinTrack is ready')}</p>
        </div>
        <div className="update-actions">
          <button className="update-btn" onClick={install}>{t('Update Now')}</button>
          <button className="update-dismiss-btn" onClick={() => setDismissed(true)}>{t('Later')}</button>
        </div>
      </div>
    </div>
  )
}

export default UpdateNotification
