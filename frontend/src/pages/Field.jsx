// Mobile-first volunteer / officer screen. Every write goes through the offline queue.
import { useMemo, useState } from 'react'
import { nowIso, uuid } from '../api.js'
import IncidentCard from '../components/IncidentCard.jsx'
import { UserPicker } from '../components/UserPicker.jsx'
import VoiceButton from '../components/VoiceButton.jsx'
import { useConfig, useLiveState, useQueue, useUser } from '../hooks.js'
import { useI18n } from '../i18n/index.jsx'
import { fmtTime, TYPE_ICONS } from '../lib/format.js'
import { clearDone, enqueue, flush } from '../offline/queue.js'

const REPORT_TYPES = ['CROWD_SURGE', 'MEDICAL', 'LOST_CHILD', 'FIRE', 'BARRICADE_BREACH', 'OTHER']
const SEVERITIES = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
const isOfficer = (u) => u && u.role !== 'VOLUNTEER'

export default function Field() {
  const { t } = useI18n()
  const config = useConfig()
  const [user, setUser] = useUser('field')
  const [tab, setTab] = useState(() => (isOfficer(user) ? 'tasks' : 'report'))

  if (!config) return <section className="page field"><p>Loading… (open this page once while online)</p></section>

  if (!user) {
    return (
      <section className="page field">
        <UserPicker
          users={config.users}
          filter={(u) => u.role !== 'CONTROL_ROOM'}
          onPick={(u) => {
            setUser(u)
            setTab(isOfficer(u) ? 'tasks' : 'report')
          }}
        />
      </section>
    )
  }

  const tabs = [...(isOfficer(user) ? ['tasks'] : []), 'report', 'checklist', 'outbox']
  return (
    <section className="page field">
      <div className="whoami">
        👤 <strong>{user.name}</strong>
        <button className="link" onClick={() => setUser(null)}>
          {t('login.switch')}
        </button>
      </div>
      <nav className="tabs">
        {tabs.map((k) => (
          <button key={k} className={tab === k ? 'active' : ''} onClick={() => setTab(k)}>
            {t(`tab.${k}`)}
          </button>
        ))}
      </nav>
      {tab === 'report' && <ReportForm config={config} user={user} />}
      {tab === 'tasks' && <Tasks config={config} user={user} />}
      {tab === 'checklist' && <ChecklistForm config={config} user={user} />}
      {tab === 'outbox' && <Outbox />}
    </section>
  )
}

function getPosition() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve(null)
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => resolve(null),
      { timeout: 5000, maximumAge: 60000 }
    )
  })
}

function LastItemStatus({ seq }) {
  const { t } = useI18n()
  const item = useQueue().find((i) => i.seq === seq)
  if (!item) return null
  return <QueueStatus item={item} t={t} />
}

function QueueStatus({ item, t }) {
  if (item.status === 'synced') return <span className="q q-synced">✓ {t('outbox.synced')}</span>
  if (item.status === 'failed') return <span className="q q-failed">✗ {t('outbox.failed')}: {item.error}</span>
  return <span className="q q-pending">⏳ {t('outbox.pending')}</span>
}

function ReportForm({ config, user }) {
  const { t } = useI18n()
  const [type, setType] = useState(null)
  const [sector, setSector] = useState(() => localStorage.getItem('samanvay.sector') || config.sectors[0]?.id)
  const [severity, setSeverity] = useState('MEDIUM')
  const [description, setDescription] = useState('')
  const [gps, setGps] = useState(false)
  const [lastSeq, setLastSeq] = useState(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    if (!type || !sector) return
    setBusy(true)
    localStorage.setItem('samanvay.sector', sector)
    const s = config.sectors.find((x) => x.id === sector)
    // Small jitter so several reports in one sector don't hide each other on the map.
    let pos = { lat: s.lat + (Math.random() - 0.5) * 0.0005, lng: s.lng + (Math.random() - 0.5) * 0.0005 }
    if (gps) pos = (await getPosition()) || pos
    const id = uuid()
    const item = await enqueue({
      kind: 'report',
      label: `${TYPE_ICONS[type]} ${t(`type.${type}`)} · ${s.name}`,
      url: '/api/incidents',
      ref: id,
      body: { id, type, sector_id: sector, description, severity, reported_by: user.id, client_time: nowIso(), ...pos },
    })
    setLastSeq(item.seq)
    setType(null)
    setDescription('')
    setSeverity('MEDIUM')
    setBusy(false)
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h2>{t('report.title')}</h2>
      <label>{t('report.type')}</label>
      <div className="type-grid">
        {REPORT_TYPES.map((k) => (
          <button type="button" key={k} className={`type-btn ${type === k ? 'active' : ''}`} onClick={() => setType(k)}>
            <span>{TYPE_ICONS[k]}</span>
            {t(`type.${k}`)}
          </button>
        ))}
      </div>

      <label htmlFor="sector">{t('report.sector')}</label>
      <select id="sector" value={sector} onChange={(e) => setSector(e.target.value)}>
        {config.sectors.map((s) => (
          <option key={s.id} value={s.id}>
            {s.name}
          </option>
        ))}
      </select>

      <label>{t('report.severity')}</label>
      <div className="segmented">
        {SEVERITIES.map((k) => (
          <button type="button" key={k} className={`sev-btn sev-${k} ${severity === k ? 'active' : ''}`} onClick={() => setSeverity(k)}>
            {t(`sev.${k}`)}
          </button>
        ))}
      </div>

      <label htmlFor="desc">{t('report.description')}</label>
      <textarea id="desc" rows={3} value={description} placeholder={t('report.descriptionPh')} onChange={(e) => setDescription(e.target.value)} />
      <VoiceButton bhashini={config.bhashini_enabled} onText={(text) => setDescription((d) => (d ? `${d} ${text}` : text))} />

      <label className="check">
        <input type="checkbox" checked={gps} onChange={(e) => setGps(e.target.checked)} /> {t('report.gps')}
      </label>

      <button className="btn primary big" disabled={!type || busy}>
        📣 {t('report.submit')}
      </button>
      {lastSeq && (
        <p className="sent">
          {t('report.sent')} <LastItemStatus seq={lastSeq} />
        </p>
      )}
    </form>
  )
}

function Tasks({ config, user }) {
  const { t } = useI18n()
  const { state, clockOffset } = useLiveState()
  const queue = useQueue()

  // Latest not-yet-synced action per incident, so the officer sees "Acknowledge: sync pending".
  const pending = useMemo(() => {
    const m = {}
    queue.filter((q) => q.status === 'pending' && (q.kind === 'acknowledge' || q.kind === 'resolve')).forEach((q) => (m[q.ref] = q.kind))
    return m
  }, [queue])

  const mine = (state?.incidents || []).filter(
    (i) => i.status !== 'RESOLVED' && (i.assigned_to === user.id || i.acknowledged_by === user.id) && pending[i.id] !== 'resolve'
  )

  const act = (incident, kind) =>
    enqueue({
      kind,
      label: `${t(`btn.${kind}`)} · ${t(`type.${incident.type}`)} · ${incident.sector_name}`,
      url: `/api/incidents/${incident.id}/${kind}`,
      ref: incident.id,
      body: { op_id: uuid(), actor: user.id, client_time: nowIso() },
    })

  return (
    <div>
      <h2>{t('tasks.title')}</h2>
      {mine.length === 0 && <p className="muted">{t('tasks.empty')}</p>}
      {mine.map((i) => (
        <IncidentCard
          key={i.id}
          big
          incident={i}
          users={config.users}
          clockOffset={clockOffset}
          pendingAction={pending[i.id]}
          onAck={(x) => act(x, 'acknowledge')}
          onResolve={(x) => act(x, 'resolve')}
        />
      ))}
    </div>
  )
}

function ChecklistForm({ config, user }) {
  const { t } = useI18n()
  const tpl = config.checklist_template
  const [sector, setSector] = useState(() => localStorage.getItem('samanvay.sector') || config.sectors[0]?.id)
  const [answers, setAnswers] = useState({})
  const [notes, setNotes] = useState({})
  const [lastSeq, setLastSeq] = useState(null)
  const unanswered = tpl.items.filter((i) => answers[i.id] === undefined).length

  const submit = async (e) => {
    e.preventDefault()
    const id = uuid()
    const s = config.sectors.find((x) => x.id === sector)
    const item = await enqueue({
      kind: 'checklist',
      label: `📋 ${tpl.title} · ${s.name}`,
      url: '/api/checklists',
      ref: id,
      body: {
        id,
        template_id: tpl.id,
        sector_id: sector,
        submitted_by: user.id,
        client_time: nowIso(),
        items: tpl.items.map((i) => ({
          item_id: i.id,
          passed: answers[i.id] === true,
          note: answers[i.id] === undefined ? 'Not checked' : notes[i.id] || '',
        })),
      },
    })
    setLastSeq(item.seq)
    setAnswers({})
    setNotes({})
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h2>{tpl.title}</h2>
      <label htmlFor="cl-sector">{t('checklist.sector')}</label>
      <select id="cl-sector" value={sector} onChange={(e) => setSector(e.target.value)}>
        {config.sectors.map((s) => (
          <option key={s.id} value={s.id}>
            {s.name}
          </option>
        ))}
      </select>
      <ul className="checklist">
        {tpl.items.map((item) => (
          <li key={item.id} className={answers[item.id] === false ? 'failed' : answers[item.id] ? 'passed' : ''}>
            <div className="ci-label">
              {t(`ci.${item.id}`) !== `ci.${item.id}` ? t(`ci.${item.id}`) : item.label}
              {item.critical && <span className="crit">{t('checklist.critical')}</span>}
            </div>
            <div className="segmented">
              <button type="button" className={`ok-btn ${answers[item.id] === true ? 'active' : ''}`} onClick={() => setAnswers({ ...answers, [item.id]: true })}>
                ✓ {t('checklist.pass')}
              </button>
              <button type="button" className={`fail-btn ${answers[item.id] === false ? 'active' : ''}`} onClick={() => setAnswers({ ...answers, [item.id]: false })}>
                ✗ {t('checklist.fail')}
              </button>
            </div>
            {answers[item.id] === false && (
              <input placeholder={t('checklist.notePh')} value={notes[item.id] || ''} onChange={(e) => setNotes({ ...notes, [item.id]: e.target.value })} />
            )}
          </li>
        ))}
      </ul>
      {unanswered > 0 && <p className="warn">{t('checklist.unanswered', { n: unanswered })}</p>}
      <button className="btn primary big">{t('checklist.submit')}</button>
      {lastSeq && (
        <p className="sent">
          {t('checklist.sent')} <LastItemStatus seq={lastSeq} />
        </p>
      )}
    </form>
  )
}

function Outbox() {
  const { t } = useI18n()
  const items = [...useQueue()].reverse()
  return (
    <div className="card">
      <h2>{t('outbox.title')}</h2>
      <div className="row gap">
        <button className="btn" onClick={() => flush()}>
          🔄 {t('outbox.retry')}
        </button>
        <button className="btn" onClick={() => clearDone()}>
          🧹 {t('outbox.clear')}
        </button>
      </div>
      {items.length === 0 && <p className="muted">{t('outbox.empty')}</p>}
      <ul className="outbox">
        {items.map((i) => (
          <li key={i.seq}>
            <div>
              <strong>{i.label}</strong>
              <div className="muted small">
                #{i.seq} · {fmtTime(i.created_at)}
                {i.synced_at ? ` → ${fmtTime(i.synced_at)}` : ''}
              </div>
            </div>
            <QueueStatus item={i} t={t} />
          </li>
        ))}
      </ul>
    </div>
  )
}
