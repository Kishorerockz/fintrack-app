import { useSyncExternalStore } from 'react'

/**
 * Which data could not be loaded for the open page. Without it, a page would show "No accounts yet" when the
 * server is away, as if everything was gone. services/api.js reports, MainLayout shows.
 */
let failed = new Set()
const loadedAt = new Map()
const listeners = new Set()
const change = (next) => {
  failed = next
  listeners.forEach(listener => listener())
}

// Extras: a page is still useful without them, or shows the problem itself
const EXTRAS = [
  /^\/api\/(check_auth|alerts|push|search|exchange-rates|currencies|chat|ai\/)/,
  /^\/api\/user\/(preferences|api-key|account-stats|export|categories)/,
  /^\/api\/(expenses\/templates|workspaces\/\d+\/members|export|reports|predictions|forecast|smart)/
]

// React Query keeps these for 5 minutes, so a failed update still shows the last known data
const KEPT = /^\/api\/(dashboard|expenses|budget|accounts|income|transactions|savings|recurring-expenses|emis|category-budgets)\b/
const isKept = (url) => KEPT.test(url) && Date.now() - loadedAt.get(url) < 5 * 60 * 1000

/** Hide the page behind "Could not load this page", for data it can't do without */
export const showProblem = (url) => { if (!failed.has(url)) change(new Set(failed).add(url)) }

export const reportProblem = (url) => {
  if (!EXTRAS.some(extra => extra.test(url)) && !isKept(url)) showProblem(url)
}

export const reportLoaded = (url) => {
  loadedAt.set(url, Date.now())
  if (!failed.has(url)) return
  const next = new Set(failed)
  next.delete(url)
  change(next)
}

/** After another user logs in, nothing is kept */
export const forgetLoaded = () => loadedAt.clear()

export const forgetProblems = () => { if (failed.size) change(new Set()) }

export const useLoadProblem = () => useSyncExternalStore(
  (listener) => { listeners.add(listener); return () => listeners.delete(listener) },
  () => failed.size > 0
)
