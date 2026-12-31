import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { useLanguage } from '../context/LanguageContext'

const CLOSING_MS = 160

/**
 * A form or short task over the page: it comes up from the bottom on phones and is a dialog on computers.
 * The browser keeps the focus inside and closes it with Escape or the phone's back button.
 * `keepOpen` ignores taps next to it, so typed text isn't lost. children can be a function that gets `close`.
 */
const Sheet = ({ title, onClose, keepOpen = false, children }) => {
  const { t } = useLanguage()
  const dialog = useRef(null)
  const titleId = useId()
  const [closing, setClosing] = useState(false)
  const timer = useRef(null)

  useEffect(() => {
    const element = dialog.current
    if (!element.open) element.showModal ? element.showModal() : element.setAttribute('open', '')
    element.querySelector('[data-autofocus]')?.focus({ preventScroll: true })
    document.documentElement.classList.add('sheet-open')
    return () => {
      clearTimeout(timer.current)
      document.documentElement.classList.remove('sheet-open')
    }
  }, [])

  const close = useCallback(() => {
    if (timer.current) return
    setClosing(true)
    timer.current = setTimeout(onClose, CLOSING_MS)
  }, [onClose])

  return (
    <dialog
      ref={dialog}
      className={`sheet${closing ? ' closing' : ''}`}
      aria-labelledby={titleId}
      onCancel={(e) => { if (e.target === dialog.current) { e.preventDefault(); close() } }}
      onMouseDown={(e) => { if (e.target === dialog.current && !keepOpen) close() }}
    >
      <div className="sheet-body">
        <header>
          <h2 id={titleId}>{title}</h2>
          <button type="button" className="icon-button" onClick={close} aria-label={t('Close')}><i className="fas fa-xmark" aria-hidden="true"></i></button>
        </header>
        {typeof children === 'function' ? children(close) : children}
      </div>
    </dialog>
  )
}

export default Sheet
