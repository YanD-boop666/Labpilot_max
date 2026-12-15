import { Link, NavLink } from 'react-router-dom'
import type { ReactNode } from 'react'

export function AppShell({ children }: { children: ReactNode }) {
  return <div className="app-shell">
    <header className="site-header">
      <Link to="/" className="brand" aria-label="LabPilot 首页">
        <span className="brand-mark"><span className="brand-orbit" /></span>
        <span>LabPilot <small>智实验</small></span>
      </Link>
      <nav className="top-nav" aria-label="主导航">
        <NavLink to="/" end>首页</NavLink>
        <NavLink to="/experiments/demo/workspace">实验工作台</NavLink>
        <NavLink to="/teacher">教师视图</NavLink>
      </nav>
      <span className="demo-pill"><span className="demo-dot" /> LabPilot Agent 工作台</span>
    </header>
    <main>{children}</main>
  </div>
}
