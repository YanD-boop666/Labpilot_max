import { useEffect, useState } from 'react'
import { KIND_LABELS, fetchOverview, fetchSession, type TeacherEvent, type TeacherOverview, type TeacherSessionDetail } from '../api/teacher'

function formatAt(value: string): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value.slice(0, 16).replace('T', ' ')
  return `${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')} ${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

function shortId(id: string): string {
  return id.length > 16 ? `${id.slice(0, 14)}…` : id
}

/** 教师视图：班级整体情况 + 需要干预的会话 + 单会话过程留痕。 */
export function TeacherPage() {
  const [overview, setOverview] = useState<TeacherOverview | null>(null)
  const [error, setError] = useState('')
  const [detail, setDetail] = useState<TeacherSessionDetail | null>(null)
  const [detailBusy, setDetailBusy] = useState(false)

  const load = () => {
    setError('')
    fetchOverview()
      .then(setOverview)
      .catch(cause => setError(cause instanceof Error ? cause.message : '读取教师数据失败。'))
  }

  useEffect(load, [])

  const openSession = async (sessionId: string) => {
    if (detail?.session_id === sessionId) {
      setDetail(null)
      return
    }
    setDetailBusy(true)
    setError('')
    try {
      setDetail(await fetchSession(sessionId))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '读取会话详情失败。')
    } finally {
      setDetailBusy(false)
    }
  }

  const maxProblem = overview?.top_problems[0]?.count ?? 0

  return <div className="page-container teacher-page">
    <div className="teacher-head">
      <div>
        <span className="section-kicker">TEACHER VIEW · 过程留痕</span>
        <h1>教师视图</h1>
        <p className="teacher-lead">
          按浏览器会话聚合的过程数据，用于发现"谁卡住了、卡在哪一类问题"。只记录动作与结果指纹，<b>不保存代码正文与个人信息</b>。
        </p>
      </div>
      <button className="button secondary small" onClick={load}>刷新数据</button>
    </div>

    {error && <p className="agent-error" role="alert">{error}</p>}

    {!overview && !error && <p className="teacher-empty">正在读取本机事件库…</p>}

    {overview && overview.events === 0 && <div className="teacher-empty panel">
      <strong>还没有过程数据</strong>
      <p>去做一次实验（工作台里点「运行并核验断言」）后，这里就会出现真实记录。</p>
    </div>}

    {overview && overview.events > 0 && <>
      <div className="teacher-stats">
        <div className="teacher-stat"><span>会话数</span><strong>{overview.sessions}</strong><small>本次部署内使用过的浏览器</small></div>
        <div className="teacher-stat"><span>运行核验</span><strong>{overview.evidence_runs}</strong><small>通过 {overview.evidence_passed} 次</small></div>
        <div className="teacher-stat"><span>证据通过率</span><strong>{overview.evidence_pass_rate}<i>%</i></strong><small>断言全部通过的比例</small></div>
        <div className="teacher-stat"><span>诊断 / 提示</span><strong>{overview.diagnoses}<i> / </i>{overview.hints}</strong><small>提示越少说明独立性越好</small></div>
      </div>

      <div className="teacher-grid">
        <section className="panel teacher-panel">
          <div className="panel-label">常见问题分布 · Top {overview.top_problems.length}</div>
          {overview.top_problems.length === 0
            ? <p className="teacher-empty">还没有诊断记录。</p>
            : <div className="teacher-problems">
              {overview.top_problems.map(item => <div key={item.problem} className="teacher-problem">
                <div className="teacher-problem-head"><strong>{KIND_LABELS[item.problem] ?? item.problem}</strong><span>{item.count} 次</span></div>
                <div className="teacher-problem-track"><span style={{ width: `${maxProblem ? Math.round(item.count / maxProblem * 100) : 0}%` }} /></div>
              </div>)}
            </div>}
        </section>

        <section className="panel teacher-panel">
          <div className="panel-label">最近活跃会话</div>
          <table className="teacher-table">
            <thead><tr><th>会话</th><th>事件</th><th>已验收</th><th>通过率</th><th>诊断</th><th>最后动作</th></tr></thead>
            <tbody>
              {overview.recent_sessions.map(item => <tr
                key={item.session_id}
                className={detail?.session_id === item.session_id ? 'active' : ''}
                onClick={() => void openSession(item.session_id)}
              >
                <td title={item.session_id}>{shortId(item.session_id)}</td>
                <td>{item.events}</td>
                <td>{item.summary.verified_steps.length > 0 ? `Step ${item.summary.verified_steps.join('/')}` : '—'}</td>
                <td>{item.summary.evidence_pass_rate}%</td>
                <td>{item.summary.diagnoses}</td>
                <td className="teacher-table-time">{formatAt(item.summary.last_at || item.last_seen)}</td>
              </tr>)}
            </tbody>
          </table>
          <p className="teacher-hint">点击任意一行查看该会话的过程时间线。</p>
        </section>
      </div>

      {detailBusy && <p className="teacher-empty">正在读取会话详情…</p>}
      {detail && <section className="panel teacher-panel teacher-detail">
        <div className="panel-label">会话 {shortId(detail.session_id)} · 过程时间线（{detail.events.length} 条）</div>
        <ol className="teacher-timeline">
          {detail.events.map((event: TeacherEvent, index: number) => <li key={`${index}-${event.at}`} className={event.passed === false ? 'bad' : event.passed === true ? 'ok' : ''}>
            <span className="teacher-timeline-dot" />
            <div>
              <strong>{KIND_LABELS[event.kind] ?? event.kind}{event.step_id ? ` · Step ${event.step_id}` : ''}</strong>
              <small>{event.detail || '—'} · {formatAt(event.at)}</small>
            </div>
            {event.passed !== null && <b className={`teacher-flag ${event.passed ? 'ok' : 'bad'}`}>{event.passed ? '通过' : '未通过'}</b>}
          </li>)}
        </ol>
      </section>}
    </>}
  </div>
}
