import { beforeEach, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import ReceiptScanner from '../components/ReceiptScanner'

const post = vi.hoisted(() => vi.fn())
vi.mock('../services/api', () => ({ default: { post } }))
vi.mock('../context/LanguageContext', () => ({ useLanguage: () => ({ t: text => text }) }))

const photo = new File(['x'], 'bill.jpg', { type: 'image/jpeg' })
const choose = (file = photo) => fireEvent.change(screen.getByTestId('gallery'), { target: { files: [file] } })

beforeEach(() => {
  post.mockReset()
  URL.createObjectURL = () => 'blob:photo'
})

it('offers the camera and the gallery, and hands over what was read', async () => {
  const onScan = vi.fn()
  post.mockResolvedValue({ data: { success: true, extracted: { amount: '120', category: 'Food', date: '', note: 'Tea' } } })
  render(<ReceiptScanner onScan={onScan} />)
  expect(screen.getByTestId('camera').getAttribute('capture')).toBe('environment')
  expect(screen.getByTestId('gallery').hasAttribute('capture')).toBe(false)
  choose()
  await vi.waitFor(() => expect(onScan).toHaveBeenCalledWith({ amount: '120', category: 'Food', date: '', note: 'Tea', photo: 'blob:photo' }))
  const [, form, options] = post.mock.calls[0]
  expect(form.get('receipt').name).toBe('bill.jpg')
  expect(options.headers['Content-Type']).toBe('multipart/form-data')
})

it('says what went wrong and can try the same photo again', async () => {
  post.mockRejectedValue({ response: { status: 429, data: { error: 'The AI has reached its limit for now.' } } })
  render(<ReceiptScanner onScan={() => {}} />)
  choose()
  expect((await screen.findByRole('alert')).textContent).toBe('The AI has reached its limit for now.')
  post.mockRejectedValue({ message: 'Network Error' })
  fireEvent.click(screen.getByText('Try again'))
  await vi.waitFor(() => expect(screen.getByRole('alert').textContent).toContain('could not be sent'))
  expect(post).toHaveBeenCalledTimes(2)
})
