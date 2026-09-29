import { Link } from 'react-router-dom'
import { experiment, steps } from '../data/mock'
import { useDemo } from '../state/demo'

export function ReviewPage() {
  const { state } = useDemo()
  const parsed = state.parsedExperiment?.action === 'parse_experiment' ? state.parsedExperiment : null
  if (!parsed) return <div className="page-container flow-page"><div className="breadcrumb"><Link to="/">首页</Link><span>／</span><b>确认实验要求</b></div><section className="panel review-empty"><span className="section-kicker">EXPERIMENT MATERIAL</span><h1>还没有解析实验指导书</h1><p>先上传材料，LabPilot 才能生成本次实验的目标与步骤。</p><Link className="button primary" to="/experiments/new">前往上传指导书 →</Link></section></div>
  const title = parsed?.experiment_name || experiment.title
  const goal = parsed?.experiment_goal || experiment.goal
  const environment = parsed?.environment?.join(' · ') || experiment.environment
  const generatedSteps = parsed?.steps?.length ? parsed.steps : steps.map(step => ({ id: step.id, title: step.title, objective: step.description, acceptance_criteria: [step.requirement], deliverable: step.deliverable }))
  const deliverables = parsed?.final_deliverables?.length ? parsed.final_deliverables : experiment.deliverables
  return <div className="page-container flow-page">
    <div className="breadcrumb"><Link to="/">首页</Link><span>／</span><Link to="/experiments/new">新建实验</Link><span>／</span><b>确认实验要求</b></div>
    <div className="flow-header"><span className="section-kicker">REVIEW EXPERIMENT · 02 / 02</span><h1>先确认这次实验要做什么</h1><p>核对 Agent 提取的实验要求与步骤后，再进入工作台。</p></div>
    <div className="review-layout">
      <div className="review-main"><section className="panel"><div className="panel-label">实验概览 <span className={`tag ${parsed?.source === 'model' ? 'green' : 'amber'}`}>{parsed?.source === 'model' ? 'Agent 解析' : 'Fallback 解析'}</span></div><h2>{title}</h2><div className="info-grid"><div><span>实验目标</span><p>{goal}</p></div><div><span>实验环境</span><p>{environment}</p></div></div></section>
        <section className="panel"><div className="panel-label">Agent 生成任务规划 · {generatedSteps.length} 个步骤</div><div className="review-steps">{generatedSteps.map(step => <div key={step.id}><span className="number-square">{String(step.id).padStart(2, '0')}</span><div><strong>{step.title}</strong><p>{step.objective || step.acceptance_criteria?.[0] || '按指导书要求完成本步骤'}</p></div><span className="muted">→</span></div>)}</div></section>
      </div>
      <aside className="panel review-side"><div className="panel-label">提交清单</div>{deliverables.map(item => <div className="deliverable" key={item}><span>✓</span>{item}</div>)}<div className="side-divider" /><small className="muted">当前文件</small><p className="file-name">▤ {state.documentName}</p><Link className="button primary full" to="/experiments/demo/workspace">确认要求并进入工作台 <span>→</span></Link><Link className="text-link" to="/experiments/new">返回更换材料</Link></aside>
    </div>
  </div>
}
