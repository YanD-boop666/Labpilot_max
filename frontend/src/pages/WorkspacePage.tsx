import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { correctedCode, demoStep1Code, demoStep2Code, demoStep3Code, demoStep4Code, demoStep5Code } from '../data/mock'
import { analyzeUploadedImage, runAgent, streamAgent } from '../api/agent'
import type { AgentTraceEvent, EvidenceResult } from '../api/agent'
import { ActivityTimeline } from '../components/ActivityTimeline'
import { AgentTrace } from '../components/AgentTrace'
import { DiagnosisCard } from '../components/DiagnosisCard'
import { EvidencePanel } from '../components/EvidencePanel'
import { ProjectHeader } from '../components/ProjectHeader'
import { UnlockChecklist } from '../components/UnlockChecklist'
import { useDemo } from '../state/demo'
import { getSessionExperiment, getSessionSteps } from '../utils/experimentSession'

function StatusIcon({ status }: { status: 'done' | 'active' | 'future' }) {
  return <span className={`step-icon ${status}`}>{status === 'done' ? '✓' : status === 'active' ? '●' : ''}</span>
}

function ImagePreview({ transformed = false }: { transformed?: boolean }) {
  return <div className={`image-preview ${transformed ? 'transformed' : ''}`}>
    <div className="preview-grid" />
    <div className="paper-shape"><div className="paper-line wide" /><div className="paper-line" /><div className="paper-line short" /><div className="paper-line wide" /></div>
    <span className="preview-cross top-left">＋</span><span className="preview-cross bottom-right">＋</span>
  </div>
}

function DemoGuide({
  step,
  completedSteps,
  canFillSelfTest,
  nextStep,
  onLoadEvidence,
  onFillSelfTest,
  onNextStep,
}: {
  step: number
  completedSteps: number[]
  canFillSelfTest: boolean
  nextStep?: number
  onLoadEvidence: () => void
  onFillSelfTest: () => void
  onNextStep: () => void
}) {
  const labels = ['环境准备', '图像读取', '算法纠错', '运行验证', '结果整理']
  return <div className="demo-guide panel">
    <div className="demo-guide-heading"><div><span className="section-kicker">5-MINUTE DEMO PATH</span><h2>演示导览 · Step {step} / 5</h2></div><span className="tag blue">{completedSteps.length} / 5 已完成</span></div>
    <div className="demo-guide-steps">{labels.map((label, index) => { const id = index + 1; return <span key={label} className={id === step ? 'active' : completedSteps.includes(id) ? 'done' : ''}><b>{id}</b>{label}</span> })}</div>
    <p>{step === 1 ? '先确认依赖版本，再把终端输出作为本步自测证据。' : step === 2 ? '读取内置图片，确认 image 不是 None，并记录尺寸。' : step === 3 ? '先提交一个角点顺序错误，再用 Agent 提示修正并复验。' : step === 4 ? '检查结果尺寸、内容非空和输出图，说明静态证据与真实运行的区别。' : '整理代码、结果图、参数和反思，完成实验闭环。'}</p>
    <div className="demo-guide-actions"><button className="button secondary small" onClick={onLoadEvidence}>填入 Step {step} 演示代码</button>{canFillSelfTest && <button className="button secondary small" onClick={onFillSelfTest}>填入演示记录模板</button>}{nextStep && completedSteps.includes(step) && <button className="button primary small" onClick={onNextStep}>进入 Step {nextStep} →</button>}</div>
    <small className="demo-guide-note">模板可用于演示页面流转；仅填写模板不代表程序已在本机运行。真实实验请替换为实际输出。</small>
  </div>
}

export function WorkspacePage() {
  const navigate = useNavigate()
  const { state, setState, reset } = useDemo()
  const sessionSteps = getSessionSteps(state.parsedExperiment)
  const sessionExperiment = getSessionExperiment(state.parsedExperiment, state.documentName, state.documentSource)
  const selected = sessionSteps.find(step => step.id === state.selectedStep) ?? sessionSteps[0]
  const isDemo = state.documentSource === 'demo'
  const isPackagedDemo = state.documentSource === 'demo'
  const [materialOpen, setMaterialOpen] = useState(false)
  const [tab, setTab] = useState<'code' | 'result'>('code')
  const [agentBusy, setAgentBusy] = useState(false)
  const [agentError, setAgentError] = useState('')
  const [verifyFeedback, setVerifyFeedback] = useState('')
  const uploadRef = useRef<HTMLInputElement>(null)
  const imageUploadRef = useRef<HTMLInputElement>(null)
  const [imageFile, setImageFile] = useState<File | null>(null)
  const [imageQuestion, setImageQuestion] = useState('请描述图片中与当前实验相关的内容，并指出我还需要验证什么。')
  const [agentQuestion, setAgentQuestion] = useState('')
  const [trace, setTrace] = useState<AgentTraceEvent[]>([])
  // 顶部展示"最后保存时间"，状态每次变化都会写回 localStorage
  const [savedAt, setSavedAt] = useState(() => Date.now())
  useEffect(() => { setSavedAt(Date.now()) }, [state])
  // 心跳事件只保留最新一条，避免每 1.2 秒往列表里塞一项
  const pushTrace = (event: AgentTraceEvent) => setTrace(previous => event.type === 'tick'
    ? [...previous.filter(item => item.type !== 'tick'), event]
    : [...previous, event])
  const [questionResponse, setQuestionResponse] = useState<import('../api/agent').AgentResponse | null>(null)
  const stage = state.resultChecked ? 'checked' : state.diagnosisShown ? 'diagnosis' : 'ready'
  const diagnosis = state.agentResponse?.action === 'diagnose_error' ? state.agentResponse : null
  const callContext = (studentInput: string, hintLevel = 1) => ({
    experiment: { name: sessionExperiment.title, goal: sessionExperiment.goal, environment: sessionExperiment.environment },
    current_step: { id: selected.id, title: selected.title, objective: selected.description },
    experiment_requirements: { acceptance_criteria: [selected.requirement], deliverable: selected.deliverable },
    student_input: studentInput,
    previous_errors: state.previousErrors,
    progress: { completed_steps: state.completedSteps.length, total_steps: sessionSteps.length, current_step_id: selected.id },
    hint_level: hintLevel,
  })
  const loadImageFile = async (file: File) => {
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
      setAgentError('当前支持 PNG、JPG、JPEG 和 WEBP 图片。')
      return
    }
    if (file.size > 8_000_000) {
      setAgentError('图片超过 8 MB，请上传压缩后的实验截图。')
      return
    }
    try {
      const dataUrl = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => resolve(String(reader.result || ''))
        reader.onerror = () => reject(new Error('图片读取失败，请重新选择。'))
        reader.readAsDataURL(file)
      })
      setImageFile(file)
      setState({ imageName: file.name, imageDataUrl: dataUrl, imageAnalysis: null })
      setAgentError('')
    } catch (cause) {
      setAgentError(cause instanceof Error ? cause.message : '图片读取失败，请重新选择。')
    }
  }
  const askAboutImage = async (questionOverride?: string) => {
    if (!imageFile || !state.imageDataUrl) {
      setAgentError('请先选择一张图片。')
      return
    }
    const question = (questionOverride || imageQuestion).trim()
    if (!question) {
      setAgentError('请先输入想了解的图片问题，或点击“描述图片”。')
      return
    }
    setAgentBusy(true)
    setAgentError('')
    try {
      const response = await analyzeUploadedImage(imageFile, question, callContext(state.codeSnippet))
      setState({ imageAnalysis: response })
    } catch (cause) {
      setAgentError(cause instanceof Error ? cause.message : '图片分析失败，请稍后重试。')
    } finally {
      setAgentBusy(false)
    }
  }
  const askAgentQuestion = async () => {
    const question = agentQuestion.trim()
    if (!question) {
      setAgentError('请先输入想问 Agent 的问题。')
      return
    }
    setAgentBusy(true)
    setAgentError('')
    try {
      const response = await runAgent('ask_question', { ...callContext(question), question })
      setQuestionResponse(response)
    } catch (cause) {
      setAgentError(cause instanceof Error ? cause.message : '暂时无法回答这个问题。')
    } finally {
      setAgentBusy(false)
    }
  }
  const loadDemoEvidence = () => {
    if (!isPackagedDemo) return
    const content = selected.id === 1 ? demoStep1Code : selected.id === 2 ? demoStep2Code : selected.id === 3 ? demoStep3Code : selected.id === 4 ? demoStep4Code : demoStep5Code
    setState({ codeSnippet: content, submittedFile: `演示 Step ${selected.id} 证据`, evidenceStepId: selected.id, codeModified: true, diagnosisShown: false, revisionSubmitted: false, selfTestPassed: false, selfTestEvidence: '', resultChecked: false, completedSteps: state.completedSteps.filter(id => id < selected.id), selfTestedSteps: state.selfTestedSteps.filter(id => id < selected.id) })
    setAgentError('')
  }
  const fillDemoSelfTest = () => {
    const evidence = selected.id === 1
      ? '演示记录模板（非本次运行输出）：请在本机运行导入检查，填写 Python、OpenCV、NumPy 的实际版本和报错情况。'
      : selected.id === 2
        ? '演示记录模板（非本次运行输出）：请填写 image_is_none 和 image_shape 的实际输出，预期为 False 与 (260, 360, 3)。'
        : selected.id === 3
          ? '演示记录模板（非本次运行输出）：请运行修正代码，并描述结果图是否翻折、目标区域是否完整。'
          : selected.id === 4
            ? '演示记录模板（非本次运行输出）：请核对 result.shape，预期为 (320, 480, 3)，并检查实际结果图。'
            : '演示记录模板（非本次提交）：请逐项核对源代码、结果图、参数说明和问题反思四类材料。'
    setState({ selfTestEvidence: evidence })
    setAgentError('')
  }
  const goToNextDemoStep = () => {
    const next = sessionSteps.find(item => item.id === selected.id + 1)
    if (!next || !state.completedSteps.includes(selected.id)) return
    setState({ selectedStep: next.id, evidenceStepId: next.id, submittedFile: '', codeSnippet: '', codeModified: false, diagnosisShown: false, lastSubmittedCode: '', revisionSubmitted: false, selfTestEvidence: '', selfTestPassed: false, resultChecked: false, agentResponse: null })
    setAgentError('')
  }
  const submitCode = async () => {
    if (!state.codeSnippet.trim()) {
      setAgentError('请先输入代码、报错文本，或上传 .py / .txt / .log 文件。')
      return
    }
    setAgentBusy(true)
    setAgentError('')
    setTrace([])
    try {
      const response = await streamAgent('diagnose_error', callContext(state.codeSnippet), pushTrace)
      const rulePassed = isPackagedDemo && response.source === 'fallback' && ['demo_step1_ready', 'demo_step2_ready', 'demo_rule_pass', 'demo_step4_ready', 'demo_step5_ready'].includes(response.problem_type || '')
      const isRevision = state.diagnosisShown && state.codeSnippet !== state.lastSubmittedCode
      setState({
        submittedFile: state.submittedFile || '编辑器内容',
        evidenceStepId: selected.id,
        agentResponse: response,
        previousErrors: rulePassed ? state.previousErrors : [...state.previousErrors, { step: response.step || selected.title, student_input: state.codeSnippet.slice(0, 2000), diagnosis: response.diagnosis || '', problem_type: response.problem_type || 'unknown', severity: response.severity || 'medium', possible_causes: response.possible_causes || [] }],
        diagnosisShown: true, codeModified: false, lastSubmittedCode: state.codeSnippet,
        revisionSubmitted: isRevision || rulePassed, selfTestPassed: false, selfTestEvidence: '',
        hintLevel: rulePassed ? state.hintLevel : 1,
        resultChecked: false, selectedStep: selected.id,
        completedSteps: state.completedSteps.filter(id => id < selected.id), selfTestedSteps: state.selfTestedSteps.filter(id => id < selected.id),
      })
    } catch (cause) {
      setAgentError(cause instanceof Error ? cause.message : '无法连接 LabPilot Agent。')
    } finally {
      setAgentBusy(false)
    }
  }
  const loadEvidenceFile = async (file: File) => {
    if (!/\.(py|txt|log)$/i.test(file.name)) {
      setAgentError('当前只支持 .py、.txt、.log 文本文件；截图诊断尚未接入。')
      return
    }
    if (file.size > 100_000) {
      setAgentError('文件超过 100 KB，请只上传与当前问题相关的代码或报错片段。')
      return
    }
    try {
      const content = await file.text()
      if (!content.trim()) throw new Error('文件内容为空，请重新选择包含代码或报错的文件。')
      setState({ submittedFile: file.name, codeSnippet: content, evidenceStepId: selected.id, codeModified: true, resultChecked: false, selfTestPassed: false, selfTestEvidence: '', completedSteps: state.completedSteps.filter(id => id < selected.id), selfTestedSteps: state.selfTestedSteps.filter(id => id < selected.id) })
      setAgentError('')
      setTab('code')
    } catch (cause) {
      setAgentError(cause instanceof Error ? cause.message : '文件读取失败，请重新选择。')
    }
  }
  const requestHint = async () => {
    const nextLevel = Math.min(3, state.hintLevel + 1)
    setAgentBusy(true)
    setAgentError('')
    setTrace([])
    try {
      const response = await streamAgent('generate_hint', callContext(state.codeSnippet, nextLevel), pushTrace)
      setState({ agentResponse: { ...state.agentResponse, source: response.source, status: response.status, hint: response.hint, next_action: response.next_action, hint_level: response.hint_level, action: 'diagnose_error' }, hintLevel: response.hint_level || nextLevel, hintRequests: state.hintRequests + 1 })
    } catch (cause) {
      setAgentError(cause instanceof Error ? cause.message : '无法获取下一层提示。')
    } finally {
      setAgentBusy(false)
    }
  }
  const confirmSelfTest = async () => {
    if (!state.revisionSubmitted || state.codeModified || !state.selfTestEvidence.trim() || agentBusy) return
    setAgentBusy(true)
    setAgentError('')
    setVerifyFeedback('')
    try {
      const response = await runAgent('verify_evidence', { ...callContext(state.selfTestEvidence), material_text: isPackagedDemo ? 'LABPILOT_DEMO_V1' : '' })
      if (response.evidence_verified) {
        setState({
          selfTestPassed: true,
          resultChecked: true,
          selectedStep: selected.id,
          completedSteps: [...new Set([...state.completedSteps, selected.id])],
          selfTestedSteps: [...new Set([...state.selfTestedSteps, selected.id])],
          successfulFixes: state.successfulFixes + (selected.id === 3 ? 1 : 0),
        })
      } else {
        setVerifyFeedback(response.evidence_feedback || '证据不足，请补充具体运行输出后再提交。')
      }
    } catch (cause) {
      setAgentError(cause instanceof Error ? cause.message : '无法核验自测证据，请稍后重试。')
    } finally {
      setAgentBusy(false)
    }
  }

  const handleEvidencePassed = (evidence: EvidenceResult) => {
    const artifact = evidence.artifacts.find(item => item.width && item.height)
    const summary = `沙箱执行通过 · exit ${evidence.exit_code} · ${evidence.duration_ms}ms${artifact ? ` · ${artifact.name} ${artifact.width}×${artifact.height}` : ''} · 断言 ${evidence.checks.length} 项全部成立`
    setState({
      selfTestPassed: true,
      resultChecked: true,
      selectedStep: selected.id,
      completedSteps: [...new Set([...state.completedSteps, selected.id])],
      selfTestedSteps: [...new Set([...state.selfTestedSteps, selected.id])],
      successfulFixes: state.successfulFixes + (selected.id === 3 ? 1 : 0),
      selfTestEvidence: summary,
    })
    setVerifyFeedback('')
  }

  return <div className="workspace-page">
    <ProjectHeader
      course={sessionExperiment.course}
      code={sessionExperiment.code}
      title={sessionExperiment.title}
      documentName={sessionExperiment.document}
      documentSource={state.documentSource}
      completed={state.completedSteps.length}
      total={sessionSteps.length}
      currentStepLabel={`${selected.id} ${selected.title}`}
      diagnosisCount={state.previousErrors.length}
      hintCount={state.hintRequests}
      verifiedSteps={state.selfTestedSteps.length}
      savedAt={savedAt}
      onOpenMaterials={() => setMaterialOpen(true)}
    />

    {isPackagedDemo && <DemoGuide step={selected.id} completedSteps={state.completedSteps} canFillSelfTest={state.revisionSubmitted && !state.codeModified && !state.selfTestPassed} nextStep={sessionSteps.find(item => item.id === selected.id + 1)?.id} onLoadEvidence={loadDemoEvidence} onFillSelfTest={fillDemoSelfTest} onNextStep={goToNextDemoStep} />}
    <div className="workspace-grid">
      <aside className="workspace-steps panel"><div className="side-heading"><span className="section-kicker">EXPERIMENT PATH</span><h2>实验步骤</h2></div><div className="step-list">{sessionSteps.map(step => { const done = state.completedSteps.includes(step.id); const firstIncomplete = sessionSteps.find(item => !state.completedSteps.includes(item.id))?.id; const locked = !done && step.id !== firstIncomplete; const status = done ? 'done' : step.id === state.selectedStep ? 'active' : 'future'; return <button key={step.id} disabled={agentBusy || locked} title={locked ? '请先完成前面的步骤并通过自测' : undefined} aria-label={`${step.title}${locked ? '，已锁定，请先完成前置步骤' : ''}`} className={`step-item ${state.selectedStep === step.id ? 'selected' : ''} ${locked ? 'locked' : ''}`} onClick={() => { if (locked) return; setState({ selectedStep: step.id, evidenceStepId: step.id, resultChecked: done, diagnosisShown: false, codeModified: false, revisionSubmitted: false, selfTestPassed: done, selfTestEvidence: '', submittedFile: '', codeSnippet: '', agentResponse: null }) }}><StatusIcon status={status} /><span><small>STEP {String(step.id).padStart(2, '0')}</small><strong>{step.title}</strong><em>{locked ? '完成前置步骤后解锁' : step.subtitle}</em></span>{locked && <b className="step-lock" aria-hidden="true">🔒</b>}{step.id === state.selectedStep && state.diagnosisShown && !done && <b className="step-alert">!</b>}</button> })}</div><div className="steps-footer"><span className="footer-symbol">◇</span><p>完成当前步骤的修改与自测后，下一步自动解锁。</p></div></aside>

      <section className="task-column">
        <div className="panel task-panel"><div className="task-heading"><div><span className="section-kicker">CURRENT TASK · STEP {String(selected.id).padStart(2, '0')}</span><h2>{selected.title}<span className={`tag ${state.resultChecked ? 'green' : 'blue'}`}>{state.resultChecked ? '已验收' : state.diagnosisShown ? '待复验' : '进行中'}</span></h2></div><span className="task-number">{String(selected.id).padStart(2, '0')} <small>/ {String(sessionSteps.length).padStart(2, '0')}</small></span></div><p className="task-description">{selected.description}</p><div className="requirement-row"><div><span className="requirement-label">本步完成标准</span><p>{selected.requirement}</p></div><div><span className="requirement-label">需要提交</span><p>{selected.deliverable}</p></div></div></div>

        <div className="panel evidence-panel"><div className="panel-header"><div><span className="section-kicker">WORKING EVIDENCE</span><h2>代码与报错文本</h2></div><span className="tag subtle">{isDemo || isPackagedDemo ? '演示材料' : '当前实验'}</span></div><div className="tab-bar"><button className={tab === 'code' ? 'active' : ''} onClick={() => setTab('code')}>代码 / 报错</button>{(isDemo || isPackagedDemo) && <button className={tab === 'result' ? 'active' : ''} onClick={() => setTab('result')}>结果示意图</button>}</div>
          {tab === 'code' || (!isDemo && !isPackagedDemo) ? <div className="code-wrap"><div className="code-header"><span><i /> {state.submittedFile || (isDemo && selected.id === 3 ? 'perspective_transform.py' : '当前步骤内容')}</span><span>{agentBusy ? 'Agent 分析中 · 暂停编辑' : '文本 · 可编辑'}</span></div><textarea aria-label="代码或报错文本" className="code-editor" value={state.codeSnippet} disabled={agentBusy} placeholder="粘贴当前步骤的代码或完整报错文本，也可以上传 .py / .txt / .log 文件" spellCheck={false} onChange={event => { setState({ codeSnippet: event.target.value, evidenceStepId: selected.id, codeModified: true, resultChecked: false, selfTestPassed: false, selfTestEvidence: '', completedSteps: state.completedSteps.filter(id => id < selected.id), selfTestedSteps: state.selfTestedSteps.filter(id => id < selected.id) }); setAgentError('') }} /><div className={`code-bottom ${state.codeModified ? 'fixed-code' : ''}`}>{state.codeModified ? '内容已修改 · 可以提交 Agent 诊断' : state.diagnosisShown ? state.agentResponse?.problem_type === 'demo_rule_pass' ? '静态角点检查通过 · 尚待本地运行自测' : '已提交诊断 · 修改代码并重新提交后进行自测' : isDemo && selected.id === 3 ? '演示错误：目标点顺序与源点不一致' : '请提交当前步骤的代码或报错文本'}</div></div> : <div className="preview-pair">{isPackagedDemo ? <><div><img className="demo-result-image" src="/demo/demo_input.png" alt="倾斜文档演示素材" /><span>原始图像 <small>内置静态素材</small></span></div><div><img className="demo-result-image" src="/demo/demo_result_preview.png" alt="校正结果预期示意" /><span>预期校正效果 <small>静态示意，非上传或本次运行结果</small></span></div><p className="image-upload-note">预览图为内置静态示意，不是本次代码运行结果。</p></> : <><div><ImagePreview /><span>原始图像 <small>演示示意图</small></span></div><div><ImagePreview transformed /><span>变换结果 <small>演示示意图</small></span></div><p className="image-upload-note">当前预览为静态示意图，不是上传或实时运行结果。</p></>}</div>}
          <div className="evidence-actions"><div className="attached"><span className="attachment-icon">↥</span><div><strong>{state.submittedFile || '尚未上传文本文件'}</strong><small>{state.submittedFile && state.submittedFile !== '编辑器内容' ? '文件内容已载入编辑器' : '可输入内容或上传 .py / .txt / .log'}</small></div></div><input ref={uploadRef} type="file" className="visually-hidden" accept=".py,.txt,.log" disabled={agentBusy} onChange={event => { const file = event.target.files?.[0]; if (file) void loadEvidenceFile(file) }} />{isPackagedDemo && selected.id <= 2 && <button className="button secondary small" disabled={agentBusy} onClick={loadDemoEvidence}>演示：填入 Step {selected.id} 证据</button>}{(!state.diagnosisShown || state.codeModified) && <button className="button primary small" disabled={agentBusy} onClick={submitCode}>{agentBusy ? 'Agent 分析中…' : state.diagnosisShown ? '重新诊断修改内容 →' : '提交内容并诊断 →'}</button>}{state.diagnosisShown && !state.codeModified && <span className="tag subtle">已完成诊断</span>}<button className="button secondary small" disabled={agentBusy} onClick={() => { if (uploadRef.current) { uploadRef.current.value = ''; uploadRef.current.click() } }}>上传文本</button></div>
          <div className="image-question-panel"><div className="image-question-heading"><div><span className="section-kicker">VISION INPUT</span><h3>上传图片，让 Agent 描述 OpenCV 结果</h3></div>{state.imageName && <button className="plain-close" title="移除图片" onClick={() => { setImageFile(null); setState({ imageName: '', imageDataUrl: '', imageAnalysis: null }) }}>×</button>}</div><input ref={imageUploadRef} type="file" className="visually-hidden" accept="image/png,image/jpeg,image/webp" disabled={agentBusy} onChange={event => { const file = event.target.files?.[0]; if (file) void loadImageFile(file) }} />{state.imageDataUrl ? <div className="image-upload-preview"><img src={state.imageDataUrl} alt={`已选择图片 ${state.imageName}`} /><div><strong>{state.imageName}</strong><small>图片只随当前会话暂存，重置实验会清除。</small></div></div> : <button className="image-picker" disabled={agentBusy} onClick={() => imageUploadRef.current?.click()}>选择 PNG / JPG / WEBP 图片</button>}<textarea className="image-question-input" aria-label="图片问题" value={imageQuestion} disabled={agentBusy} onChange={event => setImageQuestion(event.target.value)} placeholder="例如：图中哪个区域像是透视变换的输入？" /><div className="image-actions"><button className="button primary small" disabled={agentBusy || !state.imageDataUrl} onClick={() => void askAboutImage('请先客观描述图片中可见的内容，再结合当前 OpenCV 实验说明它可能对应的输入、输出或异常，并列出需要我实际验证的项目。')}>{agentBusy ? '视觉模型分析中…' : '描述图片'}</button><button className="button secondary small" disabled={agentBusy || !state.imageDataUrl} onClick={() => void askAboutImage()}>{agentBusy ? '请稍候…' : '询问图片 →'}</button></div>{state.imageAnalysis && <p className="image-analysis-status">{state.imageAnalysis.vision_available === false ? '视觉模型暂不可用，已返回替代建议。' : '已完成图片分析；请区分图片观察与实际运行结果。'}</p>}</div><p className="image-upload-note">图片会携带当前实验步骤和已有证据；千问视觉模型只描述可见内容，不会把静态图片直接判定为实验通过。</p>
        </div>

        <div className="panel check-panel"><div className="panel-header"><div><span className="section-kicker">VERIFICATION · STUDENT SELF-TEST</span><h2>修改后自测</h2></div><span className={`tag ${state.selfTestPassed ? 'green' : 'amber'}`}>{state.selfTestPassed ? '自测已确认' : state.revisionSubmitted && !state.codeModified ? '等待自测结果' : state.diagnosisShown ? '先修改并重新提交' : '等待诊断'}</span></div><div className="check-row"><span className="check-circle complete">✓</span><div><strong>实验要求已解析</strong><p>当前步骤的完成标准与提交物已载入。</p></div></div><div className="check-row"><span className={`check-circle ${state.selfTestPassed ? 'complete' : 'pending'}`}>{state.selfTestPassed ? '✓' : '!'}</span><div><strong>运行结果自测</strong><p>{state.selfTestPassed ? '已记录本步的真实执行证据。Agent 的代码诊断本身不会自动通过步骤。' : state.revisionSubmitted && !state.codeModified ? '点上方「运行并核验断言」，由沙箱真实执行本步代码。' : state.diagnosisShown ? '需要修改代码并重新提交诊断后，才能填写自测结果。' : '先提交当前代码，查看 Agent 诊断。'}</p></div></div><EvidencePanel code={state.codeSnippet} stepId={selected.id} experimentCode={sessionExperiment.code} assets={isPackagedDemo ? ['demo_input.png'] : undefined} disabled={agentBusy} onPassed={handleEvidencePassed} inputImage={isPackagedDemo ? '/demo/demo_input.png' : undefined} />{state.revisionSubmitted && !state.codeModified && !state.selfTestPassed && <textarea className="self-test-evidence" aria-label="自测运行结果" placeholder="粘贴本地运行输出，或简述检查结果（例如：无报错；输出尺寸 480×320；目标区域完整）" value={state.selfTestEvidence} onChange={event => { setState({ selfTestEvidence: event.target.value }); setVerifyFeedback('') }} />}{state.selfTestPassed && <p className="self-test-record">自测记录：{state.selfTestEvidence}</p>}{verifyFeedback && <p className="agent-error" role="alert">Agent 核验未通过：{verifyFeedback}</p>}<UnlockChecklist parsed={!!state.parsedExperiment || isPackagedDemo} evidencePassed={state.selfTestPassed} /><div className="check-actions"><button className="button primary small" disabled={!state.revisionSubmitted || state.codeModified || !state.selfTestEvidence.trim() || state.selfTestPassed || agentBusy} onClick={() => void confirmSelfTest()}>{agentBusy ? 'Agent 核验中…' : state.selfTestPassed ? '本步自测通过 ✓' : '提交自测结果并解锁下一步 →'}</button>{state.selfTestPassed ? <Link className="text-link" to="/experiments/demo/completed">查看学习分析 ↗</Link> : <span className="text-link muted">自测通过后才会解锁下一步</span>}</div>{isPackagedDemo && state.selfTestPassed && <button className="button secondary full" onClick={() => { setState({ completedSteps: sessionSteps.map(step => step.id), resultChecked: true, demoCompletionPreset: true }); navigate('/experiments/demo/completed') }}>切换至预置完成记录（演示数据） →</button>}</div>
      </section>

      <aside className="agent-column panel"><div className="agent-header"><div className="agent-avatar"><span>✦</span></div><div><strong>LabPilot Agent</strong><small>当前任务的实验领航员</small></div><span className="agent-online" /></div><div className="agent-context"><span className="section-kicker">CURRENT CONTEXT</span><p>正在关注 <b>Step {selected.id} · {selected.title}</b></p><div><span>指导书要求</span><span>历史问题</span><span>提交证据</span></div></div>
        <div className="agent-body"><div className="agent-status"><span className={`status-beacon ${stage}`} />{stage === 'checked' ? '本步检查已完成' : stage === 'diagnosis' ? '已定位一个可能问题' : '已准备好协助当前任务'}</div>
          <AgentTrace events={trace} busy={agentBusy} />
          <div className="agent-question-panel"><div><span className="card-eyebrow">ASK LABPILOT</span><strong>不只是纠错，也可以直接提问</strong></div><textarea aria-label="询问 Agent" value={agentQuestion} disabled={agentBusy} onChange={event => setAgentQuestion(event.target.value)} placeholder="例如：为什么角点必须保持同一顺序？" /><button className="button secondary full" disabled={agentBusy || !agentQuestion.trim()} onClick={askAgentQuestion}>{agentBusy ? 'Agent 思考中…' : '提问并结合当前步骤回答 →'}</button></div>
          {questionResponse && <div className="question-answer-card"><span className="card-eyebrow">学生提问 · {questionResponse.source === 'model' ? 'Agent' : 'Fallback'}</span><h3>{questionResponse.answer}</h3>{questionResponse.learning_points?.map(point => <p key={point}>· {point}</p>)}{questionResponse.suggested_check && <div className="diagnosis-action next"><strong>建议验证</strong><p>{questionResponse.suggested_check}</p></div>}</div>}{state.imageAnalysis && <div className="image-analysis-card"><span className="card-eyebrow">图片问答 · {state.imageAnalysis.source === 'model' ? '千问视觉模型' : 'Fallback'}</span><h3>{state.imageAnalysis.image_summary || state.imageAnalysis.diagnosis}</h3>{state.imageAnalysis.image_findings?.map(finding => <p key={finding}>· {finding}</p>)}{state.imageAnalysis.source === 'fallback' && state.imageAnalysis.diagnosis && <p className="image-analysis-reason">{state.imageAnalysis.diagnosis}</p>}{state.imageAnalysis.next_action && <div className="diagnosis-action next"><strong>下一步检查</strong><p>{state.imageAnalysis.next_action}</p></div>}</div>}
          {state.resultChecked ? <div className="diagnosis-complete-card"><span className="completion-mark">✓</span><span className="card-eyebrow">学生自测记录</span><h3>本步自测记录已提交</h3><p>{state.selfTestEvidence || '已提交结果检查说明。'}</p></div> : diagnosis && state.diagnosisShown ? <DiagnosisCard diagnosis={diagnosis} fallbackLocation={`Step ${selected.id} · ${selected.title}`} /> : !questionResponse && !state.imageAnalysis && <div className="agent-empty"><div className="agent-spark">✧</div><h3>遇到问题，先从当前步骤开始。</h3><p>输入代码或报错文本，也可以上传图片描述现象，或直接向 Agent 提问。</p></div>}
          {agentError && <div className="agent-error" role="alert">{agentError}</div>}
          <div className="agent-buttons">{state.diagnosisShown && !state.resultChecked && <><button className="button secondary full" disabled={agentBusy || state.hintLevel >= 3} onClick={requestHint}>{agentBusy ? '正在请求提示…' : '给我下一层提示'} <span>{state.hintLevel}/3</span></button>{isDemo && selected.id === 3 && !state.codeModified && !state.revisionSubmitted && <button className="button secondary full" onClick={() => setState({ codeSnippet: correctedCode, codeModified: true })}>演示：按提示修改代码 <span>✎</span></button>}{state.codeModified && <p className="agent-next-step">内容已修改。再次提交诊断后，还需要单独记录自测结果。</p>}</>}{!state.diagnosisShown && <p className="agent-next-step">提交当前内容后，我会结合本步要求说明问题位置和下一项检查。</p>}</div>
        </div><ActivityTimeline refreshKey={state.previousErrors.length + state.hintRequests + state.selfTestedSteps.length + state.completedSteps.length} /><div className="agent-footer"><span>ⓘ</span> 诊断与提示由后端 Agent 处理；模型不可用时使用 Fallback。<button onClick={reset}>重置演示</button></div></aside>
    </div>

    {materialOpen && <div className="drawer-backdrop" onClick={() => setMaterialOpen(false)}><aside className="material-drawer" onClick={event => event.stopPropagation()}><div className="drawer-heading"><div><span className="section-kicker">EXPERIMENT MATERIALS</span><h2>实验资料</h2></div><button className="plain-close" onClick={() => setMaterialOpen(false)}>×</button></div><div className="material-file"><span>▤</span><div><strong>{sessionExperiment.document}</strong><small>指导书 · {isDemo ? '演示材料' : '上传材料'}</small></div></div><h3>实验目标</h3><p>{sessionExperiment.goal}</p><h3>实验环境</h3><p>{sessionExperiment.environment}</p><h3>最终提交物</h3>{sessionExperiment.deliverables.map(item => <div className="deliverable" key={item}><span>✓</span>{item}</div>)}<Link className="button secondary full" to="/experiments/review" onClick={() => setMaterialOpen(false)}>查看解析结果</Link></aside></div>}
  </div>
}
