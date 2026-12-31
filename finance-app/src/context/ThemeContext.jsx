import { createContext, useState, useContext, useEffect, useMemo } from 'react'

const ThemeContext = createContext(null)
const darkDevice = window.matchMedia('(prefers-color-scheme: dark)')

/**
 * theme is what the user chose ('light', 'dark' or 'system'), isDark is what is shown.
 * The colours are in index.css, under [data-theme].
 */
export const ThemeProvider = ({ children }) => {
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'system')
  const [deviceIsDark, setDeviceIsDark] = useState(darkDevice.matches)
  const isDark = theme === 'system' ? deviceIsDark : theme === 'dark'

  useEffect(() => {
    const onChange = (e) => setDeviceIsDark(e.matches)
    darkDevice.addEventListener('change', onChange)
    return () => darkDevice.removeEventListener('change', onChange)
  }, [])

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', isDark ? 'dark' : 'light')
  }, [isDark])

  const value = useMemo(() => ({
    theme,
    isDark,
    changeTheme: (newTheme) => {
      setTheme(newTheme)
      localStorage.setItem('theme', newTheme)
    }
  }), [theme, isDark])

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  )
}

export const useTheme = () => {
  const context = useContext(ThemeContext)
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider')
  }
  return context
}
