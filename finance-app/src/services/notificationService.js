import api from './api'

// Notifications of the browser or phone, outside the page

export const canNotify = () => 'Notification' in window && Notification.permission === 'granted'

/** 'granted', 'denied', 'default' (not asked yet) or 'unsupported', as on an iPhone where the app isn't installed */
export const notificationPermission = () => 'Notification' in window ? Notification.permission : 'unsupported'

export const askToNotify = async () => {
  if (!('Notification' in window)) return 'unsupported'
  try {
    return await Notification.requestPermission()
  } catch (error) {
    console.error('Could not ask for notifications:', error)
    return Notification.permission
  }
}

/** Shows one notification that opens `url` when clicked. Returns false if the browser refused. */
export const notify = async (title, { body, tag, url = '/dashboard' }) => {
  if (!canNotify()) return false
  const options = { body, tag, icon: '/pwa-192x192.png', data: { url } }
  try {
    // Phones only allow notifications from the service worker. public/notification-click.js opens the page.
    const worker = await navigator.serviceWorker?.getRegistration()
    if (worker?.active) {
      await worker.showNotification(title, options)
      return true
    }
    const notification = new Notification(title, options)
    notification.onclick = () => {
      window.focus()
      window.location.assign(url)
      notification.close()
    }
    return true
  } catch (error) {
    console.error('Could not show a notification:', error)
    return false
  }
}

const CONNECTED = 'push-device'

/** The server sends the alerts to this device, also while FinTrack is closed */
export const isDeviceConnected = () => Boolean(localStorage.getItem(CONNECTED))

const pushManager = async () => {
  if (!('serviceWorker' in navigator) || !('PushManager' in window)) return null
  // `ready` waits forever when there is no service worker
  const worker = await Promise.race([navigator.serviceWorker.ready, new Promise(done => setTimeout(done, 10000))])
  return worker?.pushManager || null
}

const toBytes = (base64) => Uint8Array.from(atob(base64.replace(/-/g, '+').replace(/_/g, '/')), char => char.charCodeAt(0))

/** Returns false where the browser can't receive notifications from the server */
export const connectDevice = async () => {
  try {
    const manager = await pushManager()
    if (!manager) return false
    const key = toBytes((await api.get('/api/push/key')).data.key)
    let device = await manager.getSubscription()
    const usedKey = device?.options?.applicationServerKey
    if (usedKey && String(new Uint8Array(usedKey)) !== String(key)) {
      await device.unsubscribe() // The site has a new key
      device = null
    }
    device ||= await manager.subscribe({ userVisibleOnly: true, applicationServerKey: key })
    await api.post('/api/push/device', { ...device.toJSON(), language: localStorage.getItem('language') || 'en' })
    localStorage.setItem(CONNECTED, device.endpoint)
    return true
  } catch (error) {
    console.error('Could not connect this device for notifications:', error)
    localStorage.removeItem(CONNECTED)
    return false
  }
}

/** After logging out, the next person on this device must not get the alerts */
export const disconnectDevice = async () => {
  const endpoint = localStorage.getItem(CONNECTED)
  if (!endpoint) return
  localStorage.removeItem(CONNECTED)
  await api.delete('/api/push/device', { data: { endpoint } }).catch(() => {})
}

/** Sends a test through the server where possible, because that is the way the real ones come */
export const sendTest = async (title, body) => {
  const endpoint = localStorage.getItem(CONNECTED)
  if (endpoint) {
    const answer = await api.post('/api/push/test', { endpoint, title, body }).catch(() => null)
    if (answer?.data.success) return true
  }
  return notify(title, { body, tag: 'test' })
}
