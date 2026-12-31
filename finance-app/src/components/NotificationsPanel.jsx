import { useEffect, useRef } from 'react'
import { useAuth } from '../context/AuthContext'
import { useBackToClose } from '../hooks/useBackToClose'
import { useNotificationState } from '../hooks/useApi'
import NotificationList from './NotificationList'

const NotificationsPanel = () => {
  const { isOpen, setOpen } = useNotificationState()
  const panelRef = useRef(null)
  const { user } = useAuth()
  useBackToClose(isOpen, () => setOpen(false))

  useEffect(() => {
    if (!isOpen) return
    // The bell closes the panel itself. Closing it here too would make the bell open it again.
    const handlePress = (e) => {
      if (!panelRef.current?.contains(e.target) && !e.target.closest('.bell-btn')) setOpen(false)
    }
    const handleKey = (e) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', handlePress)
    document.addEventListener('keydown', handleKey)
    return () => {
      document.removeEventListener('mousedown', handlePress)
      document.removeEventListener('keydown', handleKey)
    }
  }, [isOpen])

  if (!user || !isOpen) return null

  return (
    <div ref={panelRef} className="alerts-anchor">
      <NotificationList onClose={() => setOpen(false)} />
    </div>
  )
}

export default NotificationsPanel
