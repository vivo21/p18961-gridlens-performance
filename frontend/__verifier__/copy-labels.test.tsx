import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import App from '../src/App'
import { ALL_ITEMS, COPY_ITEMS, SITES, flush, installFetch, jsonResponse, pageOf, rootText } from './helpers'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('中文文案与枚举标签', () => {
  it('级别与状态渲染中文标签，不显示英文枚举值或拉丁单词', async () => {
    installFetch((call) => {
      if (call.url.pathname === '/api/sites') return jsonResponse(SITES)
      if (call.url.pathname === '/api/alarms' && call.method === 'GET') return jsonResponse(pageOf(COPY_ITEMS))
      if (/^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET') {
        const id = Number(call.url.pathname.split('/')[3])
        return jsonResponse(ALL_ITEMS[id])
      }
      throw new Error(`unexpected request ${call.method} ${call.url.pathname}`)
    })

    render(<App />)
    await flush()
    const text = rootText()
    for (const label of ['严重', '警告', '提示', '待确认', '已确认', '已解决', '光伏运维告警中心', '告警编号', '发生时间']) {
      expect(text).toContain(label)
    }
    for (const item of COPY_ITEMS) {
      expect(text).toContain(item.message)
    }
    expect(text).not.toMatch(/\b(open|acked|resolved|critical|warning|info)\b/)
    expect(text).not.toMatch(/[A-Za-z]{4,}/)
    expect(screen.getByLabelText('站点')).toBeTruthy()
    expect(screen.getByLabelText('状态')).toBeTruthy()
    expect(screen.getByLabelText('级别')).toBeTruthy()
    expect(screen.getByLabelText('搜索告警内容或设备序列号')).toBeTruthy()
  })
})
