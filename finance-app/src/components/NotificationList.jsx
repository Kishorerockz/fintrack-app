import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAlerts, useAlertActions } from '../hooks/useApi'
import { panelIsOpen } from '../hooks/useBackToClose'
import { alertLink, alertText, groupAlerts } from '../lib/alerts'
import { useLanguage } from '../context/LanguageContext'

const ICONS = {
  '🚨': 'fa-exclamation-triangle',
  '⚠️': 'fa-exclamation-circle',
  '✅': 'fa-check-circle',
  '📈': 'fa-chart-line',
  '💰': 'fa-money-bill-wave',
  '🔔': 'fa-bell',
  '📅': 'fa-calendar-alt',
  '💳': 'fa-credit-card',
  '📊': 'fa-chart-bar',
  '🎉': 'fa-trophy',
  '🎯': 'fa-bullseye',
  '💡': 'fa-lightbulb',
  '👥': 'fa-user-group'
}
const TYPE_ICONS = {
  danger: 'fa-exclamation-circle',
  warning: 'fa-exclamation-triangle',
  success: 'fa-check-circle',
  info: 'fa-info-circle',
  split: 'fa-hand-holding-usd'
}

const NotificationList = ({ onClose }) => {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const { data, isLoading, isError, refetch } = useAlerts()
  const { markRead, dismiss } = useAlertActions()
  const alerts = data?.alerts || []

  // They count as read once the list is open, but keep their mark until it closes
  const fresh = useRef(new Set())
  const unread = alerts.filter(alert => !alert.read).map(alert => alert.id)
  unread.forEach(id => fresh.current.add(id))
  useEffect(() => { if (unread.length) markRead(unread) }, [unread.join()])

  const open = (link) => {
    onClose()
    navigate(link, { replace: panelIsOpen() })
  }

  return (
    <section className="alerts" aria-label={t('Alerts')}>
      <header>
        <h2>{t('Alerts')}</h2>
        {alerts.length > 1 && <button className="alert-action" onClick={() => dismiss(alerts.map(alert => alert.id))}>{t('Clear all')}</button>}
        <button className="icon-button" onClick={onClose} aria-label={t('Close alerts')}>
          <i className="fas fa-times" aria-hidden="true"></i>
        </button>
      </header>

      <div className="alerts-list">
        {isError && alerts.length === 0 ? (
          <p className="alerts-empty">
            {t('Your alerts could not be loaded.')}
            <button className="alert-action" onClick={() => refetch()}>{t('Try again')}</button>
          </p>
        ) : alerts.length === 0 ? (
          <p className="alerts-empty">{isLoading ? t('Loading your alerts...') : t('Nothing needs your attention right now.')}</p>
        ) : groupAlerts(alerts).map(([label, group]) => (
          <section key={label}>
            <h3 className="alerts-day">{t(label)}</h3>
            {group.map(alert => {
              const action = alertLink(alert)
              const { title, message } = alertText(alert, t)
              return (
                <article key={alert.id} className={`alert-row ${alert.priority}`}>
                  <i className={`fas ${ICONS[alert.icon] || TYPE_ICONS[alert.type] || 'fa-bell'}`} aria-hidden="true"></i>
                  <div>
                    <h4>{title}{fresh.current.has(alert.id) && <span className="alert-new">{t('New')}</span>}</h4>
                    <p className="private">{message}</p>
                    {action && <button className="alert-action" onClick={() => open(action.link)}>{t(action.text)}</button>}
                  </div>
                  <button className="icon-button" onClick={() => dismiss([alert.id])} aria-label={t('Dismiss {0}', [title])}>
                    <i className="fas fa-times" aria-hidden="true"></i>
                  </button>
                </article>
              )
            })}
          </section>
        ))}
      </div>
    </section>
  )
}

export default NotificationList
