import { afterEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import App from '../src/App'
import {
  ALL_ITEMS,
  ITEMS,
  ITEM_101,
  SITES,
  alarmListCalls,
  expectSummaryCounts,
  flush,
  installFetch,
  jsonResponse,
  pageOf,
  summaryRegionText,
} from './helpers'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('汇总区数值', () => {
  it('三个汇总数值分别显示列表响应 summary 的 open / acked / resolved', async () => {
    installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') {
        // Deliberately different from the per-item counts of this page (1/1/0)
        // so a UI that counts the loaded rows cannot pass.
        return jsonResponse(pageOf(ITEMS, { total: 42, total_pages: 3, summary: { open: 7, acked: 3, resolved: 5 } }))
      }
      if (/^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET') {
        const id = Number(call.url.pathname.split('/')[3])
        return jsonResponse(ALL_ITEMS[id])
      }
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    expectSummaryCounts(summaryRegionText(), { open: 7, acked: 3, resolved: 5 })
  })

  it('筛选变化后用新响应的 summary 更新汇总区（而非沿用旧值或按行计算）', async () => {
    const { calls } = installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') {
        if (call.url.searchParams.get('status') === 'open') {
          return jsonResponse(
            pageOf([ITEM_101], { total: 1, total_pages: 1, summary: { open: 1, acked: 4, resolved: 5 } }),
          )
        }
        return jsonResponse(pageOf(ITEMS, { total: 42, total_pages: 3, summary: { open: 7, acked: 3, resolved: 5 } }))
      }
      if (/^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET') {
        const id = Number(call.url.pathname.split('/')[3])
        return jsonResponse(ALL_ITEMS[id])
      }
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    expectSummaryCounts(summaryRegionText(), { open: 7, acked: 3, resolved: 5 })

    fireEvent.change(screen.getByLabelText('状态'), { target: { value: 'open' } })
    await flush()
    const lists = alarmListCalls(calls)
    expect(lists[lists.length - 1].url.searchParams.get('status')).toBe('open')
    expectSummaryCounts(summaryRegionText(), { open: 1, acked: 4, resolved: 5 })
  })
})
