import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import App from '../src/App'
import {
  ALL_ITEMS,
  ITEMS,
  SITES,
  alarmListCalls,
  detailCalls,
  effectivePage,
  effectivePageSize,
  expectSummaryCounts,
  flush,
  installFetch,
  jsonResponse,
  pageOf,
  rootText,
  summaryRegionText,
} from './helpers'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('首屏加载', () => {
  it('只发出站点与告警列表各一次请求，不为每行再取详情，并渲染中文表格', async () => {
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
    expect(calls.filter((call) => call.url.pathname === '/api/sites')).toHaveLength(1)
    expect(detailCalls(calls)).toHaveLength(0)
    expect(calls).toHaveLength(2)

    const firstList = alarmListCalls(calls)[0]
    expect(effectivePage(firstList)).toBe('1')
    expect(effectivePageSize(firstList)).toBe('20')
    expectSummaryCounts(summaryRegionText(), { open: 1, acked: 1, resolved: 0 })

    expect(rootText()).toContain('光伏运维告警中心')
    const table = screen.getByRole('table')
    const rows = within(table).getAllByRole('row')
    expect(rows).toHaveLength(3)
    expect(rows[0].textContent).toContain('告警编号')
    expect(rows[0].textContent).toContain('站点')
    expect(rows[0].textContent).toContain('状态')
    expect(rows[1].textContent).toContain('逆变器温度过高')
    expect(rows[1].textContent).toContain('青岚光伏站')
    expect(rows[1].textContent).toContain('SN-0001')
    expect(rows[1].textContent).toContain('严重')
    expect(rows[1].textContent).toContain('待确认')
    expect(rows[2].textContent).toContain('风机转速超限')
    expect(rows[2].textContent).toContain('已确认')

    const button = screen.getByRole('button', { name: '确认选中' }) as HTMLButtonElement
    expect(button.disabled).toBe(true)
    expect(rootText()).not.toMatch(/[A-Za-z]{4,}/)
  })
})
