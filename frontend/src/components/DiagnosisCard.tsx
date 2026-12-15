import type { AgentResponse } from '../api/agent'

type DiagnosisCardProps = {
  diagnosis: AgentResponse
  fallbackLocation: string
}

const severityLabels = {
  low: '低',
  medium: '中',
  high: '高',
} as const

const problemTypeLabels: Record<string, string> = {
  point_order: '点位顺序错误',
  runtime_error: '运行错误',
  incorrect_output: '输出结果不正确',
  insufficient_evidence: '证据不足',
  evidence_insufficient: '证据不足',
  evidence_inconsistent: '证据前后不一致',
  evidence_ok: '证据校验通过',
  input_error: '输入数据异常',
  shape_mismatch: '数据形状不匹配',
  dependency_error: '依赖或环境错误',
  logic_error: '逻辑错误',
  syntax_error: '语法或拼写错误',
  algorithm_error: '算法实现问题',
  unknown: '待进一步确认',
}

// 模型有时会直接回英文枚举值，这里统一翻成人话，避免代码值出现在界面上
const nextActionLabels: Record<string, string> = {
  check_correspondence: '核对源点与目标点的对应关系',
  request_execution_evidence: '先补一次真实运行证据',
  review_material: '回到指导书确认本步要求',
  rerun_and_verify: '重新运行并核对输出',
  compare_with_expected: '把实际输出与预期结果逐项对照',
  ask_teacher: '带着证据请教师复核',
}

const CHINESE = /[\u4e00-\u9fa5]/

/** 已知枚举翻中文；模型已给中文就原样用；纯英文标识不直接上屏。 */
function humanize(value: string | undefined, labels: Record<string, string>, fallback: string): string {
  const text = (value ?? '').trim()
  if (!text) return fallback
  const key = text.toLowerCase().replace(/[\s-]+/g, '_')
  if (labels[key]) return labels[key]
  if (CHINESE.test(text)) return text
  return fallback
}

export function DiagnosisCard({ diagnosis, fallbackLocation }: DiagnosisCardProps) {
  const rulePassed = diagnosis.problem_type === 'demo_rule_pass'
  const severity = diagnosis.severity ?? 'medium'
  const causes = diagnosis.possible_causes?.filter(Boolean) ?? []
  const problemType = humanize(diagnosis.problem_type, problemTypeLabels, '待确认的问题类型')
  const nextAction = humanize(diagnosis.next_action, nextActionLabels, '按上述建议完成一次验证后重新提交。')

  return <section className={`diagnosis-card severity-${severity} ${rulePassed ? 'demo-rule-pass' : ''}`} aria-label={rulePassed ? '演示规则复验卡' : 'AI 实验诊断卡'}>
    <header className="diagnosis-card-header">
      <div className="diagnosis-title-group">
        <span className="diagnosis-icon" aria-hidden="true">{rulePassed ? '✓' : '⌕'}</span>
        <div>
          <span className="card-eyebrow">{rulePassed ? '演示规则复验' : 'AI 实验诊断'}</span>
          <strong>{rulePassed ? '点位顺序检查通过' : '已发现一个待检查问题'}</strong>
        </div>
      </div>
      {!rulePassed && <span className={`severity-badge ${severity}`}><i />{severityLabels[severity]}严重度</span>}
    </header>

    <h3 className="diagnosis-summary">{diagnosis.diagnosis || 'Agent 已定位到一个可能的问题。'}</h3>

    <div className="diagnosis-facts">
      <div><span>{rulePassed ? '检查步骤' : '问题位置'}</span><strong>{diagnosis.step || fallbackLocation}</strong></div>
      <div><span>{rulePassed ? '检查范围' : '错误类型'}</span><strong>{rulePassed ? '静态代码 · 四角对应' : problemType}</strong></div>
    </div>

    <div className="diagnosis-section">
      <span className="diagnosis-section-label">{rulePassed ? '结论边界' : '可能原因'}</span>
      {causes.length > 0
        ? <ul className="diagnosis-causes">{causes.slice(0, 3).map((cause, index) => <li key={`${index}-${cause}`}>{cause}</li>)}</ul>
        : <p className="diagnosis-detail">{rulePassed ? '仅确认示例代码中四个目标点的排列；尚未执行代码或检查实际结果图。' : 'Agent 尚未确认具体原因，请结合本步要求检查。'}</p>}
    </div>

    <div className="diagnosis-action check">
      <span className="action-marker">1</span>
      <div><span className="diagnosis-section-label">建议检查</span><p>{diagnosis.suggested_check || diagnosis.hint || '对照本步完成标准，检查输入、关键变量和预期输出。'}</p></div>
    </div>

    <div className="diagnosis-action next">
      <span className="action-marker">→</span>
      <div><span className="diagnosis-section-label">下一步行动</span><p title={diagnosis.next_action || undefined}>{nextAction}</p></div>
    </div>

    <footer className="diagnosis-card-footer">
      <span className={`diagnosis-source ${diagnosis.source}`}>{rulePassed ? '演示规则 Fallback' : diagnosis.source === 'model' ? '模型分析' : '本地 Fallback'}</span>
      <span>基于当前步骤与提交内容</span>
    </footer>
  </section>
}
