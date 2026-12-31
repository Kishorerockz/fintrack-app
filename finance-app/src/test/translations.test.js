import { describe, expect, it } from 'vitest'
import ta from '../i18n/ta'
import hi from '../i18n/hi'

const gaps = (text) => (text.match(/\{\d\}|\]\([^)]+\)/g) || []).sort()

describe('translations', () => {
  it('cover the same texts in Tamil and Hindi', () => {
    expect(Object.keys(hi).sort()).toEqual(Object.keys(ta).sort())
  })

  it.each([['Tamil', ta], ['Hindi', hi]])('keep the values and links of the English text in %s', (_, texts) => {
    for (const [english, text] of Object.entries(texts)) {
      expect(text.trim(), english).not.toBe('')
      expect(gaps(text), english).toEqual(gaps(english))
    }
  })
})
