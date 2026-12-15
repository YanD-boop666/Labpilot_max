import { useState } from 'react'
import { runEvidence, type EvidenceResult } from '../api/agent'

type EvidencePanelProps = {
  code: string
  stepId: number
  experimentCode: string
  assets?: string[]
  disabled?: boolean
  onPassed: (evidence: EvidenceResult) => void
  /** 输入图像地址：用于和本次运行产物做左右对比 */
  inputImage?: string
}

/**
 * 在服务器沙箱里真实执行当前代码，并用后端断言核验产物。
 * 这里展示的是可审计的运行证据，而不是学生的文字自述。
 */
export function EvidencePanel({ code, stepId, experimentCode, assets, disabled, onPassed, inputImage }: EvidencePanelProps) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<EvidenceResult | null>(null)
  const [showOutput, setShowOutput] = useState(false)

  const execute = async () => {
    if (!code.trim() || busy) return
    setBusy(true)
    setError('')
    try {
      const evidence = await runEvidence({ code, step_id: stepId, experiment_code: experimentCode, assets })
      setResult(evidence)
      // 只有存在额外信息（多行输出或 stderr）时才默认展开，避免摘要与全文重复
      const extra = evidence.stdout.trim().split('\n').filter(Boolean).length > 1 || Boolean(evidence.stderr.trim())
      setShowOutput(!evidence.passed && extra)
      if (evidence.passed) onPassed(evidence)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '沙箱执行失败，请稍后重试。')
    } finally {
      setBusy(false)
    }
  }

  const failed = result ? result.checks.filter(check => !check.ok) : []
  const passedCount = result ? result.checks.length - failed.length : 0
  const imageArtifact = result?.artifacts.find(item => item.preview)
  const firstLine = (text: string) => text.split('\n').map(line => line.trim()).find(Boolean) ?? ''
  const outputSummary = !result
    ? ''
    : result.stderr.trim()
      ? `错误输出：${firstLine(result.stderr)}`
      : result.stdout.trim()
        ? `运行输出：${firstLine(result.stdout)}`
        : '（本次运行没有输出）'
  const hasOutputDetail = !result
    ? false
    : result.stdout.trim().split('\n').filter(Boolean).length > 1 || Boolean(result.stderr.trim())

  return <div className="evidence-run">
    <div className="evidence-run-head">
      <div>
        <span className="section-kicker">SANDBOX EVIDENCE · 真实执行</span>
        <h3>在服务器沙箱里运行这段代码</h3>
      </div>
      <button className="button primary small" disabled={busy || disabled || !code.trim()} onClick={() => void execute()}>
        {busy ? '沙箱执行中…' : result ? '重新运行 →' : '运行并核验断言 →'}
      </button>
    </div>
    <p className="evidence-run-note">
      执行会产出真实的标准输出与产物文件，再由后端断言核验。本步通过与否取决于可复现的运行证据，与文字描述无关。
    </p>
    {error && <p className="agent-error" role="alert">{error}</p>}
    {result && <>
      <div className={`evidence-verdict ${result.passed ? 'pass' : 'fail'}`}>
        <strong>{result.passed ? '本步验收通过' : `本步验收 ${passedCount} / ${result.checks.length} 通过`}</strong>
        <span>退出码 {result.exit_code} · {result.duration_ms} ms · 执行环境 {result.isolation === 'container' ? '容器沙箱' : '本机进程沙箱'}</span>
      </div>
      <ul className="evidence-checks">
        {result.checks.map((check, index) => <li key={`${index}-${check.name}`} className={check.ok ? 'ok' : 'bad'} title={check.name}>
          <span className="evidence-check-icon">{check.ok ? '✓' : '✕'}</span>
          <div>
            <strong>{check.label || check.name}</strong>
            <small>{check.detail}</small>
          </div>
        </li>)}
      </ul>
      {result.artifacts.length > 0 && <div className="evidence-artifacts">
        {result.artifacts.map(item => <span key={item.name} className="evidence-artifact">
          <b>{item.name}</b>
          <small>{item.width && item.height ? `${item.width}×${item.height}` : `${Math.max(1, Math.round(item.size / 1024))} KB`}</small>
        </span>)}
      </div>}
      {imageArtifact && <div className="evidence-compare">
        {inputImage && <>
          <figure className="evidence-compare-item">
            <img src={inputImage} alt="输入图像" />
            <figcaption>输入图像 <small>实验素材</small></figcaption>
          </figure>
          <span className="evidence-compare-arrow" aria-hidden="true">→</span>
        </>}
        <figure className="evidence-compare-item">
          <img src={imageArtifact.preview} alt="本次运行产物" />
          <figcaption>
            本次运行产物
            <small>{imageArtifact.name}{imageArtifact.width && imageArtifact.height ? ` · ${imageArtifact.width}×${imageArtifact.height}` : ''}</small>
          </figcaption>
        </figure>
      </div>}
      <div className="evidence-output">
        <p className={`evidence-output-summary ${result.stderr.trim() ? 'has-error' : ''}`}>{outputSummary}</p>
        {hasOutputDetail && <button className="evidence-output-toggle" onClick={() => setShowOutput(!showOutput)}>
          {showOutput ? '收起运行输出' : '查看完整运行输出'}
        </button>}
        {showOutput && <pre>{result.stdout || '（没有标准输出）'}{result.stderr ? `\n--- stderr ---\n${result.stderr}` : ''}</pre>}
      </div>
      {result.note && <p className="evidence-run-note">{result.note}</p>}
    </>}
  </div>
}
