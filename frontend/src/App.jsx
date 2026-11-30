import { lazy, Suspense } from 'react'
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { NetBadge } from './components/Badges.jsx'
import { useOnline, useQueue } from './hooks.js'
import { useI18n } from './i18n/index.jsx'
import { LANGUAGES } from './i18n/strings.js'
import Audit from './pages/Audit.jsx'
import Field from './pages/Field.jsx'

// The command dashboard pulls in MapLibre (big), so it loads only when opened.
const Command = lazy(() => import('./pages/Command.jsx'))

export default function App() {
  const { t, lang, setLang } = useI18n()
  const online = useOnline()
  const queue = useQueue()
  const pending = queue.filter((i) => i.status === 'pending').length

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <strong>SAMANVAY</strong>
          <span className="tagline">{t('app.tagline')}</span>
        </div>
        <nav>
          <NavLink to="/field">{t('nav.field')}</NavLink>
          <NavLink to="/command">{t('nav.command')}</NavLink>
          <NavLink to="/audit">{t('nav.audit')}</NavLink>
        </nav>
        <div className="topbar-right">
          <NetBadge online={online} pending={pending} />
          <select value={lang} onChange={(e) => setLang(e.target.value)} aria-label={t('common.language')}>
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
        </div>
      </header>
      <main>
        <Suspense fallback={<p className="page">Loading…</p>}>
          <Routes>
            <Route path="/" element={<Navigate to="/command" replace />} />
            <Route path="/field" element={<Field />} />
            <Route path="/command" element={<Command />} />
            <Route path="/audit" element={<Audit />} />
            <Route path="*" element={<p className="page">Page not found.</p>} />
          </Routes>
        </Suspense>
      </main>
    </div>
  )
}
