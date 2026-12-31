import { useSyncExternalStore } from 'react'
import { getOffer, install, isInstalledApp, subscribeToOffer } from '../lib/installApp'

/** canInstall is true only while the browser offers to install the site as an app */
export const useInstallApp = () => ({
  canInstall: !!useSyncExternalStore(subscribeToOffer, getOffer),
  isInstalled: isInstalledApp(),
  install
})
