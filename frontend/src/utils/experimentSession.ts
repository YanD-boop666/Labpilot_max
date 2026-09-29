import type { AgentResponse } from '../api/agent'
import { experiment, steps, type Step } from '../data/mock'

export function getSessionSteps(parsed: AgentResponse | null): Step[] {
  if (parsed?.action !== 'parse_experiment' || !parsed.steps?.length) return steps
  return parsed.steps.map((step, index) => ({
    id: index + 1,
    title: step.title,
    subtitle: step.acceptance_criteria?.[0] || '按指导书要求完成',
    description: step.objective || step.title,
    requirement: step.acceptance_criteria?.join('；') || '按指导书要求完成本步骤。',
    deliverable: step.deliverable || '本步骤实验产物',
  }))
}

export function getSessionExperiment(parsed: AgentResponse | null, documentName: string, source: 'demo' | 'upload') {
  if (source === 'demo' || parsed?.action !== 'parse_experiment') return experiment
  return {
    ...experiment,
    title: parsed.experiment_name || experiment.title,
    course: '实验课程',
    code: 'LAB-SESSION',
    goal: parsed.experiment_goal || experiment.goal,
    environment: parsed.environment?.join(' · ') || '按指导书配置',
    document: documentName,
    deliverables: parsed.final_deliverables?.length ? parsed.final_deliverables : experiment.deliverables,
  }
}
