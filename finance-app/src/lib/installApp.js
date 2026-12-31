/** Installing the site as an app. The browser offers it once, early, so the offer is kept here for any page. */
let offer = null
const listeners = new Set()
const update = (value) => {
  offer = value
  listeners.forEach(listener => listener())
}

window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault()
  update(event)
})
window.addEventListener('appinstalled', () => update(null))

export const isInstalledApp = () =>
  window.navigator.standalone === true || !!window.matchMedia?.('(display-mode: standalone)').matches

export const subscribeToOffer = (listener) => {
  listeners.add(listener)
  return () => listeners.delete(listener)
}
export const getOffer = () => offer

/** Ask the browser to install the app. True if the person agreed. An offer works only once. */
export const install = async () => {
  if (!offer) return false
  const current = offer
  update(null)
  current.prompt()
  return (await current.userChoice).outcome === 'accepted'
}
