export type TeacherSummary = {
  verified_steps: number[]
  evidence_runs: number
  evidence_pass_rate: number
  diagnoses: number
  hints: number
  last_action: string
  last_detail: string
  last_at: string
}

export type TeacherSession = {
  session_id: string
  last_seen: string
  events: number
  summary: TeacherSummary
}

export type TeacherProblem = { problem: string; count: number }

export type TeacherOverview = {
  sessions: number
  events: number
  evidence_runs: number
  evidence_passed: number
  evidence_pass_rate: number
  diagnoses: number
  hints: number
  top_problems: TeacherProblem[]
  recent_sessions: TeacherSession[]
}

export type TeacherEvent = {
  kind: string
  step_id: number | null
  step_title: string
  passed: boolean | null
  detail: string
  payload: Record<string, unknown>
  at: string
}

export type TeacherSessionDetail = {
  session_id: string
  summary: TeacherSummary
  events: TeacherEvent[]
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { headers: { 'Content-Type': 'application/json' } })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `请求失败 (${response.status})`)
  return body as T
}

export function fetchOverview(): Promise<TeacherOverview> {
  return getJson<TeacherOverview>('/teacher/overview')
}

export function fetchSession(sessionId: string): Promise<TeacherSessionDetail> {
  return getJson<TeacherSessionDetail>(`/teacher/sessions/${encodeURIComponent(sessionId)}`)
}

export const KIND_LABELS: Record<string, string> = {
  evidence: '运行核验',
  diagnose_error: '错误诊断',
  generate_hint: '请求提示',
  parse_experiment: '解析指导书',
  analyze_image: '图片问答',
  verify_evidence: '证据校验',
  ask_question: '提问',
}
