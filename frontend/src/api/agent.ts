export type AgentAction = 'parse_experiment' | 'diagnose_error' | 'generate_hint' | 'analyze_image' | 'ask_question' | 'verify_evidence'

export type AgentStep = {
  id: number
  title: string
  objective: string
  acceptance_criteria: string[]
  deliverable: string
}

export type AgentResponse = {
  action: AgentAction
  source: 'model' | 'fallback'
  status: 'ok' | 'fallback'
  experiment_name?: string
  experiment_goal?: string
  environment?: string[]
  steps?: AgentStep[]
  final_deliverables?: string[]
  problem_type?: string
  severity?: 'low' | 'medium' | 'high'
  step?: string
  diagnosis?: string
  possible_causes?: string[]
  suggested_check?: string
  hint?: string
  next_action?: string
  hint_level?: number
  image_summary?: string
  image_findings?: string[]
  image_question?: string
  vision_available?: boolean | null
  question?: string
  answer?: string
  learning_points?: string[]
  evidence_verified?: boolean
  evidence_feedback?: string
}

export type AgentContext = {
  experiment: Record<string, unknown>
  current_step: Record<string, unknown>
  experiment_requirements: Record<string, unknown> | string
  student_input: string
  previous_errors: Array<Record<string, unknown> | string>
  progress: Record<string, unknown>
  material_text?: string
  hint_level?: number
  question?: string
}

// 默认走同源 /api/v1：开发与预览由 Vite 代理转发到后端，生产由后端直接托管 dist，
// 也可以用 VITE_API_BASE_URL 指定绝对地址（例如后端单独部署在另一台机器）。
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')

// 每个浏览器一个会话 ID：教师端按会话聚合过程留痕（不含任何个人信息）
const SESSION_KEY = 'labpilot-session-v1'

export function sessionId(): string {
  try {
    const saved = localStorage.getItem(SESSION_KEY)
    if (saved) return saved
    const generated = `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`
    localStorage.setItem(SESSION_KEY, generated)
    return generated
  } catch {
    return 'anonymous'
  }
}

function apiHeaders(json = true): Record<string, string> {
  const headers: Record<string, string> = { 'X-LabPilot-Session': sessionId() }
  if (json) headers['Content-Type'] = 'application/json'
  return headers
}

async function readAgentResponse(response: Response): Promise<AgentResponse> {
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = typeof body.detail === 'string' ? body.detail : response.status === 422 ? '输入内容格式不正确，请检查后重试。' : `Agent 服务请求失败 (${response.status})`
    throw new Error(detail)
  }
  return body as AgentResponse
}

async function requestAgent(url: string, options: RequestInit): Promise<AgentResponse> {
  try {
    // 本地推理模型可能耗时 20–40 秒，超时要留够；后端还有自己的模型超时
    const response = await fetch(url, { ...options, signal: AbortSignal.timeout(70_000) })
    return await readAgentResponse(response)
  } catch (cause) {
    if (cause instanceof DOMException && (cause.name === 'TimeoutError' || cause.name === 'AbortError')) throw new Error('Agent 响应超时，请稍后重试。')
    if (cause instanceof TypeError) throw new Error('无法连接 Agent 服务，请确认后端已启动。')
    throw cause
  }
}

export async function runAgent(action: AgentAction, context: AgentContext): Promise<AgentResponse> {
  return requestAgent(`${API_BASE}/agent/run`, {
    method: 'POST',
    headers: apiHeaders(),
    body: JSON.stringify({ action, ...context }),
  })
}

export type AgentTraceEvent =
  | { type: 'stage'; label: string; detail?: string }
  | { type: 'trace'; label: string; detail?: string; state?: 'running' | 'ok' | 'failed' }
  | { type: 'tick'; elapsed: number }
  | { type: 'result'; response: AgentResponse }
  | { type: 'error'; detail: string }

/**
 * 流式执行一次 Agent 调用：每收到一个轨迹事件就回调一次，最终返回结构化结果。
 * 浏览器不支持流式读取时自动退回普通请求。
 */
export async function streamAgent(
  action: AgentAction,
  context: AgentContext,
  onEvent: (event: AgentTraceEvent) => void,
): Promise<AgentResponse> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}/agent/stream`, {
      method: 'POST',
      headers: apiHeaders(),
      body: JSON.stringify({ action, ...context }),
      signal: AbortSignal.timeout(120_000),
    })
  } catch (cause) {
    if (cause instanceof TypeError) return runAgent(action, context)
    throw cause
  }
  if (!response.ok || !response.body) return runAgent(action, context)

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let final: AgentResponse | null = null
  let failure = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let index = buffer.indexOf('\n\n')
    while (index >= 0) {
      const raw = buffer.slice(0, index).trim()
      buffer = buffer.slice(index + 2)
      if (raw.startsWith('data:')) {
        try {
          const event = JSON.parse(raw.slice(5).trim()) as AgentTraceEvent
          if (event.type === 'result') final = event.response
          if (event.type === 'error') failure = event.detail
          onEvent(event)
        } catch {
          // 单条事件解析失败不影响后续事件
        }
      }
      index = buffer.indexOf('\n\n')
    }
  }

  if (final) return final
  if (failure) throw new Error(failure)
  throw new Error('流式响应未返回结果，请重试。')
}

export async function parseUploadedGuide(file: File, context: Omit<AgentContext, 'material_text'>): Promise<AgentResponse> {
  const form = new FormData()
  form.set('file', file)
  form.set('experiment', JSON.stringify(context.experiment))
  form.set('current_step', JSON.stringify(context.current_step))
  form.set('experiment_requirements', JSON.stringify(context.experiment_requirements))
  form.set('previous_errors', JSON.stringify(context.previous_errors))
  form.set('progress', JSON.stringify(context.progress))
  return requestAgent(`${API_BASE}/agent/parse-upload`, { method: 'POST', headers: apiHeaders(false), body: form })
}

export async function analyzeUploadedImage(file: File, question: string, context: Omit<AgentContext, 'material_text'>): Promise<AgentResponse> {
  const form = new FormData()
  form.set('file', file)
  form.set('question', question)
  form.set('experiment', JSON.stringify(context.experiment))
  form.set('current_step', JSON.stringify(context.current_step))
  form.set('experiment_requirements', JSON.stringify(context.experiment_requirements))
  form.set('previous_errors', JSON.stringify(context.previous_errors))
  form.set('progress', JSON.stringify(context.progress))
  form.set('student_input', context.student_input)
  return requestAgent(`${API_BASE}/agent/analyze-image`, { method: 'POST', headers: apiHeaders(false), body: form })
}

export type EvidenceCheck = { name: string; ok: boolean; detail: string; label?: string }

export type EvidenceArtifact = {
  name: string
  size: number
  sha256: string
  kind: string
  width: number | null
  height: number | null
  preview?: string
}

export type EvidenceResult = {
  passed: boolean
  exit_code: number
  timed_out: boolean
  duration_ms: number
  isolation: string
  note: string
  stdout: string
  stderr: string
  checks: EvidenceCheck[]
  artifacts: EvidenceArtifact[]
  used_assertions: Array<Record<string, unknown>>
}

export type EvidenceRequest = {
  code: string
  step_id: number
  experiment_code?: string
  assets?: string[]
  timeout_seconds?: number
}

/** 在服务器沙箱里真实执行代码，用断言核验产物。返回值就是可审计的实验证据。 */
export async function runEvidence(payload: EvidenceRequest): Promise<EvidenceResult> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}/evidence/run`, {
      method: 'POST',
      headers: apiHeaders(),
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(45_000),
    })
  } catch (cause) {
    if (cause instanceof DOMException && (cause.name === 'TimeoutError' || cause.name === 'AbortError')) throw new Error('沙箱执行超时，请精简代码后重试。')
    if (cause instanceof TypeError) throw new Error('无法连接执行服务，请确认后端已启动。')
    throw cause
  }
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = typeof body.detail === 'string' ? body.detail : `沙箱执行请求失败 (${response.status})`
    throw new Error(detail)
  }
  return body as EvidenceResult
}
