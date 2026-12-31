import { useEffect } from 'react'
import { useLanguage } from '../context/LanguageContext'

const SITE = 'FinTrack - Personal Finance Tracker'

/** Names the browser tab after the page. Without a title it is the site's own name. */
export const usePageTitle = (title) => {
  const { t } = useLanguage()
  const name = title && t(title)
  useEffect(() => {
    document.title = name ? `${name} | FinTrack` : SITE
    let link = document.querySelector('link[rel="canonical"]')
    if (!link) {
      link = document.head.appendChild(document.createElement('link'))
      link.rel = 'canonical'
    }
    link.href = window.location.origin + (window.location.pathname === '/login' ? '/' : window.location.pathname)
  }, [name])
}
