import axios from 'axios'
import { endLogin, renewalToken, saveLogin, wasIdleTooLong } from '../lib/session'
import { reportLoaded, reportProblem } from '../lib/loadProblems'

const api = axios.create({
  baseURL: '',  // Same address as the page. In development, Vite passes /api on to the server.
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  }
})

// A second tap on a slow connection sends the same change again while the first is still on its way.
// Both get the answer to the first, so nothing is saved twice.
const sending = new Map()
const send = axios.getAdapter(axios.defaults.adapter)

// Loading is safe to repeat, so a short interruption doesn't leave a page empty
const isInterruption = ({ code, response }) => code !== 'ERR_CANCELED' && (!response || [502, 503, 504].includes(response.status))
const sendAgainIfInterrupted = (config) => send(config).catch(async (error) => {
  if (!isInterruption(error)) throw error
  await new Promise(done => setTimeout(done, 1000))
  return send(config)
})

const fullUrl = ({ url, params }) => axios.getUri({ url, params })

api.defaults.adapter = (config) => {
  if (config.method === 'get') return sendAgainIfInterrupted(config)
  if (config.data instanceof FormData) return send(config)
  const key = [config.method, config.url, config.data].join(' ')
  if (!sending.has(key)) sending.set(key, send(config).finally(() => sending.delete(key)))
  return sending.get(key)
}

let renewal = null
/** Get a new token for the same login. False if the login has ended; fails if the server can't be reached. */
export const renewLogin = () => {
  if (!renewalToken() || wasIdleTooLong()) {
    endLogin()
    return Promise.resolve(false)
  }
  renewal ??= axios.post('/api/auth/refresh', { refresh_token: renewalToken() })
    .then(({ data }) => { saveLogin(data); return true })
    .catch((error) => {
      if (![400, 401, 404].includes(error.response?.status)) throw error
      endLogin()
      return false
    })
    .finally(() => { renewal = null })
  return renewal
}

// Request interceptor
api.interceptors.request.use(
  (config) => {
    // Without a limit, a page waits forever for an answer that got lost. The AI and exports may take longer.
    if (config.method === 'get' && !config.timeout && !/\/(ai|export|reports)\//.test(config.url)) config.timeout = 25000
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    // The server runs on UTC. It needs this to know which day it is for the user.
    config.headers['X-Timezone'] = Intl.DateTimeFormat().resolvedOptions().timeZone
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor
api.interceptors.response.use(
  (response) => {
    if (response.config.method === 'get') reportLoaded(fullUrl(response.config))
    return response
  },
  async (error) => {
    const { config, response } = error
    if (config?.method === 'get' && error.code !== 'ERR_CANCELED' && (!response || response.status >= 500 || response.status === 429)) reportProblem(fullUrl(config))
    if (response?.status !== 401) return Promise.reject(error)

    // Wrong passwords and codes answer 401 too, and those pages show the message themselves
    const isLoginRequest = ['/api/login', '/api/auth/verify-2fa', '/api/auth/google'].some(url => config.url.includes(url))
    if (isLoginRequest) return Promise.reject(error)

    // Tokens last an hour. Renew it and repeat the request, so nobody loses what they were typing.
    if (!config.isRepeat) {
      if (await renewLogin()) return api({ ...config, isRepeat: true })
    }
    if (window.location.pathname !== '/login') window.location.href = '/login'
    return Promise.reject(error)
  }
)

export default api
