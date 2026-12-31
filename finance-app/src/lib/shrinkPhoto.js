const LONGEST_SIDE = 1800 // Pixels. Enough to read small print.

/** A smaller JPEG of a photo, because phone photos of 5 to 12 MB take long to send. The photo itself if that fails. */
export const shrinkPhoto = async (file) => {
  if (file.size < 400 * 1024) return file
  const url = URL.createObjectURL(file)
  try {
    const image = new Image()
    image.src = url
    await image.decode()
    const scale = Math.min(1, LONGEST_SIDE / Math.max(image.naturalWidth, image.naturalHeight))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(image.naturalWidth * scale)
    canvas.height = Math.round(image.naturalHeight * scale)
    canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise(done => canvas.toBlob(done, 'image/jpeg', 0.85))
    return blob && blob.size < file.size ? new File([blob], 'receipt.jpg', { type: 'image/jpeg' }) : file
  } catch {
    return file // Such as an iPhone's HEIC photo in another browser. The server can read those.
  } finally {
    URL.revokeObjectURL(url)
  }
}
