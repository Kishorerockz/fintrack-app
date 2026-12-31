// Part of the service worker: a click on a notification opens its page, in the open FinTrack window if there is one
self.addEventListener('notificationclick', event => {
  event.notification.close()
  const url = new URL(event.notification.data?.url || '/dashboard', self.location.origin).href
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({ type: 'window' })
    const open = windows.find(client => 'navigate' in client)
    if (!open) return self.clients.openWindow(url)
    await open.focus()
    return open.navigate(url)
  })())
})

// Alerts from the server, which also arrive while FinTrack is closed. See services/push.py.
self.addEventListener('push', event => {
  let alert = {}
  try { alert = event.data.json() } catch { /* Shown without details, because browsers insist on a notification */ }
  event.waitUntil(self.registration.showNotification(alert.title || 'FinTrack', {
    body: alert.body || '',
    tag: alert.tag,
    icon: '/pwa-192x192.png',
    data: { url: alert.url }
  }))
})
