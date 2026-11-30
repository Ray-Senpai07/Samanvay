import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import Field from './pages/Field.jsx'
import Command from './pages/Command.jsx'
import Audit from './pages/Audit.jsx'

export default function App() {
  return (
    <div className="app">
      <header className="topbar">
        <strong>SAMANVAY</strong>
        <nav>
          <NavLink to="/field">Field</NavLink>
          <NavLink to="/command">Command</NavLink>
          <NavLink to="/audit">Audit</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Navigate to="/command" replace />} />
          <Route path="/field" element={<Field />} />
          <Route path="/command" element={<Command />} />
          <Route path="/audit" element={<Audit />} />
          <Route path="*" element={<p>Page not found.</p>} />
        </Routes>
      </main>
    </div>
  )
}
