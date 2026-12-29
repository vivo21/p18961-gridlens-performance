import { afterEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'
import App from '../src/App'
import {
  ALL_ITEMS,
  ITEMS,
  ITEM_ALPHA,
  ITEM_BETA,
  SITES,
  type Call,
  type Deferred,
  deferred,
  flush,
  installFetch,
  jsonResponse,
  pageOf,
  rootText,
} from './helpers'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('过期响应', () => {
  it('较早请求的响应晚到时不会覆盖较新查询的结果', async () => {
    vi.useFakeTimers()
    const pending: { call: Call; room: Deferred }[] = []
    let listRequestCount = 0
    installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') {
        listRequestCount += 1
        if (listRequestCount === 1) return jsonResponse(pageOf(ITEMS))
        const room = deferred(call.init?.signal)
        pending.push({ call, room })
        return room.promise
      }
      if (/^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET') {
        const id = Number(call.url.pathname.split('/')[3])
        return jsonResponse(ALL_ITEMS[id])
      }
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    expect(rootText()).toContain('逆变器温度过高')

    const input = screen.getByLabelText('搜索告警内容或设备序列号')
    act(() => {
      fireEvent.change(input, { target: { value: 'alpha' } })
    })
    act(() => { vi.advanceTimersByTime(300) })
    await flush()
    act(() => {
      fireEvent.change(input, { target: { value: 'beta' } })
    })
    act(() => { vi.advanceTimersByTime(300) })
    await flush()

    expect(pending).toHaveLength(2)
    expect(pending[0].call.url.searchParams.get('q')).toBe('alpha')
    expect(pending[1].call.url.searchParams.get('q')).toBe('beta')

    pending[1].room.resolve(jsonResponse(pageOf([ITEM_BETA])))
    await flush()
    expect(rootText()).toContain('贝塔告警')

    pending[0].room.resolve(jsonResponse(pageOf([ITEM_ALPHA])))
    await flush()
    expect(rootText()).toContain('贝塔告警')
    expect(rootText()).not.toContain('阿尔法告警')
  })
})
