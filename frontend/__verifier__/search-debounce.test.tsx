import { afterEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'
import App from '../src/App'
import {
  ALL_ITEMS,
  ITEMS,
  SITES,
  alarmListCalls,
  effectivePage,
  effectivePageSize,
  flush,
  installFetch,
  jsonResponse,
  pageOf,
} from './helpers'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('搜索防抖', () => {
  it('连续输入只在停止 300 毫秒后发出一次告警列表请求，参数为最后输入', async () => {
    vi.useFakeTimers()
    const { calls } = installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') return jsonResponse(pageOf(ITEMS))
      if (/^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET') {
        const id = Number(call.url.pathname.split('/')[3])
        return jsonResponse(ALL_ITEMS[id])
      }
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    expect(alarmListCalls(calls)).toHaveLength(1)

    const input = screen.getByLabelText('搜索告警内容或设备序列号')
    const type = (value: string) => {
      act(() => {
        fireEvent.change(input, { target: { value } })
      })
    }

    type('风')
    act(() => { vi.advanceTimersByTime(150) })
    type('风机')
    act(() => { vi.advanceTimersByTime(150) })
    type('风机转速')
    act(() => { vi.advanceTimersByTime(299) })
    await flush()
    expect(alarmListCalls(calls)).toHaveLength(1)

    act(() => { vi.advanceTimersByTime(1) })
    await flush()

    const lists = alarmListCalls(calls)
    expect(lists).toHaveLength(2)
    expect(lists[1].url.searchParams.get('q')).toBe('风机转速')
    expect(effectivePage(lists[1])).toBe('1')
    expect(effectivePageSize(lists[1])).toBe('20')
  })
})
