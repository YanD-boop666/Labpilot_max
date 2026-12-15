import React, { useEffect } from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom'
import { DemoProvider } from './state/demo'
import { AppShell } from './ui/AppShell'
import { HomePage } from './pages/HomePage'
import { NewExperimentPage } from './pages/NewExperimentPage'
import { ReviewPage } from './pages/ReviewPage'
import { WorkspacePage } from './pages/WorkspacePage'
import { CompletedPage } from './pages/CompletedPage'
import { TeacherPage } from './pages/TeacherPage'
import './styles.css'
import './responsive.css'

function ScrollToTop() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])
  return null
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <ScrollToTop />
      <DemoProvider>
        <AppShell>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/experiments/new" element={<NewExperimentPage />} />
            <Route path="/experiments/review" element={<ReviewPage />} />
            <Route path="/experiments/demo/workspace" element={<WorkspacePage />} />
            <Route path="/experiments/demo/completed" element={<CompletedPage />} />
            <Route path="/teacher" element={<TeacherPage />} />
            <Route path="*" element={<HomePage />} />
          </Routes>
        </AppShell>
      </DemoProvider>
    </BrowserRouter>
  </React.StrictMode>,
)
