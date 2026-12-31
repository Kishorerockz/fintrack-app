import { useEffect, useRef, useState } from 'react'
import { useLanguage } from '../context/LanguageContext'
import api from '../services/api'
import { shrinkPhoto } from '../lib/shrinkPhoto'

const problemText = (error) => {
  if (error.response?.data?.error) return error.response.data.error
  if (error.response?.status === 413) return 'This photo is too big. Please use one under 10 MB.'
  if (error.code === 'ECONNABORTED') return 'Reading the photo took too long. Please try again.'
  if (!error.response) return 'The photo could not be sent. Check your internet connection and try again.'
  return 'The scanner is not working right now. You can still type the details in yourself.'
}

/** Reads a photo of a receipt. onScan gets { amount, category, note, date, photo }, with '' for what it couldn't read. */
const ReceiptScanner = ({ onScan }) => {
  const { t } = useLanguage()
  const [photo, setPhoto] = useState(null) // { file, url }
  const [scanning, setScanning] = useState(false)
  const [problem, setProblem] = useState('')
  const camera = useRef(null)
  const gallery = useRef(null)
  const request = useRef(null)

  useEffect(() => () => request.current?.abort(), [])

  const scan = async (chosen) => {
    request.current?.abort()
    const controller = request.current = new AbortController()
    setPhoto(chosen)
    setProblem('')
    setScanning(true)
    try {
      const form = new FormData()
      form.append('receipt', await shrinkPhoto(chosen.file))
      const { data } = await api.post('/api/scan-receipt', form, {
        headers: { 'Content-Type': 'multipart/form-data' }, // Otherwise the photo is lost in JSON
        signal: controller.signal,
        timeout: 60000
      })
      if (!controller.signal.aborted) onScan({ ...data.extracted, photo: chosen.url })
    } catch (error) {
      if (controller.signal.aborted) return
      console.error('Receipt scan failed:', error.response?.data?.code || error.message)
      setProblem(problemText(error))
      setScanning(false)
    }
  }

  const handleFile = (e) => {
    const file = e.target.files[0]
    e.target.value = '' // So the same photo can be chosen again
    if (!file) return
    if (file.type && !file.type.startsWith('image/')) return setProblem('Please select an image file')
    scan({ file, url: URL.createObjectURL(file) })
  }

  return (
    <section className="scanner" aria-label={t('Scan Receipt')}>
      <input ref={camera} type="file" accept="image/*" capture="environment" onChange={handleFile} hidden data-testid="camera" />
      <input ref={gallery} type="file" accept="image/*" onChange={handleFile} hidden data-testid="gallery" />

      {photo && <img src={photo.url} alt={t('Receipt preview')} className={scanning ? 'scanning' : ''} />}
      <div className="scanner-body">
        {scanning ? (
          <p role="status"><i className="fas fa-spinner fa-spin" aria-hidden="true"></i> {t('Reading your receipt. This can take up to 30 seconds.')}</p>
        ) : problem ? (
          <p role="alert" className="scanner-problem">{t(problem)}</p>
        ) : (
          <p>{t('Fit the whole receipt in the photo. FinTrack fills in the amount, date and category, and you check them.')}</p>
        )}
        {!scanning && (
          <div className="scanner-actions">
            {problem && photo && <button type="button" className="btn-quiet" onClick={() => scan(photo)}><i className="fas fa-rotate" aria-hidden="true"></i> {t('Try again')}</button>}
            <button type="button" className="btn-quiet" onClick={() => camera.current.click()}><i className="fas fa-camera" aria-hidden="true"></i> {t('Take a photo')}</button>
            <button type="button" className="btn-quiet" onClick={() => gallery.current.click()}><i className="fas fa-image" aria-hidden="true"></i> {t('Choose a photo')}</button>
          </div>
        )}
      </div>
    </section>
  )
}

export default ReceiptScanner
