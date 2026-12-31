import { Link, useLocation, useNavigate } from 'react-router-dom'
import Logo from './Logo'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import { useWorkspaces } from '../hooks/useApi'
import { isInstalledApp } from '../lib/installApp'
import { SECTIONS, findSection } from '../navigation'
import '../styles/dashboard-redesign.css'

const NavItem = ({ to, icon, label, active }) => (
  <Link to={to} className={`nav-item ${active ? 'active' : ''}`} aria-current={active ? 'page' : undefined}>
    <i className={`fas ${icon}`}></i>
    <span>{label}</span>
  </Link>
)

/** The menu on computers. Phones have MobileBottomNav and the More page instead. */
const DashboardSidebar = () => {
  const { logout } = useAuth()
  const { t } = useLanguage()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { data: workspaces = [] } = useWorkspaces()

  const activeSection = findSection(pathname)
  const activeWorkspace = workspaces.find(w => pathname === `/shared-workspaces/${w.id}`)

  const handleWorkspaceChange = (e) => {
    navigate(e.target.value ? `/shared-workspaces/${e.target.value}` : '/dashboard')
  }

  return (
    <aside className="dash-sidebar">
      <div className="dash-sidebar-header">
        <Link to="/dashboard" className="dash-sidebar-logo">
          <Logo size={30} />
          <span>FinTrack</span>
        </Link>
      </div>

      <Link to="/add_expense" className="sidebar-add-btn">
        <i className="fas fa-plus"></i> {t('add_expense')}
      </Link>

      {workspaces.length > 0 && (
        <select
          className="workspace-select"
          value={activeWorkspace?.id || ''}
          onChange={handleWorkspaceChange}
          aria-label={t('shared_workspaces')}
        >
          <option value="">{t('personal_finance')}</option>
          {workspaces.map(w => <option key={w.id} value={w.id}>{w.name}</option>)}
        </select>
      )}

      <nav className="dash-sidebar-nav" aria-label={t('main_menu')}>
        {SECTIONS.map(section => (
          <NavItem
            key={section.key}
            to={section.tabs[0].to}
            icon={section.icon}
            label={t(section.key)}
            active={section === activeSection}
          />
        ))}
      </nav>

      <div className="dash-sidebar-bottom">
        <NavItem to="/settings" icon="fa-cog" label={t('settings')} active={pathname === '/settings'} />
        <NavItem to="/help" icon="fa-question-circle" label={t('help_center')} active={pathname === '/help'} />
        {!isInstalledApp() && <NavItem to="/get-app" icon="fa-mobile-screen" label={t('Get the app')} />}
        <button onClick={logout} className="nav-item">
          <i className="fas fa-sign-out-alt"></i>
          <span>{t('logout')}</span>
        </button>
      </div>
    </aside>
  )
}

export default DashboardSidebar
