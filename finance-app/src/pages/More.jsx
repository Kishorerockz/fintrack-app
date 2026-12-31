import { Link } from 'react-router-dom'
import GlobalSearch from '../components/GlobalSearch'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import { usePageTitle } from '../hooks/usePageTitle'
import { isInstalledApp } from '../lib/installApp'
import { MORE } from '../navigation'

/** Everything that isn't in the bottom menu, on one page */
const More = () => {
  const { user, logout } = useAuth()
  const { t } = useLanguage()
  usePageTitle('More')
  const rows = [
    { to: '/settings', icon: 'fa-gear', label: t('settings') },
    { to: '/help', icon: 'fa-circle-question', label: t('help_center') },
    !isInstalledApp() && { to: '/get-app', icon: 'fa-mobile-screen', label: t('Get the app') }
  ].filter(Boolean)

  return (
    <div className="dashboard-content more-page">
      <h1 className="sr-only">{t('More')}</h1>
      <Link to="/profile" className="more-profile">
        <span className="profile-photo">
          {user?.profile_pic ? <img src={user.profile_pic} alt="" /> : user?.full_name?.[0]?.toUpperCase() || 'U'}
        </span>
        <span className="more-profile-text"><strong>{user?.full_name || user?.username || t('User')}</strong><span>{t('View and edit your profile')}</span></span>
        <i className="fas fa-chevron-right" aria-hidden="true"></i>
      </Link>

      <GlobalSearch />

      {MORE.map(({ title, items }) => (
        <section key={title}>
          <h2>{t(title)}</h2>
          <div className="more-grid">
            {items.map(({ to, icon, key }) => (
              <Link key={to} to={to}>
                <i className={`fas ${icon}`} aria-hidden="true"></i>
                <span>{t(key)}</span>
              </Link>
            ))}
          </div>
        </section>
      ))}

      <div className="panel more-rows">
        {rows.map(({ to, icon, label }) => (
          <Link key={to} to={to}><i className={`fas ${icon}`} aria-hidden="true"></i><span>{label}</span><i className="fas fa-chevron-right" aria-hidden="true"></i></Link>
        ))}
        <button type="button" onClick={logout}><i className="fas fa-right-from-bracket" aria-hidden="true"></i><span>{t('logout')}</span></button>
      </div>
    </div>
  )
}

export default More
