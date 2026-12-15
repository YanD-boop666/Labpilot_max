import { useEffect, useState } from 'react'
import { KIND_LABELS } from '../api/teacher'

type SessionEvent = {
  kind: string
  step_id: number | null
  step_title: string
  passed: boolean | null
  detail: string
  payload: Record<string, unknown>
  at: string
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
const SESSION_KEY = 'labpilot-session-v1'

function sessionId(): string {
  try {
    return localStorage.getItem(SESSION_KEY) ?? 'anonymous'
  } catch {
    return 'anonymous'
  }
}

function formatClock(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}:${String(date.getSeconds()).padStart(2, '0')}`
}

/** 学生侧过程记录：来自后端事件库，刷新页面也不会丢。 */
export function ActivityTimeline({ refreshKey }: { refreshKey: number }) {
  const [events, setEvents] = useState<SessionEvent[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    fetch(`${API_BASE}/session/events?limit=30`, { headers: { 'X-LabPilot-Session': sessionId() } })
      .then(async response => {
        const body = await response.json().catch(() => ({}))
        if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : '读取过程记录失败')
        return body as { events: SessionEvent[] }
      })
      .then(body => {
        if (!cancelled) {
          setEvents(body.events)
          setError('')
        }
      })
      .catch(cause => {
        if (!cancelled) setError(cause instanceof Error ? cause.message : '读取过程记录失败')
      })
    return () => { cancelled = true }
  }, [refreshKey])

  if (error) return <div className="activity-timeline"><span className="card-eyebrow">PROCESS LOG · 过程记录</span><p className="activity-empty">{error}</p></div>
  if (events.length === 0) {
    return <div className="activity-timeline">
      <span className="card-eyebrow">PROCESS LOG · 过程记录</span>
      <p className="activity-empty">还没有记录。运行一次代码或提交一次诊断后，这里会按时间列出。</p>
    </div>
  }

  return <div className="activity-timeline">
    <div className="activity-head">
      <span className="card-eyebrow">PROCESS LOG · 过程记录</span>
      <span className="activity-count">{events.length} 条{events.length > 6 ? ' · 可滚动' : ''}</span>
    </div>
    <ol className="activity-list">
      {events.map((event, index) => <li key={`${index}-${event.at}`} className={event.passed === false ? 'bad' : event.passed === true ? 'ok' : ''}>
        <span className="activity-dot" />
        <div>
          <strong>{KIND_LABELS[event.kind] ?? event.kind}{event.step_id ? ` · Step ${event.step_id}` : ''}</strong>
          <small>{event.detail || '—'}</small>
        </div>
        <time>{formatClock(event.at)}</time>
      </li>)}
    </ol>
  </div>
}
