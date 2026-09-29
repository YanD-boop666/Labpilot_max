import type { CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { reportOutline } from '../data/mock'
import { useDemo } from '../state/demo'
import { getSessionExperiment, getSessionSteps } from '../utils/experimentSession'
import { buildLearningInsight } from '../utils/learningInsight'

function Stars({ score }: { score: number }) {
  return <span className="insight-stars" aria-label={`${score} / 5`}>{'★'.repeat(score)}<span>{'☆'.repeat(5 - score)}</span></span>
}

export function CompletedPage() {
  const { state } = useDemo()
  const sessionExperiment = getSessionExperiment(state.parsedExperiment, state.documentName, state.documentSource)
  const insight = buildLearningInsight(state, getSessionSteps(state.parsedExperiment))
  const completed = insight.completionPercent === 100
  const outline = state.documentSource === 'demo' || state.documentName === 'LabPilot_OpenCV_透视变换_演示指导书.txt' ? reportOutline : ['一、实验目标与运行环境', '二、任务步骤与方法', '三、实现过程与关键内容', '四、运行结果与要求对照', '五、问题处理过程与学习总结']
  const hasLearningRecord = state.previousErrors.length > 0 || state.hintRequests > 0 || state.successfulFixes > 0 || state.resultChecked

  if (!hasLearningRecord) return <div className="page-container flow-page"><div className="breadcrumb"><Link to="/">首页</Link><span>／</span><b>学习分析</b></div><section className="panel review-empty"><span className="section-kicker">LEARNING INSIGHT</span><h1>还没有可分析的实验记录</h1><p>先在工作台提交问题或完成步骤，LabPilot 才能整理本次学习过程。</p><Link className="button primary" to="/experiments/demo/workspace">返回实验工作台 →</Link></section></div>

  return <div className="page-container completed-page">
    <div className="breadcrumb"><Link to="/">首页</Link><span>／</span><Link to="/experiments/demo/workspace">实验工作台</Link><span>／</span><b>学习分析</b></div>

    <section className="completion-banner insight-banner">
      <div className="insight-banner-copy"><span className="completion-mark">✦</span><span className="section-kicker">LEARNING INSIGHT · 实验学习分析</span><h1>{state.demoCompletionPreset ? '预置实验完成记录与学习分析。' : completed && state.documentSource === 'demo' ? '五步演示已完成，学习记录已整理。' : completed ? '实验完成，学习收获已整理。' : '本次实验的学习分析已生成。'}</h1><p>{sessionExperiment.title} · {state.demoCompletionPreset ? '全部步骤进度为比赛演示预置数据；诊断与修改次数来自本次现场互动。' : '根据本次步骤记录、诊断和提示请求生成；演示记录模板不等于本机运行证据，分析仅使用规则统计。'}</p><Link className="button light" to="/experiments/demo/workspace">返回实验工作台 →</Link></div>
      <div className="completion-ring" style={{ '--completion': `${insight.completionPercent}%` } as CSSProperties}><div><strong>{insight.completionPercent}<small>%</small></strong><span>实验完成度</span></div></div>
    </section>

    <section className="insight-metrics" aria-label="实验过程统计">
      <article className="panel insight-metric"><span className="metric-icon progress">↗</span><span className="metric-label">实验完成度</span><strong>{insight.completionPercent}<small>%</small></strong><div className="metric-track"><i style={{ width: `${insight.completionPercent}%` }} /></div></article>
      <article className="panel insight-metric"><span className="metric-icon hints">✧</span><span className="metric-label">Agent 提示次数</span><strong>{insight.hintCount}<small>次</small></strong><span className="metric-caption">按成功返回的提示请求统计</span></article>
      <article className="panel insight-metric"><span className="metric-icon errors">⌕</span><span className="metric-label">错误诊断次数</span><strong>{insight.diagnosisCount}<small>次</small></strong><span className="metric-caption">按提交诊断并获得结果统计</span></article>
      <article className="panel insight-metric"><span className="metric-icon fixes">✓</span><span className="metric-label">成功修改次数</span><strong>{insight.successfulFixes}<small>次</small></strong><span className="metric-caption">修改后通过步骤复验的次数</span></article>
    </section>

    <section className="insight-analysis-grid">
      <article className="panel insight-panel">
        <div className="insight-panel-heading"><div><span className="section-kicker">ERROR PATTERNS</span><h2>常见错误类别</h2></div><span className="insight-count">{insight.diagnosisCount} 条记录</span></div>
        {insight.commonErrors.length > 0 ? <div className="error-pattern-list">{insight.commonErrors.slice(0, 4).map(error => <div className="error-pattern" key={error.label}><div><strong>{error.label}</strong><span>{error.count} 次 · {error.share}%</span></div><div className="pattern-track"><i style={{ width: `${error.share}%` }} /></div></div>)}</div> : <div className="insight-empty"><span>✓</span><p>还没有错误诊断记录。继续完成实验后，这里会汇总出现较多的问题类型。</p></div>}
        <div className="leading-issue"><span>主要问题</span><strong>{insight.leadingIssue}</strong></div>
      </article>

      <article className="panel insight-panel">
        <div className="insight-panel-heading"><div><span className="section-kicker">KNOWLEDGE CHECK</span><h2>可能需要巩固的知识点</h2></div><span className="insight-count">规则估算</span></div>
        <div className="knowledge-list">{insight.knowledgeAreas.map(area => <div className="knowledge-row" key={area.label}><div className="knowledge-row-heading"><strong>{area.label}</strong><Stars score={area.score} /></div><p>{area.note}</p></div>)}</div>
        <div className="focus-recommendation"><span className="focus-symbol">↗</span><div><span>下一步建议</span><p>优先复习「{insight.nextFocus.label}」：{insight.nextFocus.note}</p></div></div>
      </article>
    </section>

    <section className="panel learning-reflection">
      <div><span className="section-kicker">LEARNING REFLECTION</span><h2>把一次排错，变成可复用的方法</h2><p>LabPilot 根据本次实验的过程数据整理复盘要点，帮助你回看解决问题的路径。</p></div>
      <div className="reflection-points"><div><span>01</span><div><strong>本次关注</strong><p>{insight.commonErrors[0] ? `诊断记录中出现较多的是「${insight.commonErrors[0].label}」。` : '本次没有记录到集中出现的错误类别。'}</p></div></div><div><span>02</span><div><strong>你的处理过程</strong><p>Agent 共提供 {insight.hintCount} 次提示；有 {insight.successfulFixes} 次修改在复验中通过。</p></div></div><div><span>03</span><div><strong>建议继续练习</strong><p>{insight.nextFocus.note}</p></div></div></div>
    </section>

    <section className="panel outline-panel"><div><span className="section-kicker">REPORT OUTLINE</span><h2>实验报告大纲</h2><p>将实验目标、解决的问题和复验结果整理成可提交的报告结构。</p></div><ol>{outline.map(item => <li key={item}>{item}</li>)}</ol></section>
  </div>
}
