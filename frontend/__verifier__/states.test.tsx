import { afterEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import App from '../src/App'
import {
  ALL_ITEMS,
  ITEMS,
  SITES,
  alarmListCalls,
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

function detailHandler(call: { url: URL; method: string }) {
  if (/^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET') {
    const id = Number(call.url.pathname.split('/')[3])
    return jsonResponse(ALL_ITEMS[id])
  }
  return undefined
}

describe('加载 / 空 / 错误状态', () => {
  it('请求进行中显示加载中，响应后显示表格', async () => {
    let room: ReturnType<typeof deferred> | undefined
    installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') {
        room = deferred(call.init?.signal)
        return room.promise
      }
      const detail = detailHandler(call)
      if (detail) return detail
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush(2)
    expect(rootText()).toContain('加载中…')

    expect(room).toBeDefined()
    room!.resolve(jsonResponse(pageOf(ITEMS)))
    await flush()
    expect(rootText()).toContain('逆变器温度过高')
    expect(rootText()).not.toContain('加载中…')
  })

  it('空结果显示暂无告警与第 1 / 1 页', async () => {
    installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') return jsonResponse(pageOf([]))
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    expect(rootText()).toContain('暂无告警')
    expect(rootText()).toContain('第 1 / 1 页')
    expect((screen.getByRole('button', { name: '下一页' }) as HTMLButtonElement).disabled).toBe(true)
    expect((screen.getByRole('button', { name: '确认选中' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('列表失败显示加载失败，点击重试后恢复表格', async () => {
    let failedOnce = false
    const { calls } = installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') {
        if (!failedOnce) {
          failedOnce = true
          return jsonResponse({ detail: 'boom' }, 500)
        }
        return jsonResponse(pageOf(ITEMS))
      }
      const detail = detailHandler(call)
      if (detail) return detail
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    expect(rootText()).toContain('加载失败')
    const before = alarmListCalls(calls).length
    fireEvent.click(screen.getByRole('button', { name: '重试' }))
    await flush()
    expect(alarmListCalls(calls).length).toBe(before + 1)
    expect(rootText()).toContain('逆变器温度过高')
    expect(rootText()).not.toContain('加载失败')
  })
})
