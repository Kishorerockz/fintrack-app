import { useEffect, useRef, useCallback } from 'react'
import { useAuth } from '../context/AuthContext'
import { usePreferences } from '../context/PreferencesContext'
import { useToast } from '../components/Toast'
import { idleLimit, markActive, rememberIdleLimit } from '../lib/session'

/**
 * Hook to automatically log out user after period of inactivity
 * Monitors user activity and logs out based on auto_logout_minutes preference
 */
export const useAutoLogout = () => {
    const { logout, isAuthenticated } = useAuth() || {}
    const { preferences } = usePreferences() || {}
    const { showToast } = useToast() || {}
    const timeoutRef = useRef(null)
    const warningRef = useRef(null)

    const chosenMinutes = preferences?.auto_logout_minutes ?? 30
    const autoLogoutMinutes = idleLimit(chosenMinutes)

    useEffect(() => {
        if (preferences) rememberIdleLimit(chosenMinutes)
    }, [preferences, chosenMinutes])

    const resetTimer = useCallback(() => {
        // Clear existing timers
        if (timeoutRef.current) clearTimeout(timeoutRef.current)
        if (warningRef.current) clearTimeout(warningRef.current)

        // Don't set timer if user is not authenticated
        if (!isAuthenticated) return

        markActive()

        // Don't set timer if auto-logout is disabled (0 = Never)
        if (autoLogoutMinutes === 0) return

        // Show warning 1 minute before logout
        const warningTime = Math.max((autoLogoutMinutes - 1) * 60 * 1000, 0)
        const logoutTime = autoLogoutMinutes * 60 * 1000

        // Only show warning if there's at least 1 minute before logout
        if (autoLogoutMinutes > 1) {
            warningRef.current = setTimeout(() => {
                showToast('You will be logged out in 1 minute due to inactivity', 'warning')
            }, warningTime)
        }

        timeoutRef.current = setTimeout(() => {
            showToast('Logged out due to inactivity', 'info')
            logout()
        }, logoutTime)
    }, [isAuthenticated, autoLogoutMinutes, showToast, logout])

    useEffect(() => {
        // Don't run if user is not authenticated
        if (!isAuthenticated) return

        // Activity events to monitor
        const events = ['mousedown', 'keydown', 'scroll', 'touchstart', 'click', 'mousemove']

        // Reset timer on any activity
        events.forEach(event => {
            window.addEventListener(event, resetTimer, { passive: true })
        })

        // Start initial timer
        resetTimer()

        // Cleanup
        return () => {
            events.forEach(event => {
                window.removeEventListener(event, resetTimer)
            })
            if (timeoutRef.current) clearTimeout(timeoutRef.current)
            if (warningRef.current) clearTimeout(warningRef.current)
        }
    }, [isAuthenticated, resetTimer])

    return null
}

export default useAutoLogout
