import { useEffect, useRef, useState, useCallback } from 'react'

const THRESHOLD = 75 // px pull distance to trigger refresh

export const usePullToRefresh = (onRefresh) => {
  const [pullProgress, setPullProgress] = useState(0) // 0 to 1
  const [isRefreshing, setIsRefreshing] = useState(false)

  const startYRef = useRef(0)
  const distanceRef = useRef(0)
  const activePullRef = useRef(false)

  const triggerRefresh = useCallback(async () => {
    setIsRefreshing(true)
    setPullProgress(0)
    try {
      await onRefresh()
    } finally {
      setIsRefreshing(false)
    }
  }, [onRefresh])

  useEffect(() => {
    const el = document.querySelector('.dashboard-main')
    if (!el) return

    const onTouchStart = (e) => {
      if (window.scrollY <= 0 && !document.querySelector('dialog[open]')) {
        startYRef.current = e.touches[0].clientY
        distanceRef.current = 0
        activePullRef.current = true
      }
    }

    const onTouchMove = (e) => {
      if (!activePullRef.current) return
      if (window.scrollY > 0) {
        activePullRef.current = false
        setPullProgress(0)
        return
      }
      const dist = e.touches[0].clientY - startYRef.current
      distanceRef.current = Math.max(dist, 0)
      setPullProgress(Math.min(distanceRef.current / THRESHOLD, 1))
    }

    const onTouchEnd = () => {
      if (!activePullRef.current) return
      if (distanceRef.current >= THRESHOLD) {
        triggerRefresh()
      } else {
        setPullProgress(0)
      }
      activePullRef.current = false
      startYRef.current = 0
      distanceRef.current = 0
    }

    const onTouchCancel = () => {
      activePullRef.current = false
      setPullProgress(0)
    }

    el.addEventListener('touchcancel', onTouchCancel)
    el.addEventListener('touchstart', onTouchStart, { passive: true })
    el.addEventListener('touchmove', onTouchMove, { passive: true })
    el.addEventListener('touchend', onTouchEnd)

    return () => {
      el.removeEventListener('touchcancel', onTouchCancel)
      el.removeEventListener('touchstart', onTouchStart)
      el.removeEventListener('touchmove', onTouchMove)
      el.removeEventListener('touchend', onTouchEnd)
    }
  }, [triggerRefresh])

  return { pullProgress, isRefreshing }
}

export default usePullToRefresh
