import { Link, useLocation } from 'react-router-dom'
import GlobalSearch from './GlobalSearch'
import Logo from './Logo'
import SectionTabs from './SectionTabs'
import { useLanguage } from '../context/LanguageContext'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { useAlerts, useNotificationState } from '../hooks/useApi'
import { useGoBack } from '../hooks/useGoBack'
import { MAIN_TABS, findMainTab, isTaskPage } from '../navigation'

const TopBar = () => {
  const { t } = useLanguage()
  const { user } = useAuth()
  const { isDark, changeTheme } = useTheme()
  const { pathname } = useLocation()
  const { data: alertData } = useAlerts()
  const { isOpen, toggle: toggleNotifications } = useNotificationState()
  const unread = (alertData?.alerts || []).filter(alert => !alert.read).length

  // Pages behind the main tabs need a way back: the installed app has no browser buttons
  const isDeeper = isTaskPage(pathname) || (findMainTab(pathname) === MAIN_TABS.at(-1) && pathname !== '/more')
  const goBack = useGoBack(isTaskPage(pathname) ? '/dashboard' : '/more')

  return (
    <>
      <header className="dashboard-topbar">
        {isDeeper ? (
          <button className="topbar-back" onClick={goBack} aria-label={t('Back')}>
            <i className={`fas ${isTaskPage(pathname) ? 'fa-xmark' : 'fa-arrow-left'}`} aria-hidden="true"></i>
          </button>
        ) : (
          <Link to="/dashboard" className="topbar-logo"><Logo size={26} /> FinTrack</Link>
        )}

        <GlobalSearch />

        <div className="topbar-right">
          <button
            className="topbar-icon-btn topbar-chat-btn"
            onClick={() => window.dispatchEvent(new Event('open-ai-chat'))}
            title={t('ai_assistant')}
            aria-label={t('ai_assistant')}
          >
            <i className="fas fa-robot"></i>
          </button>

          <button
            className="topbar-icon-btn topbar-theme"
            onClick={() => changeTheme(isDark ? 'light' : 'dark')}
            title={isDark ? t('light_theme') : t('dark_theme')}
            aria-label={isDark ? t('Switch to light theme') : t('Switch to dark theme')}
          >
            <i className={`fas fa-${isDark ? 'sun' : 'moon'}`}></i>
          </button>

          <button
            className="topbar-icon-btn bell-btn"
            onClick={() => toggleNotifications()}
            title={t('Notifications')}
            aria-label={unread ? t('Notifications, {0} new', [unread]) : t('Notifications')}
            aria-expanded={isOpen}
          >
            <i className="fas fa-bell"></i>
            {unread > 0 && <span className="notification-badge">{unread}</span>}
          </button>

          <Link to="/profile" className="topbar-user" aria-label={t('User Profile')}>
            <div className="topbar-avatar">
              {user?.profile_pic
                ? <img src={user.profile_pic} alt="" />
                : user?.full_name?.[0]?.toUpperCase() || 'U'}
            </div>
            <span className="topbar-user-name">{user?.full_name || t('User')}</span>
          </Link>
        </div>
      </header>
      <SectionTabs />
    </>
  )
}

export default TopBar
