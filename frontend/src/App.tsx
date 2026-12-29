import { useEffect, useReducer, useRef } from 'react'
import { ackBatch, fetchAlarms, fetchSites } from './api'
import type { AlarmItem, AlarmSummary, Site } from './types'

const PAGE_SIZE = 20

const SEVERITY_LABELS: Record<string, string> = {
  critical: '严重',
  warning: '警告',
  info: '提示',
}

const STATUS_LABELS: Record<string, string> = {
  open: '待确认',
  acked: '已确认',
  resolved: '已解决',
}

interface State {
  sites: Site[]
  items: AlarmItem[]
  summary: AlarmSummary
  page: number
  totalPages: number
  siteId: string
  status: string
  severity: string
  q: string
  debouncedQ: string
  loading: boolean
  error: boolean
  selected: number[]
  feedback: string
  busy: boolean
  reload: number
}

const INITIAL: State = {
  sites: [],
  items: [],
  summary: { open: 0, acked: 0, resolved: 0 },
  page: 1,
  totalPages: 0,
  siteId: '',
  status: '',
  severity: '',
  q: '',
  debouncedQ: '',
  loading: false,
  error: false,
  selected: [],
  feedback: '',
  busy: false,
  reload: 0,
}

type Action =
  | { type: 'sites'; sites: Site[] }
  | { type: 'queryStart' }
  | { type: 'querySuccess'; items: AlarmItem[]; summary: AlarmSummary; totalPages: number }
  | { type: 'queryError' }
  | { type: 'field'; field: 'siteId' | 'status' | 'severity'; value: string }
  | { type: 'search'; value: string }
  | { type: 'debounced'; value: string }
  | { type: 'toggle'; id: number }
  | { type: 'ackStart' }
  | { type: 'ackDone'; updated: AlarmItem[]; count: number }
  | { type: 'ackFail' }
  | { type: 'retry' }
  | { type: 'setPage'; page: number }

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'sites':
      return { ...state, sites: action.sites }
    case 'queryStart':
      return { ...state, loading: true, error: false }
    case 'querySuccess':
      return {
        ...state,
        items: action.items,
        summary: action.summary,
        totalPages: action.totalPages,
        loading: false,
      }
    case 'queryError':
      return { ...state, loading: false, error: true }
    case 'field':
      return { ...state, [action.field]: action.value, page: 1 }
    case 'search':
      return { ...state, q: action.value }
    case 'debounced':
      return { ...state, debouncedQ: action.value, page: 1 }
    case 'toggle':
      return {
        ...state,
        selected: state.selected.includes(action.id)
          ? state.selected.filter((value) => value !== action.id)
          : [...state.selected, action.id],
      }
    case 'ackStart':
      return { ...state, busy: true, feedback: '' }
    case 'ackDone': {
      const byId = new Map(action.updated.map((item) => [item.id, item]))
      return {
        ...state,
        busy: false,
        items: state.items.map((item) => byId.get(item.id) ?? item),
        summary: {
          open: Math.max(0, state.summary.open - action.count),
          acked: state.summary.acked + action.count,
          resolved: state.summary.resolved,
        },
        selected: [],
        feedback: `已确认 ${action.count} 条告警`,
      }
    }
    case 'ackFail':
      return { ...state, busy: false, feedback: '确认失败，请重试' }
    case 'retry':
      return { ...state, reload: state.reload + 1 }
    case 'setPage':
      return { ...state, page: action.page }
    default:
      return state
  }
}

export default function App() {
  const [state, dispatch] = useReducer(reducer, INITIAL)
  const seqRef = useRef(0)
  const timerRef = useRef<number | null>(null)

  useEffect(() => {
    fetchSites()
      .then((data) => dispatch({ type: 'sites', sites: data }))
      .catch(() => undefined)
  }, [])

  useEffect(
    () => () => {
      if (timerRef.current !== null) window.clearTimeout(timerRef.current)
    },
    [],
  )

  useEffect(() => {
    const seq = (seqRef.current += 1)
    dispatch({ type: 'queryStart' })
    fetchAlarms(
      {
        siteId: state.siteId ? Number(state.siteId) : undefined,
        status: state.status || undefined,
        severity: state.severity || undefined,
        q: state.debouncedQ || undefined,
        page: state.page,
        pageSize: PAGE_SIZE,
      },
      undefined,
    )
      .then((data) => {
        if (seq !== seqRef.current) return
        dispatch({
          type: 'querySuccess',
          items: data.items,
          summary: data.summary,
          totalPages: data.total_pages,
        })
      })
      .catch(() => {
        if (seq !== seqRef.current) return
        dispatch({ type: 'queryError' })
      })
  }, [state.siteId, state.status, state.severity, state.debouncedQ, state.page, state.reload])

  function handleSearch(value: string) {
    dispatch({ type: 'search', value })
    if (timerRef.current !== null) window.clearTimeout(timerRef.current)
    timerRef.current = window.setTimeout(() => {
      timerRef.current = null
      dispatch({ type: 'debounced', value })
    }, 300)
  }

  async function handleAck() {
    if (state.selected.length === 0 || state.busy) return
    dispatch({ type: 'ackStart' })
    const ids = [...state.selected].sort((a, b) => a - b)
    try {
      const result = await ackBatch(ids)
      dispatch({ type: 'ackDone', updated: result.updated, count: result.updated_count })
    } catch {
      dispatch({ type: 'ackFail' })
    }
  }

  const maxPage = Math.max(state.totalPages, 1)

  return (
    <main className="app">
      <h1>光伏运维告警中心</h1>

      <section className="filters" aria-label="筛选条件">
        <select
          aria-label="站点"
          value={state.siteId}
          onChange={(event) => dispatch({ type: 'field', field: 'siteId', value: event.target.value })}
        >
          <option value="">全部站点</option>
          {state.sites.map((site) => (
            <option key={site.id} value={String(site.id)}>
              {site.name}
            </option>
          ))}
        </select>
        <select
          aria-label="状态"
          value={state.status}
          onChange={(event) => dispatch({ type: 'field', field: 'status', value: event.target.value })}
        >
          <option value="">全部状态</option>
          <option value="open">待确认</option>
          <option value="acked">已确认</option>
          <option value="resolved">已解决</option>
        </select>
        <select
          aria-label="级别"
          value={state.severity}
          onChange={(event) => dispatch({ type: 'field', field: 'severity', value: event.target.value })}
        >
          <option value="">全部级别</option>
          <option value="critical">严重</option>
          <option value="warning">警告</option>
          <option value="info">提示</option>
        </select>
        <input
          aria-label="搜索告警内容或设备序列号"
          value={state.q}
          onChange={(event) => handleSearch(event.target.value)}
        />
      </section>

      <section className="summary" aria-label="告警汇总">
        <div><span>待确认</span><strong>{state.summary.open}</strong></div>
        <div><span>已确认</span><strong>{state.summary.acked}</strong></div>
        <div><span>已解决</span><strong>{state.summary.resolved}</strong></div>
      </section>

      <section className="toolbar">
        <button type="button" onClick={handleAck} disabled={state.selected.length === 0 || state.busy}>
          确认选中
        </button>
        <span role="status" className="feedback">{state.feedback}</span>
      </section>

      {state.loading ? (
        <p className="state">加载中…</p>
      ) : state.error ? (
        <div className="state">
          <p>加载失败</p>
          <button type="button" onClick={() => dispatch({ type: 'retry' })}>
            重试
          </button>
        </div>
      ) : state.items.length === 0 ? (
        <p className="state">暂无告警</p>
      ) : (
        <table className="alarms">
          <thead>
            <tr>
              <th>选择</th>
              <th>告警编号</th>
              <th>站点</th>
              <th>设备</th>
              <th>级别</th>
              <th>内容</th>
              <th>状态</th>
              <th>发生时间</th>
            </tr>
          </thead>
          <tbody>
            {state.items.map((item) => (
              <tr key={item.id}>
                <td>
                  <input
                    type="checkbox"
                    aria-label={`选择告警 ${item.id}`}
                    checked={state.selected.includes(item.id)}
                    onChange={() => dispatch({ type: 'toggle', id: item.id })}
                  />
                </td>
                <td>{item.id}</td>
                <td>{item.site_name}</td>
                <td>{item.device_serial}</td>
                <td>{SEVERITY_LABELS[item.severity]}</td>
                <td>{item.message}</td>
                <td>{STATUS_LABELS[item.status]}</td>
                <td>{item.opened_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <nav className="pager" aria-label="分页">
        <button
          type="button"
          onClick={() => dispatch({ type: 'setPage', page: Math.max(1, state.page - 1) })}
          disabled={state.page <= 1}
        >
          上一页
        </button>
        <span>第 {state.page} / {maxPage} 页</span>
        <button
          type="button"
          onClick={() => dispatch({ type: 'setPage', page: state.page + 1 })}
          disabled={state.page >= maxPage}
        >
          下一页
        </button>
      </nav>
    </main>
  )
}
