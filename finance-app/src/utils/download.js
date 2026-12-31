import api from '../services/api'

/** Fetch a file from the server and save it on the user's device */
export const downloadFile = async (url, filename) => {
  const response = await api.get(url, { responseType: 'blob' })
  const objectUrl = window.URL.createObjectURL(new Blob([response.data]))
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(objectUrl)
}
