import { useEffect, useRef } from 'react'

let closing // Taking the extra step out of the history waits a moment, in case a link inside was followed

/**
 * Makes the phone's back button close a panel instead of leaving the page behind it.
 * While it is open the history has one extra step. Links inside should navigate with `replace: panelIsOpen()`.
 */
export const useBackToClose = (isOpen, onClose) => {
  const close = useRef(onClose)
  close.current = onClose

  useEffect(() => {
    if (!isOpen) return
    clearTimeout(closing)
    if (!panelIsOpen()) window.history.pushState({ ...window.history.state, idx: (window.history.state?.idx || 0) + 1, panel: true }, '')
    const handleBack = () => close.current()
    window.addEventListener('popstate', handleBack)
    return () => {
      window.removeEventListener('popstate', handleBack)
      closing = setTimeout(() => { if (panelIsOpen()) window.history.back() }, 0)
    }
  }, [isOpen])
}

export const panelIsOpen = () => Boolean(window.history.state?.panel)
