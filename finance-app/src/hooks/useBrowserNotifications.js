import { useEffect } from 'react'
import { useAlerts } from './useApi'
import { alertLink, alertText } from '../lib/alerts'
import { useLanguage } from '../context/LanguageContext'
import { usePreferences } from '../context/PreferencesContext'
import { canNotify, connectDevice, isDeviceConnected, notify } from '../services/notificationService'

const SHOWN = 'browser-notified'
const shownBefore = () => { try { return JSON.parse(localStorage.getItem(SHOWN)) || [] } catch { return [] } }

/**
 * Keeps this device connected, so the server can send the important alerts (`notify`) while FinTrack is closed.
 * Where that doesn't work, they are shown while it is open, each of them once.
 */
export const useBrowserNotifications = () => {
  const { data } = useAlerts()
  const { language, t } = useLanguage()
  const { preferences } = usePreferences()

  // The address of a device can change, and so can its language
  useEffect(() => { if (canNotify()) connectDevice() }, [language])

  useEffect(() => {
    if (!canNotify() || isDeviceConnected()) return
    const shown = shownBefore()
    const news = (data?.alerts || [])
      .filter(alert => alert.notify && !alert.read && !shown.includes(alert.id))
      .slice(0, 3) // The others follow with the next check
    if (!news.length) return
    // Saved first, so a second open tab doesn't show them too
    localStorage.setItem(SHOWN, JSON.stringify([...shown, ...news.map(alert => alert.id)].slice(-200)))
    news.forEach(alert => {
      const { title, message } = alertText(alert, t)
      notify(title, { body: preferences?.private_mode ? '' : message, tag: alert.id, url: alertLink(alert)?.link })
    })
  }, [data, t, preferences?.private_mode])
}
