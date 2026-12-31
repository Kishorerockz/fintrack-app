import { useState } from 'react'
import { Link } from 'react-router-dom'
import PublicPage from '../components/PublicPage'
import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'
import { useInstallApp } from '../hooks/useInstallApp'

const STEPS = {
  android: {
    name: 'Android',
    steps: [
      'Open getfintrack.tech in Chrome.',
      'Tap the menu with three dots at the top right.',
      'Tap "Add to home screen" or "Install app", then "Install".'
    ]
  },
  iphone: {
    name: 'iPhone',
    steps: [
      'Open getfintrack.tech in Safari.',
      'Tap the Share button, a square with an arrow pointing up. In newer versions it is behind the three dots.',
      'Scroll down, tap "Add to Home Screen", then "Add".'
    ]
  },
  computer: {
    name: 'Computer',
    steps: [
      'Open getfintrack.tech in Chrome or Edge.',
      'Click the install icon at the right end of the address bar, then "Install".'
    ]
  }
}

const thisDevice = () => {
  const agent = navigator.userAgent
  if (/iPhone|iPad/.test(agent) || (/Macintosh/.test(agent) && navigator.maxTouchPoints > 1)) return 'iphone'
  return /Android/.test(agent) ? 'android' : 'computer'
}

const GetApp = () => {
  const { t } = useLanguage()
  const { isAuthenticated } = useAuth()
  const { canInstall, isInstalled, install } = useInstallApp()
  const [device, setDevice] = useState(thisDevice)
  const [isAdded, setIsAdded] = useState(false)

  if (isInstalled || isAdded) {
    return (
      <PublicPage title="FinTrack is installed">
        <p>{isInstalled ? t('You are using the app now.') : t('Open it from your home screen or your list of apps.')}</p>
        <Link to={isAuthenticated ? '/dashboard' : '/login'} className="public-page-button">{isAuthenticated ? t('Go to your dashboard') : t('Log in')}</Link>
      </PublicPage>
    )
  }

  return (
    <PublicPage title="Get the FinTrack app">
      <p>{t('FinTrack opens from your home screen in its own window and keeps you logged in. It is free, takes almost no space and updates by itself.')}</p>

      {canInstall && (
        <button className="public-page-button" onClick={async () => setIsAdded(await install())}>{t('Install FinTrack')}</button>
      )}

      <div className="segmented" role="group" aria-label={t('Your device')}>
        {Object.entries(STEPS).map(([key, { name }]) => (
          <button key={key} className={device === key ? 'active' : ''} aria-pressed={device === key} onClick={() => setDevice(key)}>{t(name)}</button>
        ))}
      </div>
      <ol className="public-page-steps">
        {STEPS[device].steps.map(step => <li key={step}>{t(step)}</li>)}
      </ol>

      {device === 'computer' && (
        <figure className="public-page-qr">
          <img src="/get-app-qr.svg" width="148" height="148" alt={t('QR code that opens this page on your phone')} />
          <figcaption>{t('To get it on your phone, scan this with its camera.')}</figcaption>
        </figure>
      )}
      <p className="public-page-hint">{t('You need internet to see and save your money.')}</p>
    </PublicPage>
  )
}

export default GetApp
