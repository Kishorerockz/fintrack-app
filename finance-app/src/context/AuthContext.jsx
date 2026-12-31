import { createContext, useState, useContext, useEffect, useRef, useMemo } from 'react'
import api from '../services/api'
import { useAuthCheck } from '../hooks/useApi'
import { queryClient } from '../lib/queryClient'
import { forgetLoaded } from '../lib/loadProblems'
import { disconnectDevice } from '../services/notificationService'
import { endLogin, renewalToken, saveLogin } from '../lib/session'
import { openBook } from '../lib/openBook'

const AuthContext = createContext(null)

// Data cached for whoever used this browser before must never be shown to the next user
const clearCachedUserData = () => {
  forgetLoaded()
  queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== 'auth' })
}

/** What was dismissed or half typed belongs to the last person */
const forgetSessionNotes = () => ['profile-prompt-dismissed', 'expense-draft'].forEach(name => sessionStorage.removeItem(name))

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null)
  // False until the login check has reached `user`. Without it, a refresh shows the login page for a moment.
  const [checked, setChecked] = useState(false)
  const { data, isLoading, isError, refetch } = useAuthCheck()

  useEffect(() => {
    if (!isLoading) {
      if (data?.authenticated) {
        // Only update if data has actually changed to prevent re-render loops
        const newUser = data.user;
        setUser(prev => {
          if (JSON.stringify(prev) === JSON.stringify(newUser)) return prev;
          return newUser;
        });
      } else {
        setUser(null)
      }
      setChecked(true)
      openBook()
    }
  }, [data, isLoading])

  const checkAuth = async () => {
    await refetch()
  }

  const login = async (username, password) => {
    try {
      const response = await api.post('/api/login', { username, password })
      if (response.data.success) {
        if (response.data.requires_2fa) {
          return { success: true, requires_2fa: true, temp_token: response.data.temp_token }
        }

        // Save JWT tokens
        saveLogin(response.data)

        clearCachedUserData()
        setUser(response.data.user)
        // Clear profile prompt dismissal so it shows on every login
        forgetSessionNotes()
        return { success: true, user: response.data.user }
      }
      return { success: false, message: response.data.message }
    } catch (error) {
      console.error('Login error:', error)
      return {
        success: false,
        message: error.response?.data?.message || 'Login failed'
      }
    }
  }

  const verify2FA = async (tempToken, code) => {
    try {
      const response = await api.post('/api/auth/verify-2fa', { temp_token: tempToken, code })
      if (response.data.success) {
        // Save JWT tokens
        saveLogin(response.data)

        clearCachedUserData()
        setUser(response.data.user)
        forgetSessionNotes()
        return { success: true, user: response.data.user }
      }
      return { success: false, message: response.data.message }
    } catch (error) {
      return {
        success: false,
        message: error.response?.data?.message || 'Invalid 2FA code'
      }
    }
  }

  const register = async (userData) => {
    try {
      const response = await api.post('/api/register', userData)
      return response.data
    } catch (error) {
      console.error('Register API error:', error)
      if (error.response?.data) {
        return error.response.data
      }
      throw error
    }
  }

  const logout = async () => {
    try {
      await disconnectDevice()
      await api.post('/api/logout', { refresh_token: renewalToken() })
    } catch (e) {
      console.error('Logout API failed:', e)
    } finally {
      endLogin()
      setUser(null)
    }
  }

  const updateUser = (data) => {
    setUser(prev => ({ ...prev, ...data }))
  }

  const setAuthData = (userData, accessToken, refreshToken) => {
    saveLogin({ access_token: accessToken, refresh_token: refreshToken })
    clearCachedUserData()
    setUser(userData)
    forgetSessionNotes()
  }

  const value = useMemo(() => ({
    user,
    login,
    verify2FA,
    register,
    logout,
    updateUser,
    setAuthData,
    loading: isLoading || !checked,
    // The login could not be checked, which is not the same as being logged out
    unreachable: isError && !user && !!renewalToken(),
    checkAuth,
    isAuthenticated: !!user
  }), [user, isLoading, isError, checked])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
