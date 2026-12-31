import { useEffect, useLayoutEffect, useRef } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'

const GIVE_UP_MS = 2000 // The page may still be loading its list

/** New pages open at the top. Going back returns to where the page was left. */
export const useScrollMemory = () => {
  const { pathname } = useLocation()
  const navigationType = useNavigationType()
  const places = useRef({}) // By step in the history
  const step = useRef(0)

  useEffect(() => {
    window.history.scrollRestoration = 'manual'
    const remember = () => { places.current[step.current] = window.scrollY }
    window.addEventListener('scroll', remember, { passive: true })
    return () => window.removeEventListener('scroll', remember)
  }, [])

  useLayoutEffect(() => {
    step.current = window.history.state?.idx || 0
    const target = navigationType === 'POP' ? places.current[step.current] || 0 : 0
    window.scrollTo(0, target)
    if (!target) return

    const started = performance.now()
    let frame
    const stop = () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('touchstart', stop)
      window.removeEventListener('wheel', stop)
    }
    const tryAgain = () => {
      window.scrollTo(0, target)
      if (Math.abs(window.scrollY - target) < 2 || performance.now() - started > GIVE_UP_MS) stop()
      else frame = requestAnimationFrame(tryAgain)
    }
    window.addEventListener('touchstart', stop, { passive: true })
    window.addEventListener('wheel', stop, { passive: true })
    frame = requestAnimationFrame(tryAgain)
    return stop
  }, [pathname])
}
