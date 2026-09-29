import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { demoStep1Code, experiment, mockGuideText } from '../data/mock'
import { parseUploadedGuide, runAgent } from '../api/agent'
import { useDemo } from '../state/demo'

export function NewExperimentPage() {
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()
  const { state, setState } = useDemo()
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const parse = async () => {
    setBusy(true)
    setError('')
    const context = {
      experiment: { name: experiment.title, goal: experiment.goal, environment: experiment.environment },
      current_step: {},
      experiment_requirements: { final_deliverables: experiment.deliverables },
      student_input: '请从实验指导书提取目标、环境、任务步骤和最终提交物。',
      previous_errors: [],
      progress: { completed_steps: 0, total_steps: 0 },
    }
    try {
      const response = selectedFile
        ? await parseUploadedGuide(selectedFile, { ...context, experiment: {}, experiment_requirements: {} })
        : await runAgent('parse_experiment', { ...context, material_text: mockGuideText })
      setState({
        documentName: selectedFile?.name || experiment.document,
        documentSource: selectedFile ? 'upload' : 'demo',
        parsedExperiment: response,
        agentResponse: null,
        selectedStep: 1,
        completedSteps: [],
        submittedFile: '',
        codeSnippet: selectedFile ? '' : demoStep1Code,
        evidenceStepId: 1,
        codeModified: false,
        diagnosisShown: false,
        lastSubmittedCode: '',
        revisionSubmitted: false,
        selfTestEvidence: '',
        selfTestPassed: false,
        selfTestedSteps: [],
        hintLevel: 0,
        hintRequests: 0,
        successfulFixes: 0,
        demoCompletionPreset: false,
        resultChecked: false,
        previousErrors: [],
        imageName: '',
        imageDataUrl: '',
        imageAnalysis: null,
      })
      navigate('/experiments/review')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Agent 服务暂时无法连接，请确认后端已启动。')
    } finally {
      setBusy(false)
    }
  }
  return <div className="page-container flow-page">
    <div className="breadcrumb"><Link to="/">首页</Link><span>／</span><b>新建实验</b></div>
    <div className="flow-header"><span className="section-kicker">CREATE EXPERIMENT · 01 / 02</span><h1>从实验指导书开始</h1><p>上传老师提供的材料，先明确目标、步骤和需要提交的内容。</p></div>
    <div className="flow-grid">
      <section className="panel upload-panel"><div className="panel-label">01 · 实验材料</div><h2>上传实验指导书</h2><p className="muted">支持 PDF、DOCX 或文本文件；后端提取文字后由 LabPilot Agent 解析。</p>
        <input ref={inputRef} type="file" accept=".pdf,.docx,.txt" className="visually-hidden" disabled={busy} onChange={event => { const file = event.target.files?.[0]; if (file) { setSelectedFile(file); setError('') } }} />
        <button className="dropzone" disabled={busy} onClick={() => { if (inputRef.current) { inputRef.current.value = ''; inputRef.current.click() } }}><span className="upload-icon">↑</span><strong>点击选择指导书</strong><span>PDF / DOCX / TXT</span></button>
        <div className="selected-file"><span>▤</span><div><strong>{selectedFile?.name || experiment.document}</strong><small>{selectedFile ? '文件将在本机后端提取文字并解析' : '未选择本地文件；点击解析将使用内置演示指导书'}</small></div><span className="file-ready">已就绪</span></div>
        {!selectedFile && state.parsedExperiment && <Link className="text-link" to="/experiments/review">查看上次解析结果 ↗</Link>}
        {error && <div className="agent-error" role="alert">{error}</div>}
        <button className="button primary full" onClick={parse} disabled={busy} aria-busy={busy}>{busy ? 'LabPilot Agent 正在解析…' : '解析指导书并生成实验步骤'} <span>{busy ? '···' : '→'}</span></button>
      </section>
      <aside className="panel flow-aside"><div className="panel-label">LABPILOT 将为你整理</div><div className="aside-item"><span>01</span><div><strong>实验目标与环境</strong><p>先弄清楚要完成什么。</p></div></div><div className="aside-item"><span>02</span><div><strong>任务步骤与完成标准</strong><p>将要求拆成可执行的小步骤。</p></div></div><div className="aside-item"><span>03</span><div><strong>最终提交物</strong><p>减少做完后才发现遗漏。</p></div></div></aside>
    </div>
  </div>
}
