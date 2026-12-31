import { useEffect, useRef } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useLanguage } from '../context/LanguageContext'
import { findSection, isTabActive } from '../navigation'

/** Tabs between the pages of the current section. Sections with a single page have none. They replace each other, so back leaves the section. */
const SectionTabs = () => {
  const { pathname } = useLocation()
  const { t } = useLanguage()
  const section = findSection(pathname)
  const nav = useRef(null)

  // On phones the row scrolls, so bring the current tab into view
  useEffect(() => {
    const tab = nav.current?.querySelector('.active')
    if (tab) nav.current.scrollLeft = tab.offsetLeft - (nav.current.clientWidth - tab.offsetWidth) / 2
  }, [pathname])

  if (!section || section.tabs.length < 2) return null

  return (
    <nav ref={nav} className="section-tabs" aria-label={t(section.key)}>
      {section.tabs.map(tab => {
        const active = isTabActive(tab, pathname)
        return (
          <Link key={tab.to} to={tab.to} replace className={active ? 'active' : ''} aria-current={active ? 'page' : undefined}>
            {t(tab.key)}
          </Link>
        )
      })}
    </nav>
  )
}

export default SectionTabs
