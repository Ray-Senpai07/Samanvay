// Laptop dashboard for the control room.
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, nowIso, uuid } from '../api.js'
import { LiveBadge } from '../components/Badges.jsx'
import IncidentCard from '../components/IncidentCard.jsx'
import MapView from '../components/MapView.jsx'
import { ActingAs } from '../components/UserPicker.jsx'
import { useConfig, useLiveState, useUser } from '../hooks.js'
import { useI18n } from '../i18n/index.jsx'
import { fmtTime } from '../lib/format.js'

export default function Command() {
  const { t } = useI18n()
  const config = useConfig()
  const { state, mode, refresh, clockOffset } = useLiveState()
  const [actor, setActor] = useUser('command')
  const [selected, setSelected] = useState(null)
  const [showResolved, setShowResolved] = useState(true)
  const [error, setError] = useState(null)

  const officers = config?.users.filter((u) => u.role !== 'VOLUNTEER') || []
  const me = actor || officers.find((u) => u.role === 'CONTROL_ROOM')

  const run = useCallback(
    async (fn) => {
      setError(null)
      try {
        await fn()
        await refresh()
      } catch (e) {
        setError(e.message)
      }
    },
    [refresh]
  )

  if (!config || !state) return <section className="page"><p>Loading dashboard… {mode === 'offline' && '(backend not reachable)'}</p></section>

  const incidents = state.incidents.filter((i) => showResolved || i.status !== 'RESOLVED')
  const action = (incident, kind, extra = {}) =>
    run(() => api(`/incidents/${incident.id}/${kind}`, { method: 'POST', body: { op_id: uuid(), actor: me.id, client_time: nowIso(), ...extra } }))

  return (
    <section className="command">
      <div className="command-head">
        <p className="framing">{t('framing')}</p>
        <div className="row gap">
          <LiveBadge mode={mode} />
          <ActingAs users={officers} user={me} onChange={setActor} />
        </div>
      </div>
      {error && <div className="toast bad" onClick={() => setError(null)}>⚠ {error}</div>}

      <div className="command-grid">
        <div className="col">
          <div className="card map-card">
            <MapView config={config} sectors={state.sectors} incidents={state.incidents} selectedId={selected} onSelect={setSelected} />
            <p className="warn small">⚠ {t('cmd.placeholder')}</p>
          </div>
          <DensityPanel sectors={state.sectors} thresholds={config.density_thresholds} actor={me} run={run} />
          {config.demo_mode && <DemoPanel scenario={state.scenario} run={run} />}
        </div>

        <div className="col">
          <div className="card">
            <div className="row between">
              <h2>
                {t('cmd.incidents')} ({state.incidents.filter((i) => i.status !== 'RESOLVED').length})
              </h2>
              <label className="check small">
                <input type="checkbox" checked={showResolved} onChange={(e) => setShowResolved(e.target.checked)} /> {t('cmd.showResolved')}
              </label>
            </div>
            {incidents.length === 0 && <p className="muted">{t('cmd.noIncidents')}</p>}
            <div className="incident-list">
              {incidents.map((i) => (
                <IncidentCard
                  key={i.id}
                  incident={i}
                  chain={config.escalation_chain}
                  users={config.users}
                  clockOffset={clockOffset}
                  selected={selected === i.id}
                  onSelect={setSelected}
                  onAssign={(x, assignee) => action(x, 'assign', { assignee })}
                  onAck={(x) => action(x, 'acknowledge')}
                  onResolve={(x) => action(x, 'resolve')}
                />
              ))}
            </div>
          </div>
          <Notifications items={state.notifications} />
          <Reports items={state.checklists} />
        </div>
      </div>
    </section>
  )
}

function DensityPanel({ sectors, thresholds, actor, run }) {
  const { t } = useI18n()
  const [drag, setDrag] = useState({})
  const timers = useRef({})

  useEffect(() => () => Object.values(timers.current).forEach(clearTimeout), [])

  const change = (s, value) => {
    setDrag((d) => ({ ...d, [s.id]: value }))
    clearTimeout(timers.current[s.id])
    timers.current[s.id] = setTimeout(async () => {
      await run(() => api(`/sectors/${s.id}/density`, { method: 'POST', body: { density: value, actor: actor.id } }))
      setDrag((d) => {
        const { [s.id]: _, ...rest } = d
        return rest
      })
    }, 250)
  }

  return (
    <div className="card">
      <h2>{t('cmd.density')}</h2>
      <p className="muted small">
        {t('cmd.densityNote')} {thresholds.note}
      </p>
      {sectors.map((s) => {
        const value = drag[s.id] ?? s.density
        const level = value > thresholds.critical ? 'critical' : value >= thresholds.warning ? 'warning' : value >= thresholds.watch ? 'watch' : 'normal'
        return (
          <div key={s.id} className="density-row">
            <span className="density-name">{s.name}</span>
            <input type="range" min="0" max="8" step="0.1" value={value} onChange={(e) => change(s, Number(e.target.value))} aria-label={s.name} />
            <span className="density-val" style={{ background: thresholds.colors[level] }}>
              {Number(value).toFixed(1)} · {t(`dens.${level}`)}
            </span>
          </div>
        )
      })}
      <div className="legend small">
        <span style={{ color: thresholds.colors.normal }}>● &lt;{thresholds.watch}</span>
        <span style={{ color: thresholds.colors.watch }}>● {thresholds.watch}–{thresholds.warning}</span>
        <span style={{ color: thresholds.colors.warning }}>● {thresholds.warning}–{thresholds.critical}</span>
        <span style={{ color: thresholds.colors.critical }}>● &gt;{thresholds.critical}</span>
      </div>
    </div>
  )
}

function Notifications({ items }) {
  const { t } = useI18n()
  return (
    <div className="card">
      <h2>💬 {t('cmd.notifications')}</h2>
      {items.length === 0 && <p className="muted">{t('cmd.noNotifications')}</p>}
      <div className="wa-feed">
        {items.slice(0, 15).map((n) => (
          <div key={n.id} className={`wa-msg ${n.status === 'FAILED' ? 'failed' : ''}`}>
            <div className="wa-to">
              To: <strong>{n.to_name}</strong>
            </div>
            <div>{n.message}</div>
            <div className="wa-meta">
              {n.channel} · {fmtTime(n.server_time)} {n.status === 'SENT' ? '✓✓' : '✗'}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

function Reports({ items }) {
  const { t } = useI18n()
  return (
    <div className="card">
      <h2>📋 {t('cmd.reports')}</h2>
      {items.length === 0 && <p className="muted">{t('cmd.noReports')}</p>}
      <ul className="reports">
        {items.map((c) => (
          <li key={c.id}>
            <div>
              <strong>{c.sector_name}</strong> · {c.submitted_by_name} · {fmtTime(c.server_time)}
              <div className="small">
                <span className="okc">✓ {c.passed_count}</span> <span className="badc">✗ {c.failed_count}</span>
              </div>
            </div>
            <a className="btn" href={`/api/checklists/${c.id}/report.pdf`}>
              ⬇ {t('cmd.download')}
            </a>
          </li>
        ))}
      </ul>
    </div>
  )
}

function DemoPanel({ scenario, run }) {
  const { t } = useI18n()
  const [confirmReset, setConfirmReset] = useState(false)
  return (
    <div className="card demo">
      <h2>🎬 {t('cmd.demo')}</h2>
      <div className="row gap">
        <button className="btn primary" disabled={scenario?.running} onClick={() => run(() => api('/demo/scenario', { method: 'POST' }))}>
          ▶ {t('cmd.runDemo')}
        </button>
        <button
          className={`btn ${confirmReset ? 'danger' : ''}`}
          disabled={scenario?.running}
          onClick={() => {
            if (!confirmReset) return setConfirmReset(true)
            setConfirmReset(false)
            run(() => api('/demo/reset', { method: 'POST' }))
          }}
          onBlur={() => setConfirmReset(false)}
        >
          {confirmReset ? '⚠ Click again to reset' : `↺ ${t('cmd.reset')}`}
        </button>
      </div>
      {scenario?.steps?.length > 0 && (
        <ol className="steps">
          {scenario.steps.map((s, idx) => (
            <li key={idx}>
              <span className="muted small">{fmtTime(s.time)}</span> {s.text}
            </li>
          ))}
          {scenario.running && <li className="muted">…</li>}
        </ol>
      )}
    </div>
  )
}
