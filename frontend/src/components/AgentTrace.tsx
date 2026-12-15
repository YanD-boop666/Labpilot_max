import type { AgentTraceEvent } from '../api/agent'

type AgentTraceProps = {
  events: AgentTraceEvent[]
  busy: boolean
}

/** 展示智能体的运行轨迹：在等模型返回时给出可见进度，而不是一直空白。 */
export function AgentTrace({ events, busy }: AgentTraceProps) {
  const stages = events.filter(event => event.type === 'stage' || event.type === 'trace')
  const ticks = events.filter(event => event.type === 'tick')
  const elapsed = ticks.length > 0 && ticks[ticks.length - 1].type === 'tick' ? ticks[ticks.length - 1].elapsed : 0
  if (stages.length === 0) return null

  return <div className="agent-trace">
    <div className="agent-trace-head">
      <span className="card-eyebrow">AGENT TRACE · 运行轨迹</span>
      {busy && <span className="agent-trace-timer">{elapsed > 0 ? `${elapsed.toFixed(1)}s` : '进行中…'}</span>}
      {!busy && <span className="agent-trace-timer done">完成</span>}
    </div>
    <ol className="agent-trace-list">
      {stages.map((event, index) => {
        const state = event.type === 'trace' ? event.state ?? 'running' : 'stage'
        const label = event.type === 'stage' ? event.label : event.label
        const detail = event.type === 'stage' ? event.detail : event.detail
        return <li key={`${index}-${label}`} className={`trace-${state}`}>
          <span className="trace-dot" />
          <div>
            <strong>{label}</strong>
            {detail ? <small>{detail}</small> : null}
          </div>
        </li>
      })}
    </ol>
    {busy && <div className="agent-trace-bar"><span /></div>}
  </div>
}
