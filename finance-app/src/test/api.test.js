import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const server = vi.hoisted(() => ({ calls: [], reply: null }))
vi.mock('axios', async (original) => {
  const axios = (await original()).default
  const adapter = async (config) => {
    server.calls.push(config.url)
    const [status, data] = await server.reply(config)
    const response = { status, data: JSON.stringify(data), headers: {}, config }
    if (status >= 400) throw Object.assign(new Error(String(status)), { config, response, isAxiosError: true })
    return response
  }
  axios.defaults.adapter = adapter
  return { default: axios }
})

const { default: api, renewLogin } = await import('../services/api')
const { saveLogin } = await import('../lib/session')

beforeEach(() => {
  localStorage.clear()
  server.calls.length = 0
  saveLogin({ access_token: 'old', refresh_token: 'renewal' })
})
afterEach(() => vi.useRealTimers())

const withRenewal = (config) => {
  if (config.url === '/api/auth/refresh') return [200, { access_token: 'new' }]
  return config.headers.Authorization === 'Bearer new' ? [200, { saved: JSON.parse(config.data || 'null') }] : [401, {}]
}

describe('saving', () => {
  it('sends the same change once when tapped twice', async () => {
    server.reply = () => new Promise(done => setTimeout(() => done([200, { id: 7 }]), 20))
    const answers = await Promise.all([1, 2].map(() => api.post('/api/expenses', { amount: 5 })))
    expect(answers.map(a => a.data.id)).toEqual([7, 7])
    expect(server.calls).toHaveLength(1)

    await Promise.all([api.post('/api/expenses', { amount: 5 }), api.post('/api/expenses', { amount: 6 })])
    expect(server.calls).toHaveLength(3)
  })

  it('renews a login that ran out and finishes the request', async () => {
    server.reply = withRenewal
    const answers = await Promise.all([api.post('/api/expenses', { amount: 5 }), api.get('/api/accounts')])
    expect(answers[0].data).toEqual({ saved: { amount: 5 } })
    expect(localStorage.getItem('token')).toBe('new')
    expect(server.calls.filter(url => url === '/api/auth/refresh')).toHaveLength(1)
  })
})

describe('renewing the login', () => {
  it('keeps the login when the server is away', async () => {
    server.reply = () => [503, {}]
    await expect(renewLogin()).rejects.toThrow('503')
    expect(localStorage.getItem('refresh_token')).toBe('renewal')
  })

  it('ends it when the server says it is over', async () => {
    server.reply = () => [401, {}]
    expect(await renewLogin()).toBe(false)
    expect(localStorage.getItem('token')).toBeNull()
  })

  it('does not bring back a login that was idle for too long', async () => {
    server.reply = withRenewal
    localStorage.setItem('last-active', Date.now() - 31 * 60000)
    expect(await renewLogin()).toBe(false)
    expect(server.calls).toHaveLength(0)
  })

  it.each([[30, true], [15, false]])('in the installed app, with %s minutes chosen: stays logged in %s', async (minutes, stays) => {
    server.reply = withRenewal
    window.navigator.standalone = true
    localStorage.setItem('auto-logout-minutes', minutes)
    localStorage.setItem('last-active', Date.now() - 24 * 3600000)
    expect(await renewLogin()).toBe(stays)
    delete window.navigator.standalone
  })
})
