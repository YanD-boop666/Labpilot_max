import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { demoStep1Code } from '../data/mock'
import type { AgentResponse } from '../api/agent'

type DemoState = {
  selectedStep: number
  documentName: string
  documentSource: 'demo' | 'upload'
  parsedExperiment: AgentResponse | null
  submittedFile: string
  codeSnippet: string
  evidenceStepId: number
  codeModified: boolean
  diagnosisShown: boolean
  lastSubmittedCode: string
  revisionSubmitted: boolean
  selfTestEvidence: string
  selfTestPassed: boolean
  selfTestedSteps: number[]
  hintLevel: number
  resultChecked: boolean
  completedSteps: number[]
  hintRequests: number
  successfulFixes: number
  demoCompletionPreset: boolean
  agentResponse: AgentResponse | null
  previousErrors: Array<Record<string, unknown> | string>
  imageName: string
  imageDataUrl: string
  imageAnalysis: AgentResponse | null
}

const initialState: DemoState = {
  selectedStep: 1,
  documentName: 'OpenCV_透视变换实验指导书.pdf',
  documentSource: 'demo',
  parsedExperiment: null,
  submittedFile: '',
  codeSnippet: demoStep1Code,
  evidenceStepId: 1,
  codeModified: false,
  diagnosisShown: false,
  lastSubmittedCode: '',
  revisionSubmitted: false,
  selfTestEvidence: '',
  selfTestPassed: false,
  selfTestedSteps: [],
  hintLevel: 0,
  resultChecked: false,
  completedSteps: [],
  hintRequests: 0,
  successfulFixes: 0,
  demoCompletionPreset: false,
  agentResponse: null,
  previousErrors: [],
  imageName: '',
  imageDataUrl: '',
  imageAnalysis: null,
}

type DemoContextValue = {
  state: DemoState
  setState: (patch: Partial<DemoState>) => void
  reset: () => void
}

const DemoContext = createContext<DemoContextValue | null>(null)

function readSaved(): DemoState {
  try {
    const saved = localStorage.getItem('labpilot-demo-v1')
    if (!saved) return initialState
    const parsed = JSON.parse(saved) as Partial<DemoState> | null
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return initialState
    const state = { ...initialState, ...parsed }
    const hadEvidenceStep = typeof parsed.evidenceStepId === 'number'
    if (!hadEvidenceStep) state.evidenceStepId = state.selectedStep
    if (typeof parsed.lastSubmittedCode !== 'string') state.lastSubmittedCode = ''
    if (typeof parsed.revisionSubmitted !== 'boolean') state.revisionSubmitted = false
    if (typeof parsed.selfTestEvidence !== 'string') state.selfTestEvidence = ''
    if (typeof parsed.selfTestPassed !== 'boolean') state.selfTestPassed = false
    if (!Array.isArray(parsed.selfTestedSteps)) state.selfTestedSteps = []
    if (parsed.agentResponse?.action === 'parse_experiment' && !parsed.parsedExperiment) state.parsedExperiment = parsed.agentResponse
    if (parsed.documentSource !== 'upload') state.documentSource = 'demo'
    if (!Array.isArray(parsed.previousErrors)) state.previousErrors = []
    // Uploaded image evidence is intentionally session-only; the File object cannot survive a reload.
    state.imageName = ''
    state.imageDataUrl = ''
    state.imageAnalysis = null
    if (!Array.isArray(parsed.completedSteps)) {
      state.completedSteps = state.resultChecked && state.selfTestPassed ? [state.selectedStep] : []
      state.successfulFixes = state.resultChecked && state.selfTestPassed ? 1 : 0
    }
    // Older builds marked a step complete as soon as the diagnosis looked good.
    // Keep only explicitly self-tested progress (the named demo preset is intentional).
    if (!state.demoCompletionPreset) {
      state.completedSteps = state.completedSteps.filter(id => state.selfTestedSteps.includes(id))
      if (!state.selfTestPassed && state.completedSteps.includes(state.selectedStep)) {
        state.completedSteps = state.completedSteps.filter(id => id < state.selectedStep)
        state.resultChecked = false
      }
    }
    if (typeof parsed.hintRequests !== 'number') state.hintRequests = parsed.hintLevel ?? 0
    if (state.evidenceStepId !== state.selectedStep || (!hadEvidenceStep && state.selectedStep !== 1)) {
      state.submittedFile = ''
      state.codeSnippet = ''
      state.codeModified = false
      state.diagnosisShown = false
      state.lastSubmittedCode = ''
      state.revisionSubmitted = false
      state.selfTestEvidence = ''
      state.selfTestPassed = state.completedSteps.includes(state.selectedStep)
      state.resultChecked = state.selfTestPassed
      state.agentResponse = null
      state.imageAnalysis = null
      state.evidenceStepId = state.selectedStep
    }
    return state
  } catch {
    return initialState
  }
}

export function DemoProvider({ children }: { children: ReactNode }) {
  const [state, update] = useState<DemoState>(readSaved)
  useEffect(() => {
    try {
      const persistedState = { ...state, imageName: '', imageDataUrl: '', imageAnalysis: null }
      localStorage.setItem('labpilot-demo-v1', JSON.stringify(persistedState))
    } catch {
      // Private browsing or a full storage quota must not crash the workspace.
    }
  }, [state])
  const setState = (patch: Partial<DemoState>) => update(previous => ({ ...previous, ...patch }))
  const reset = () => update({ ...initialState, imageName: '', imageDataUrl: '', imageAnalysis: null })
  return <DemoContext.Provider value={{ state, setState, reset }}>{children}</DemoContext.Provider>
}

export function useDemo() {
  const context = useContext(DemoContext)
  if (!context) throw new Error('DemoProvider is required')
  return context
}
