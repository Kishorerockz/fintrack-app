import { useCallback } from 'react'
import { useNavigate } from 'react-router-dom'

/** Goes to the page before this one. If FinTrack was opened right here, there is none, so it goes to `fallback`. */
export const useGoBack = (fallback = '/dashboard') => {
  const navigate = useNavigate()
  return useCallback(() => {
    if (window.history.state?.idx > 0) navigate(-1)
    else navigate(fallback, { replace: true })
  }, [navigate, fallback])
}
