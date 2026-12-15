import { Link } from 'react-router-dom'

type ProjectHeaderProps = {
  course: string
  code: string
  title: string
  documentName: string
  documentSource: 'demo' | 'upload'
  completed: number
  total: number
  currentStepLabel: string
  diagnosisCount: number
  hintCount: number
  verifiedSteps: number
  savedAt: number
  onOpenMaterials: () => void
}

function formatTime(timestamp: number): string {
  const date = new Date(timestamp)
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}

/**
 * 实验项目头：把"这是在做一个什么实验项目"讲清楚——课程、编号、指导书、进度与会话状态。
 * 数据全部来自当前会话，不虚构班级/学号等未接入的信息。
 */
export function ProjectHeader({
  course,
  code,
  title,
  documentName,
  documentSource,
  completed,
  total,
  currentStepLabel,
  diagnosisCount,
  hintCount,
  verifiedSteps,
  savedAt,
  onOpenMaterials,
}: ProjectHeaderProps) {
  const percent = total > 0 ? Math.round((completed / total) * 100) : 0

  return <section className="project-header" aria-label="实验项目信息">
    <div className="project-header-main">
      <div className="project-eyebrow">
        <Link to="/">我的实验</Link>
        <span>／</span>
        <b>{code}</b>
      </div>
      <h1>{title}</h1>
      <div className="project-meta">
        <span className="tag subtle">{course}</span>
        <span className="project-meta-item">指导书 <b>{documentName}</b><i>{documentSource === 'demo' ? '演示材料' : '已上传'}</i></span>
        <span className="project-meta-item">当前任务 <b>Step {currentStepLabel}</b></span>
      </div>
    </div>

    <div className="project-header-side">
      <div className="project-progress">
        <div className="project-progress-number"><strong>{completed}<em>/{total}</em></strong><span>步骤已验收</span></div>
        <div className="project-progress-track"><span style={{ width: `${percent}%` }} /></div>
      </div>
      <dl className="project-stats">
        <div><dt>运行诊断</dt><dd>{diagnosisCount}</dd></div>
        <div><dt>提示请求</dt><dd>{hintCount}</dd></div>
        <div><dt>已验收</dt><dd>{verifiedSteps}</dd></div>
      </dl>
      <div className="project-actions">
        <span className="project-session" title="状态保存在本机浏览器，刷新不会丢失">本地会话 · {formatTime(savedAt)} 保存</span>
        <button className="icon-button" title="查看实验资料" onClick={onOpenMaterials}>▤ <span>实验资料</span></button>
      </div>
    </div>
  </section>
}
