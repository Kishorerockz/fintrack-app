import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { alertLink, alertText, groupAlerts } from '../lib/alerts'
import { alertTexts, alertTranslations } from '../../scripts/alert-texts.mjs'
import ta from '../i18n/ta'
import hi from '../i18n/hi'

const translate = (texts) => (key, values) => (texts[key] || key).replace(/\{(\w+)\}/g, (gap, name) => values?.[name] ?? gap)

const budget = {
  title: 'Budget Alert!',
  message: "You've used 95.0% of your monthly budget. ₹50.00 left.",
  sentences: [
    { text: "You've used {0}% of your monthly budget.", values: ['95.0'] },
    { text: '{0} left.', values: ['₹50.00'] }
  ]
}

describe('alertText', () => {
  it('fills in the English text like the server does', () => {
    expect(alertText(budget, translate({})).message).toBe(budget.message)
  })

  it('translates every sentence', () => {
    const { title, message } = alertText(budget, translate(ta))
    expect(title).toBe(ta['Budget Alert!'])
    expect(message).toContain('95.0%')
    expect(message).toContain('₹50.00')
    expect(message).not.toMatch(/budget|left/)
  })

  it('translates the known categories only', () => {
    const split = (category) => ({ title: 'New Bill Split', sentences: [{ text: '{0} asked you to pay {1} for {2}.', values: ['food', '₹5', category] }] })
    const t = translate({ food: 'உணவு' })
    expect(alertText(split('Food'), t).message).toBe('food asked you to pay ₹5 for உணவு.')
    expect(alertText(split('My Cats'), t).message).toBe('food asked you to pay ₹5 for My Cats.')
  })

  it('shows older alerts without sentences as they are', () => {
    expect(alertText({ title: 'Hi', message: 'Saved text' }, translate({}))).toEqual({ title: 'Hi', message: 'Saved text' })
  })
})

it('has a Tamil and a Hindi text for every alert the server can send', () => {
  const texts = alertTexts()
  expect(texts.length).toBeGreaterThan(35)
  expect(texts.filter(text => !(text in ta) || !(text in hi))).toEqual([])
})

it('gives the phone notifications the same texts. If not, run `npm run alert-texts`.', () => {
  expect(JSON.parse(readFileSync('services/alert_texts.json', 'utf8'))).toEqual(alertTranslations())
})

it('groups the alerts by day and links only where the server says so', () => {
  const now = Date.now() / 1000
  const alerts = [{ id: 'old', since: now - 3 * 86400 }, { id: 'new', since: now }]
  expect(groupAlerts(alerts).map(([label, group]) => [label, group.map(alert => alert.id)])).toEqual([['Today', ['new']], ['Earlier', ['old']]])
  expect(groupAlerts([alerts[0]])).toHaveLength(1)
  expect(alertLink({ title: 'Unusual Spending' })).toBeNull()
  expect(alertLink({ action_url: '/budget', action_label: 'View budget' })).toEqual({ link: '/budget', text: 'View budget' })
})
