import { useEffect, useState } from 'react'
import './SessionTimeoutModal.css'
import { useLanguage } from '../context/LanguageContext'

const SessionTimeoutModal = ({ onStay, onLogout }) => {
    const { t } = useLanguage()
  const [seconds, setSeconds] = useState(60)

  useEffect(() => {
    const interval = setInterval(() => {
      setSeconds(prev => {
        if (prev <= 1) {
          clearInterval(interval)
          onLogout()
          return 0
        }
        return prev - 1
      })
    }, 1000)
    return () => clearInterval(interval)
  }, [onLogout])

  const strokeDash = 2 * Math.PI * 28 // circumference for r=28
  const strokeOffset = strokeDash * (1 - seconds / 60)

  return (
    <div className="sto-overlay">
      <div className="sto-card">
        <div className="sto-icon-wrap">
          <svg className="sto-ring" viewBox="0 0 64 64">
            <circle className="sto-ring-bg" cx="32" cy="32" r="28" />
            <circle
              className="sto-ring-fill"
              cx="32" cy="32" r="28"
              strokeDasharray={strokeDash}
              strokeDashoffset={strokeOffset}
            />
          </svg>
          <span className="sto-seconds">{seconds}</span>
        </div>

        <h3 className="sto-title">{t('Session Expiring')}</h3>
        <p className="sto-desc">
          {t('You\'ve been inactive. You\'ll be logged out automatically.')}
        </p>

        <div className="sto-actions">
          <button className="sto-btn-logout" onClick={onLogout}>
            <i className="fas fa-sign-out-alt"></i> {t('Log out')}
          </button>
          <button className="sto-btn-stay" onClick={onStay}>
            <i className="fas fa-check"></i> {t('Stay logged in')}
          </button>
        </div>
      </div>
    </div>
  )
}

export default SessionTimeoutModal
