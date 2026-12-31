import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import RecordForm from '../components/RecordForm'

vi.mock('../context/LanguageContext', () => ({ useLanguage: () => ({ t: (key) => key }) }))

// Browsers count steps from the minimum, so 0.01 without a step refuses round amounts like 100
describe('amount fields', () => {
  const pages = import.meta.glob('../{pages,components}/*.jsx', { query: '?raw', import: 'default', eager: true })

  it('that start at 0.01 also set a step', () => {
    const inputs = Object.entries(pages).flatMap(([file, source]) =>
      (source.match(/<input\b[^]*?\/>/g) || []).filter(tag => tag.includes('min="0.01"')).map(tag => [file, tag]))
    expect(inputs.length).toBeGreaterThan(0)
    expect(inputs.filter(([, tag]) => !tag.includes('step="0.01"')).map(([file]) => file)).toEqual([])
  })

  it('accept round amounts in the shared form, with or without their own step', () => {
    render(<RecordForm title="x" initial={{ a: '100', b: '45000' }} onSave={() => {}} onClose={() => {}}
      fields={[{ name: 'a', label: 'A', type: 'number', min: '0.01' }, { name: 'b', label: 'B', type: 'number', min: '0.01', step: '0.01' }]} />)
    expect(screen.getByLabelText('A').step).toBe('any')
    expect(screen.getByLabelText('A').checkValidity()).toBe(true)
    expect(screen.getByLabelText('B').checkValidity()).toBe(true)
  })
})
