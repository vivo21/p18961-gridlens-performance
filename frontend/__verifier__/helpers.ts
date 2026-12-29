import { expect, vi } from 'vitest'
import { act, screen } from '@testing-library/react'
import type { AlarmItem, AlarmPage, AckBatchResponse, Site } from '../src/types'

export const SITES: Site[] = [
  { id: 1, name: '青岚光伏站', region: '华东', device_count: 2, open_alarm_count: 1, latest_power_w: 1580 },
  { id: 2, name: '赤沙光伏站', region: '西北', device_count: 1, open_alarm_count: 0, latest_power_w: 920 },
]

function baseItem(partial: Partial<AlarmItem> & Pick<AlarmItem, 'id' | 'severity' | 'status' | 'message'>): AlarmItem {
  return {
    site_id: 1,
    site_name: '青岚光伏站',
    device_id: 1,
    device_serial: 'SN-0001',
    code: 'E-100',
    opened_at: '2026-01-02T10:00:00Z',
    acked_at: null,
    ...partial,
  }
}

export const ITEM_101: AlarmItem = baseItem({
  id: 101,
  severity: 'critical',
  status: 'open',
  message: '逆变器温度过高',
})

export const ITEM_102: AlarmItem = baseItem({
  id: 102,
  severity: 'warning',
  status: 'acked',
  message: '风机转速超限',
  site_id: 2,
  site_name: '赤沙光伏站',
  device_id: 3,
  device_serial: 'SN-0003',
  opened_at: '2026-01-02T09:00:00Z',
  acked_at: '2026-01-02T11:00:00Z',
})

export const ITEMS: AlarmItem[] = [ITEM_101, ITEM_102]

export const ITEM_PAGE2: AlarmItem = baseItem({
  id: 103,
  severity: 'info',
  status: 'open',
  message: '第二页告警',
  opened_at: '2026-01-01T08:00:00Z',
})

export const ITEM_ALPHA: AlarmItem = baseItem({
  id: 201,
  severity: 'warning',
  status: 'open',
  message: '阿尔法告警',
})

export const ITEM_BETA: AlarmItem = baseItem({
  id: 202,
  severity: 'critical',
  status: 'open',
  message: '贝塔告警',
})

export const COPY_ITEMS: AlarmItem[] = [
  baseItem({ id: 301, severity: 'critical', status: 'open', message: '严重待确认告警' }),
  baseItem({ id: 302, severity: 'warning', status: 'acked', message: '警告已确认告警', acked_at: '2026-01-02T11:00:00Z' }),
  baseItem({ id: 303, severity: 'info', status: 'resolved', message: '提示已解决告警', acked_at: '2026-01-02T12:00:00Z' }),
]

export const ALL_ITEMS: Record<number, AlarmItem> = Object.fromEntries(
  [...ITEMS, ITEM_PAGE2, ITEM_ALPHA, ITEM_BETA, ...COPY_ITEMS].map((item) => [item.id, item]),
)

export function pageOf(items: AlarmItem[], overrides: Partial<AlarmPage> = {}): AlarmPage {
  const summary = { open: 0, acked: 0, resolved: 0 }
  for (const item of items) summary[item.status] += 1
  return {
    items,
    page: 1,
    page_size: 20,
    total: items.length,
    total_pages: items.length === 0 ? 0 : Math.ceil(items.length / 20),
    summary,
    ...overrides,
  }
}

export function jsonResponse(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
    text: async () => JSON.stringify(data),
  } as unknown as Response
}

export interface Call {
  url: URL
  method: string
  body: unknown
  init: RequestInit | undefined
}

export function parseCall(input: unknown, init?: RequestInit): Call {
  let raw: string
  if (typeof input === 'string') raw = input
  else if (input instanceof URL) raw = input.toString()
  else raw = String((input as { url?: string }).url ?? input)
  const url = new URL(raw, 'http://localhost')
  let body: unknown = undefined
  if (init?.body) {
    try {
      body = JSON.parse(String(init.body))
    } catch {
      body = init.body
    }
  }
  return { url, method: (init?.method ?? 'GET').toUpperCase(), body, init }
}

export function installFetch(handler: (call: Call) => Response | Promise<Response>) {
  const calls: Call[] = []
  const fetchMock = vi.fn((input: unknown, init?: RequestInit) => {
    const call = parseCall(input, init)
    calls.push(call)
    return Promise.resolve(handler(call))
  })
  vi.stubGlobal('fetch', fetchMock)
  return { calls, fetchMock }
}

export function alarmListCalls(calls: Call[]): Call[] {
  return calls.filter((call) => call.url.pathname === '/api/alarms' && call.method === 'GET')
}

// The server defaults are page=1 and page_size=20 (TASK.md §4.3). A client is
// free to omit parameters whose value equals the server default.
export function effectivePage(call: Call): string {
  return call.url.searchParams.get('page') ?? '1'
}

export function effectivePageSize(call: Call): string {
  return call.url.searchParams.get('page_size') ?? '20'
}

export function summaryRegionText(): string {
  const region = screen.getByRole('region', { name: '告警汇总' })
  return region.textContent ?? ''
}

export function expectSummaryCounts(
  text: string,
  expected: { open: number; acked: number; resolved: number },
): void {
  const entries: [string, number][] = [
    ['待确认', expected.open],
    ['已确认', expected.acked],
    ['已解决', expected.resolved],
  ]
  for (const [label, value] of entries) {
    const pattern = new RegExp(label + '\\s*[:：]?\\s*' + value + '(?!\\d)')
    expect(pattern.test(text), `汇总区应显示「${label} ${value}」，实际文本：${text}`).toBe(true)
  }
}

export function detailCalls(calls: Call[]): Call[] {
  return calls.filter((call) => /^\/api\/alarms\/\d+$/.test(call.url.pathname) && call.method === 'GET')
}

export interface Deferred {
  promise: Promise<Response>
  resolve: (response: Response) => void
  reject: (error: unknown) => void
}

export function deferred(signal?: AbortSignal | null): Deferred {
  let resolveFn: (response: Response) => void = () => undefined
  let rejectFn: (error: unknown) => void = () => undefined
  const promise = new Promise<Response>((resolve, reject) => {
    resolveFn = resolve
    rejectFn = reject
    if (signal) {
      if (signal.aborted) reject(new DOMException('Aborted', 'AbortError'))
      else
        signal.addEventListener('abort', () => {
          reject(new DOMException('Aborted', 'AbortError'))
        })
    }
  })
  // Avoid unhandled rejections when the application aborts and has already
  // attached its own catch handler through await.
  promise.catch(() => undefined)
  return { promise, resolve: resolveFn, reject: rejectFn }
}

export async function flush(rounds = 8): Promise<void> {
  await act(async () => {
    for (let index = 0; index < rounds; index += 1) {
      await Promise.resolve()
    }
  })
}

export function rootText(): string {
  return document.getElementById('root')?.textContent ?? document.body.textContent ?? ''
}

export function ackBatchResponse(updated: AlarmItem[]): AckBatchResponse {
  return { updated, updated_count: updated.length, skipped_ids: [], not_found_ids: [] }
}
