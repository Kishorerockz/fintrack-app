import { lazy } from 'react'

const RELOADED = 'page-reloaded-at'
const wait = (ms) => new Promise(done => setTimeout(done, ms))

/**
 * Loads part of the site, and tries again when it fails. After an update the files of the old version are gone,
 * and some browsers remember a failed download, so in the end the page is reloaded, at most once a minute.
 */
export const loadPart = async (load, { pause = 700, reload = () => window.location.reload() } = {}) => {
  for (let attempt = 0; ; attempt++) {
    try {
      return await load()
    } catch (error) {
      if (attempt < 2) {
        await wait(pause * (attempt + 1))
        continue
      }
      const last = Number(sessionStorage.getItem(RELOADED)) || 0
      if (!navigator.onLine || Date.now() - last < 60000) throw error
      sessionStorage.setItem(RELOADED, Date.now())
      reload()
      return new Promise(() => {}) // Keeps the loading screen until the reload
    }
  }
}

/** React.lazy that survives a bad connection. preload() fetches the page before it is opened, and may fail quietly. */
export const lazyPage = (load) => Object.assign(lazy(() => loadPart(load)), { preload: () => load().catch(() => {}) })
