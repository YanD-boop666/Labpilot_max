import type { Step } from '../data/mock'

export type ErrorInsight = {
  label: string
  count: number
  share: number
}

export type KnowledgeInsight = {
  label: string
  score: number
  note: string
}

export type LearningInsight = {
  completionPercent: number
  diagnosisCount: number
  hintCount: number
  successfulFixes: number
  commonErrors: ErrorInsight[]
  knowledgeAreas: KnowledgeInsight[]
  leadingIssue: string
  nextFocus: KnowledgeInsight
}

type LearningState = {
  completedSteps: number[]
  previousErrors: Array<Record<string, unknown> | string>
  hintRequests: number
  successfulFixes: number
}

function getText(record: Record<string, unknown> | string): string {
  return typeof record === 'string'
    ? record.toLowerCase()
    : `${String(record.problem_type ?? '')} ${String(record.diagnosis ?? '')} ${String(record.student_input ?? '')}`.toLowerCase()
}

function categorize(record: Record<string, unknown> | string): string {
  const text = getText(record)
  if (/point_order|角点|点位|透视|参数/.test(text)) return '参数映射与点位顺序'
  if (/syntax|style|规范|缩进|语法/.test(text)) return '语法与代码规范'
  if (/runtime|exception|traceback|运行错误|报错/.test(text)) return '运行与异常处理'
  if (/insufficient|证据|信息不足|描述/.test(text)) return '问题描述与实验证据'
  if (/logic|algorithm|逻辑|算法/.test(text)) return '算法逻辑'
  return '其他问题'
}

export function buildLearningInsight(state: LearningState, steps: Step[]): LearningInsight {
  const completedCount = new Set(state.completedSteps).size
  const completionPercent = steps.length > 0 ? Math.min(100, Math.round(completedCount / steps.length * 100)) : 0
  const errorCounts = new Map<string, number>()
  const pointOrderCount = state.previousErrors.filter(error => /point_order|角点|点位|透视|参数/.test(getText(error))).length
  const codeErrorCount = state.previousErrors.filter(error => /runtime|exception|traceback|syntax|style|运行错误|报错|语法|缩进/.test(getText(error))).length
  const processErrorCount = state.previousErrors.filter(error => /insufficient|证据|信息不足|遗漏|未提交/.test(getText(error))).length

  for (const error of state.previousErrors) {
    const category = categorize(error)
    errorCounts.set(category, (errorCounts.get(category) ?? 0) + 1)
  }

  const commonErrors = [...errorCounts.entries()]
    .map(([label, count]) => ({ label, count, share: state.previousErrors.length ? Math.round(count / state.previousErrors.length * 100) : 0 }))
    .sort((left, right) => right.count - left.count || left.label.localeCompare(right.label))

  const knowledgeAreas: KnowledgeInsight[] = [
    { label: '参数理解', score: Math.max(1, 5 - Math.min(4, pointOrderCount * 2)), note: '核对参数含义、取值范围与输入输出的对应关系。' },
    { label: '代码规范', score: Math.max(1, 5 - Math.min(4, codeErrorCount)), note: '复查语法、缩进、变量命名和异常信息定位。' },
    { label: '算法理解', score: Math.max(1, 5 - Math.min(4, pointOrderCount)), note: '用图示或小样例验证算法步骤及关键数据关系。' },
    { label: '实验流程', score: Math.max(1, 5 - Math.min(4, processErrorCount)), note: '按步骤保留运行证据，并逐项对照验收标准。' },
  ]
  const nextFocus = [...knowledgeAreas].sort((left, right) => left.score - right.score)[0]
  const leadingIssue = commonErrors[0]
    ? `${commonErrors[0].label}（${commonErrors[0].count} 次）`
    : '本次没有记录到需要诊断的错误。'

  return {
    completionPercent,
    diagnosisCount: state.previousErrors.length,
    hintCount: state.hintRequests,
    successfulFixes: state.successfulFixes,
    commonErrors,
    knowledgeAreas,
    leadingIssue,
    nextFocus,
  }
}
