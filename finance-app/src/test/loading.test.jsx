import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, renderHook } from '@testing-library/react'
import { loadPart } from '../lib/lazyPage'
import { forgetLoaded, forgetProblems, reportLoaded, reportProblem, useLoadProblem } from '../lib/loadProblems'

describe('loading a part of the site', () => {
  beforeEach(() => sessionStorage.clear())

  it('tries again after a short interruption', async () => {
    const load = vi.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValue('page')
    expect(await loadPart(load, { pause: 0 })).toBe('page')
  })

  it('reloads once when the files are gone after an update, and then gives up', async () => {
    const reload = vi.fn()
    const gone = () => Promise.reject(new Error('404'))
    loadPart(gone, { pause: 0, reload })
    await vi.waitFor(() => expect(reload).toHaveBeenCalledTimes(1))
    await expect(loadPart(gone, { pause: 0, reload })).rejects.toThrow('404')
    expect(reload).toHaveBeenCalledTimes(1)
  })
})

describe('data that could not be loaded', () => {
  afterEach(() => act(() => { forgetProblems(); forgetLoaded() }))

  it('counts until it loads, except for extras', () => {
    const { result } = renderHook(() => useLoadProblem())
    act(() => { reportProblem('/api/alerts'); reportProblem('/api/user/preferences') })
    expect(result.current).toBe(false)
    act(() => reportProblem('/api/accounts'))
    expect(result.current).toBe(true)
    act(() => reportLoaded('/api/accounts'))
    expect(result.current).toBe(false)
  })

  it('leaves the page alone when only an update of its data failed', () => {
    const { result } = renderHook(() => useLoadProblem())
    act(() => { reportLoaded('/api/dashboard?filter=all'); reportProblem('/api/dashboard?filter=all') })
    expect(result.current).toBe(false)
  })
})
