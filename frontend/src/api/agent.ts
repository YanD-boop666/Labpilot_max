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

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1'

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
    const response = await fetch(url, { ...options, signal: AbortSignal.timeout(35_000) })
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
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, ...context }),
  })
}

export async function parseUploadedGuide(file: File, context: Omit<AgentContext, 'material_text'>): Promise<AgentResponse> {
  const form = new FormData()
  form.set('file', file)
  form.set('experiment', JSON.stringify(context.experiment))
  form.set('current_step', JSON.stringify(context.current_step))
  form.set('experiment_requirements', JSON.stringify(context.experiment_requirements))
  form.set('previous_errors', JSON.stringify(context.previous_errors))
  form.set('progress', JSON.stringify(context.progress))
  return requestAgent(`${API_BASE}/agent/parse-upload`, { method: 'POST', body: form })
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
  return requestAgent(`${API_BASE}/agent/analyze-image`, { method: 'POST', body: form })
}
