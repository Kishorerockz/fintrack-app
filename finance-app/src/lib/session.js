/** The login kept in this browser: a short-lived token, and one that renews it for up to 30 days */
import { isInstalledApp } from './installApp'

const TOKEN = 'token'
const RENEWAL = 'refresh_token'
const LAST_ACTIVE = 'last-active'
const IDLE_MINUTES = 'auto-logout-minutes'

export const renewalToken = () => localStorage.getItem(RENEWAL)

export const saveLogin = ({ access_token: token, refresh_token: renewal }) => {
  if (!token) return
  localStorage.setItem(TOKEN, token)
  if (!renewal) return // Renewed on its own, which says nothing about the person being there
  localStorage.setItem(RENEWAL, renewal)
  localStorage.setItem(LAST_ACTIVE, Date.now())
}

export const endLogin = () => [TOKEN, RENEWAL, LAST_ACTIVE, IDLE_MINUTES].forEach(key => localStorage.removeItem(key))

/**
 * Minutes without activity before logging out, or 0 for never. An installed app stays logged in like
 * other apps on the phone, unless the person picked the shortest time.
 */
export const idleLimit = (minutes) => isInstalledApp() && minutes >= 30 ? 0 : minutes

export const rememberIdleLimit = (minutes) => localStorage.setItem(IDLE_MINUTES, minutes)

let lastSaved = 0
export const markActive = () => {
  if (Date.now() - lastSaved < 10000) return // Called on every mouse move
  lastSaved = Date.now()
  localStorage.setItem(LAST_ACTIVE, lastSaved)
}

/** True if the time chosen under Auto Logout passed while the page was closed or asleep */
export const wasIdleTooLong = () => {
  const limit = idleLimit(Number(localStorage.getItem(IDLE_MINUTES) ?? 30))
  const lastActive = Number(localStorage.getItem(LAST_ACTIVE))
  return limit > 0 && lastActive > 0 && Date.now() - lastActive > limit * 60000
}
