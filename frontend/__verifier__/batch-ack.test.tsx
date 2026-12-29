import { afterEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import App from '../src/App'
import {
  ALL_ITEMS,
  ITEMS,
  ITEM_101,
  SITES,
  ackBatchResponse,
  alarmListCalls,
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

function acked101() {
  return { ...ITEM_101, status: 'acked' as const, acked_at: '2026-01-03T00:00:00Z' }
}

describe('批量确认', () => {
  it('只发一次批量确认请求，就地更新行与反馈，不重拉列表', async () => {
    const { calls } = installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') return jsonResponse(pageOf(ITEMS))
      if (call.url.pathname === '/api/alarms/ack' && call.method === 'POST') return jsonResponse(ackBatchResponse([acked101()]))
      if (/^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET') {
        const id = Number(call.url.pathname.split('/')[3])
        return jsonResponse(ALL_ITEMS[id])
      }
      if (/^\/api\/alarms\/\d+\/ack$/.test(call.url.pathname) && call.method === 'POST') return jsonResponse(acked101())
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    const before = alarmListCalls(calls).length

    fireEvent.click(screen.getByLabelText('选择告警 101'))
    const button = screen.getByRole('button', { name: '确认选中' }) as HTMLButtonElement
    expect(button.disabled).toBe(false)
    fireEvent.click(button)
    await flush()

    const batchPosts = calls.filter((call) => call.method === 'POST' && call.url.pathname === '/api/alarms/ack')
    const singlePosts = calls.filter((call) => call.method === 'POST' && /^\/api\/alarms\/\d+\/ack$/.test(call.url.pathname))
    expect(batchPosts).toHaveLength(1)
    expect(singlePosts).toHaveLength(0)
    expect(batchPosts[0].body).toEqual({ ids: [101] })
    expect(alarmListCalls(calls).length).toBe(before)
    expect(rootText()).toContain('已确认 1 条告警')

    const row = screen.getByLabelText('选择告警 101').closest('tr') as HTMLTableRowElement
    expect(row.textContent).toContain('已确认')
    expect(row.textContent).not.toContain('待确认')
    expect((screen.getByLabelText('选择告警 101') as HTMLInputElement).checked).toBe(false)
  })

  it('确认失败时提示失败、保留行状态与勾选，且仍只发一次批量请求', async () => {
    const { calls } = installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') return jsonResponse(pageOf(ITEMS))
      if (call.url.pathname === '/api/alarms/ack' && call.method === 'POST') return jsonResponse({ detail: 'boom' }, 500)
      if (/^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET') {
        const id = Number(call.url.pathname.split('/')[3])
        return jsonResponse(ALL_ITEMS[id])
      }
      if (/^\/api\/alarms\/\d+\/ack$/.test(call.url.pathname) && call.method === 'POST') return jsonResponse({ detail: 'boom' }, 500)
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    fireEvent.click(screen.getByLabelText('选择告警 101'))
    fireEvent.click(screen.getByRole('button', { name: '确认选中' }))
    await flush()

    const batchPosts = calls.filter((call) => call.method === 'POST' && call.url.pathname === '/api/alarms/ack')
    const singlePosts = calls.filter((call) => call.method === 'POST' && /^\/api\/alarms\/\d+\/ack$/.test(call.url.pathname))
    expect(batchPosts).toHaveLength(1)
    expect(singlePosts).toHaveLength(0)
    expect(rootText()).toContain('确认失败，请重试')
    const row = screen.getByLabelText('选择告警 101').closest('tr') as HTMLTableRowElement
    expect(row.textContent).toContain('待确认')
    expect((screen.getByLabelText('选择告警 101') as HTMLInputElement).checked).toBe(true)
  })
})
