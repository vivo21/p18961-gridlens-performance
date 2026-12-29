import { afterEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import App from '../src/App'
import {
  ALL_ITEMS,
  ITEMS,
  ITEM_PAGE2,
  SITES,
  alarmListCalls,
  effectivePage,
  effectivePageSize,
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

describe('筛选与翻页', () => {
  it('翻页携带 page，筛选变化重置页码并同步查询参数', async () => {
    const { calls } = installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') {
        const pageNumber = Number(call.url.searchParams.get('page') ?? '1')
        if (pageNumber === 2) {
          return jsonResponse(pageOf([ITEM_PAGE2], { page: 2, total: 25, total_pages: 3, summary: { open: 2, acked: 1, resolved: 0 } }))
        }
        return jsonResponse(pageOf(ITEMS, { total: 25, total_pages: 3, summary: { open: 2, acked: 1, resolved: 0 } }))
      }
      if (/^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET') {
        const id = Number(call.url.pathname.split('/')[3])
        return jsonResponse(ALL_ITEMS[id])
      }
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    expect(rootText()).toContain('第 1 / 3 页')
    const previous = screen.getByRole('button', { name: '上一页' }) as HTMLButtonElement
    const next = screen.getByRole('button', { name: '下一页' }) as HTMLButtonElement
    expect(previous.disabled).toBe(true)
    expect(next.disabled).toBe(false)

    fireEvent.click(next)
    await flush()
    let lists = alarmListCalls(calls)
    expect(lists[lists.length - 1].url.searchParams.get('page')).toBe('2')
    expect(rootText()).toContain('第二页告警')
    expect(rootText()).toContain('第 2 / 3 页')
    expect((screen.getByRole('button', { name: '上一页' }) as HTMLButtonElement).disabled).toBe(false)

    fireEvent.change(screen.getByLabelText('状态'), { target: { value: 'open' } })
    await flush()
    lists = alarmListCalls(calls)
    let last = lists[lists.length - 1].url.searchParams
    expect(last.get('status')).toBe('open')
    expect(effectivePage(lists[lists.length - 1])).toBe('1')
    expect(effectivePageSize(lists[lists.length - 1])).toBe('20')
    expect(rootText()).toContain('第 1 / 3 页')

    fireEvent.change(screen.getByLabelText('级别'), { target: { value: 'critical' } })
    await flush()
    lists = alarmListCalls(calls)
    last = lists[lists.length - 1].url.searchParams
    expect(last.get('severity')).toBe('critical')
    expect(last.get('status')).toBe('open')
    expect(effectivePage(lists[lists.length - 1])).toBe('1')

    fireEvent.change(screen.getByLabelText('站点'), { target: { value: '2' } })
    await flush()
    lists = alarmListCalls(calls)
    last = lists[lists.length - 1].url.searchParams
    expect(last.get('site_id')).toBe('2')
    expect(last.get('severity')).toBe('critical')
    expect(last.get('status')).toBe('open')
    expect(effectivePage(lists[lists.length - 1])).toBe('1')
  })
})
