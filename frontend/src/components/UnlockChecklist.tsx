type UnlockChecklistProps = {
  parsed: boolean
  evidencePassed: boolean
}

/** 说明"为什么还不能进入下一步"，把灰按钮的原因摆出来。 */
export function UnlockChecklist({ parsed, evidencePassed }: UnlockChecklistProps) {
  const items = [
    { label: '实验要求已解析', state: parsed ? 'ok' : 'todo' },
    { label: '运行证据通过', state: evidencePassed ? 'ok' : 'todo' },
    { label: '教师复核（可选）', state: 'optional' },
  ] as const
  const missing = items.filter(item => item.state === 'todo').map(item => item.label)

  return <div className="unlock-check">
    <span className="unlock-title">解锁下一步需要</span>
    <ul className="unlock-list">
      {items.map(item => <li key={item.label} className={`unlock-${item.state}`}>
        <span className="unlock-icon">{item.state === 'ok' ? '✓' : item.state === 'todo' ? '·' : '—'}</span>
        {item.label}
      </li>)}
    </ul>
    {missing.length > 0
      ? <p className="unlock-hint">还差：{missing.join('、')}</p>
      : <p className="unlock-hint done">条件已满足，可以进入下一步。</p>}
  </div>
}
