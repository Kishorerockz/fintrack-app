// Writes services/alert_texts.json: the Tamil and Hindi texts of the alerts, for phone notifications.
// Run it with `npm run alert-texts` after changing an alert or its translation. A test checks that it is up to date.
import { readFileSync, writeFileSync } from 'node:fs'
import ta from '../src/i18n/ta.js'
import hi from '../src/i18n/hi.js'

const read = (path) => readFileSync(path, 'utf8') // npm starts it in finance-app

/** Every sentence and title in the Python code that makes the alerts */
export const alertTexts = () => {
  const python = read('routes/ai.py') + read('services/ai.py')
  const code = (python.slice(python.indexOf('def _get_budget_priority_alerts'), python.indexOf('def detect_recurring_patterns'))
    + python.match(/ANOMALY_TEXT = .*/)[0])
    .replace(/"{3}[^]*?"{3}/g, '') // Descriptions and queries
    .replace(/\bf(["'])(?:\\.|(?!\1).)*\1/g, '')
    .replace(/.*(logger|print).*/g, '')
  const kinds = ['Bill', 'EMI', 'Premium'].map(kind => `${kind} Due Soon`).concat('Bill Overdue', 'EMI Overdue')
  const texts = [...code.matchAll(/(["'])((?:\\.|(?!\1).)*)\1/g)].map(match => match[2].replace(/\\(.)/g, '$1'))
    .filter(text => /^[A-Z{].*(\{\d\}|[.!?]$| )/.test(text) && !/^(SELECT|COALESCE)/.test(text))
  return [...new Set([...texts, ...kinds])].sort()
}

export const alertTranslations = () => Object.fromEntries(Object.entries({ ta, hi }).map(([language, all]) => (
  [language, Object.fromEntries(alertTexts().filter(text => text in all).map(text => [text, all[text]]))]
)))

if (process.argv[1]?.endsWith('alert-texts.mjs')) {
  writeFileSync('services/alert_texts.json', `${JSON.stringify(alertTranslations(), null, 1)}\n`)
}
