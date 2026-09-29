import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useDemo } from '../state/demo'
import { getSessionExperiment, getSessionSteps } from '../utils/experimentSession'

export function HomePage() {
  const { state, reset } = useDemo()
  const encouragements = ['先跑起来，再一步步变准确。', '今天也把一个问题弄明白。', '你的下一次运行，离正确更近一步。', '别停在报错前，继续追到原因。']
  const [encouragementIndex, setEncouragementIndex] = useState(0)
  useEffect(() => {
    const timer = window.setInterval(() => setEncouragementIndex(index => (index + 1) % encouragements.length), 3200)
    return () => window.clearInterval(timer)
  }, [])
  const sessionExperiment = getSessionExperiment(state.parsedExperiment, state.documentName, state.documentSource)
  const sessionSteps = getSessionSteps(state.parsedExperiment)
  const activeStep = sessionSteps.find(step => step.id === state.selectedStep) || sessionSteps[0]
  const completion = Math.round(state.completedSteps.length / sessionSteps.length * 100)
  return <div className="page-container home-page">
    <div className="eyebrow">AI 实验助教 · 从理解任务到完成实验</div>
    <div className="encouragement-rail" aria-live="polite"><span className="encouragement-dot" />{encouragements[encouragementIndex]}<span className="encouragement-track" /></div>
    <section className="home-hero">
      <div>
        <h1>让每一步实验，<br /><span>都有清晰的下一步。</span></h1>
        <p>解析指导书，跟进实验步骤，定位运行问题，检查提交结果。LabPilot 陪你完成整次实验。</p>
        <div className="hero-actions">
          <Link className="button primary" to="/experiments/new" onClick={reset}>＋ 新建实验</Link>
          <Link className="button secondary" to="/experiments/demo/workspace">进入实验工作台 <span>↗</span></Link>
        </div>
      </div>
      <div className="hero-graphic" aria-hidden="true">
        <div className="graphic-grid" />
        <div className="graphic-card first"><span className="small-check">✓</span><span>理解实验要求</span><b>已完成</b></div>
        <div className="graphic-card second"><span className="graphic-pulse" /><span>定位当前问题</span><b>进行中</b></div>
        <div className="graphic-card third"><span className="graphic-empty" /><span>检查实验结果</span><b>下一步</b></div>
        <div className="graphic-caption">EXPERIMENT IN PROGRESS <span>{String(state.completedSteps.length).padStart(2, '0')} / {String(sessionSteps.length).padStart(2, '0')}</span></div>
      </div>
    </section>
    <section className="section-heading"><div><span className="section-kicker">CONTINUE YOUR WORK</span><h2>继续你的实验</h2></div><span className="muted">1 个{state.documentSource === 'demo' ? '演示' : '已上传'}实验</span></section>
    <Link to="/experiments/demo/workspace" className="experiment-card">
      <div className="experiment-icon">LAB</div>
      <div className="experiment-card-main"><div className="card-topline"><span className="tag subtle">{sessionExperiment.course}</span><span className="muted">{state.documentSource === 'demo' ? '演示实验' : '已上传指导书'}</span></div><h3>{sessionExperiment.title}</h3><p>当前任务：Step {activeStep.id} {activeStep.title} · {activeStep.subtitle}</p><div className="mini-progress"><span style={{ width: `${completion}%` }} /></div></div>
      <div className="experiment-card-end"><strong>{state.completedSteps.length} / {sessionSteps.length}</strong><span>步骤已验收</span><span className="round-arrow">↗</span></div>
    </Link>
    <p className="demo-note">指导书解析、错误诊断和提示由后端 Agent 处理；模型不可用时自动使用 Fallback。步骤复验仍为模拟验收。</p>
  </div>
}
