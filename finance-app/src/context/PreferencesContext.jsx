import { createContext, useState, useContext, useEffect, useRef, useMemo } from 'react'
import { useAuth } from './AuthContext'
import api from '../services/api'
import { setDateStyle } from '../lib/dates'

// The installed app opens /open, which needs the page before the settings are loaded. See StartPage in App.jsx.
const rememberStartPage = (page) => localStorage.setItem('start-page', page || 'dashboard')
// The cover in index.html opens before that too
const rememberMotion = (reduce) => reduce ? localStorage.setItem('reduce-motion', '1') : localStorage.removeItem('reduce-motion')

const PreferencesContext = createContext(null)

export const PreferencesProvider = ({ children }) => {
  const { isAuthenticated } = useAuth()
  const [preferences, setPreferences] = useState({
    currency: 'INR',
    date_format: 'D MMM YYYY',
    number_format: 'auto',
    notifications_enabled: true,
    budget_alerts: true,
    budget_threshold: 80,
    default_budget_period: 'monthly',
    auto_logout_minutes: 30,
    ai_response_language: 'english',
    ai_chat_history_days: 30,
    ai_suggestions_enabled: true,
    default_page: 'dashboard',
    chart_type: 'bar',
    default_payment_method: 'cash',
    require_notes: false,
    default_category: 'Other',
    font_size: 'medium',
    high_contrast: false,
    reduce_animations: false,
    private_mode: false
  })
  const [loading, setLoading] = useState(true)
  const fetchedRef = useRef(false)

  useEffect(() => {
    if (isAuthenticated && !fetchedRef.current) {
      fetchedRef.current = true
      loadPreferences()
    } else if (!isAuthenticated) {
      fetchedRef.current = false
      setLoading(false)
    }
  }, [isAuthenticated])

  useEffect(() => {
    applyVisualSettings(preferences)
  }, [preferences])

  const loadPreferences = async () => {
    try {
      const response = await api.get('/api/user/preferences')
      setPreferences(response.data)
      rememberStartPage(response.data.default_page)
      rememberMotion(response.data.reduce_animations)
    } catch (error) {
      console.error('Failed to load preferences:', error)
    } finally {
      setLoading(false)
    }
  }

  const applyVisualSettings = (prefs) => {
    setDateStyle(prefs.date_format)
    const root = document.documentElement

    // Apply font size
    const fontSizeMap = {
      'small': '14px',
      'medium': '16px',
      'large': '18px',
      'x-large': '20px'
    }
    root.style.setProperty('--base-font-size', fontSizeMap[prefs.font_size] || '16px')
    // document.body.style.fontSize is removed to allow rem scaling from html root

    // Apply high contrast mode
    if (prefs.high_contrast) {
      root.setAttribute('data-high-contrast', 'true')
    } else {
      root.removeAttribute('data-high-contrast')
    }

    // Apply reduce animations
    if (prefs.reduce_animations) {
      root.setAttribute('data-reduce-motion', 'true')
      root.style.setProperty('--animation-speed', '0s')
    } else {
      root.removeAttribute('data-reduce-motion')
      root.style.setProperty('--animation-speed', '0.3s')
    }

    // Apply private mode class to body for global blurring
    if (prefs.private_mode) {
      document.body.classList.add('private-mode')
    } else {
      document.body.classList.remove('private-mode')
    }
  }

  const waiting = useRef({ changes: {}, timer: null })

  /**
   * Applies the changes at once and saves them. With a delay, a slider that is being moved is saved only once.
   * If saving fails, the saved settings come back and onError is called.
   */
  const updatePreferences = (changes, { delay = 0, onError } = {}) => {
    setPreferences(prev => ({ ...prev, ...changes }))
    Object.assign(waiting.current.changes, changes)
    clearTimeout(waiting.current.timer)
    waiting.current.timer = setTimeout(async () => {
      const toSave = waiting.current.changes
      waiting.current.changes = {}
      try {
        await api.post('/api/user/preferences', toSave)
        if (toSave.default_page) rememberStartPage(toSave.default_page)
        if ('reduce_animations' in toSave) rememberMotion(toSave.reduce_animations)
      } catch (error) {
        console.error('Failed to save preferences:', error)
        onError?.()
        loadPreferences()
      }
    }, delay)
  }

  const refreshPreferences = async () => {
    await loadPreferences()
  }

  const value = useMemo(() => ({
    preferences,
    loading,
    updatePreferences,
    refreshPreferences
  }), [preferences, loading])

  return (
    <PreferencesContext.Provider value={value}>
      {children}
    </PreferencesContext.Provider>
  )
}

export const usePreferences = () => {
  const context = useContext(PreferencesContext)
  if (!context) {
    throw new Error('usePreferences must be used within a PreferencesProvider')
  }
  return context
}
