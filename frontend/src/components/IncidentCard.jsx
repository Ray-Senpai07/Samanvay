import { useState } from 'react'
import { useI18n } from '../i18n/index.jsx'
import { fmtTime, TYPE_ICONS } from '../lib/format.js'
import { SeverityBadge, StatusBadge } from './Badges.jsx'
import Countdown from './Countdown.jsx'

/**
 * One incident. `actions` decides which buttons show:
 *   onAssign(incident, userId), onAck(incident), onResolve(incident)
 */
export default function IncidentCard({ incident, chain = [], users = [], clockOffset, selected, onSelect,
  onAssign, onAck, onResolve, pendingAction, big }) {
  const { t } = useI18n()
  const [assignee, setAssignee] = useState(chain[0])
  const i = incident
  const name = (id) => users.find((u) => u.id === id)?.name || id

  return (
    <article
      className={`card incident ${selected ? 'selected' : ''} ${i.status === 'RESOLVED' ? 'resolved' : ''} ${big ? 'big' : ''}`}
      onClick={() => onSelect?.(i.id)}
    >
      <header>
        <span className="icon">{TYPE_ICONS[i.type]}</span>
        <strong>{t(`type.${i.type}`)}</strong>
        <SeverityBadge severity={i.severity} />
        <StatusBadge status={i.status} pending={!!pendingAction} />
      </header>
      <div className="meta">
        📍 {i.sector_name} · {fmtTime(i.server_time)}
        {i.reported_by_name ? ` · ${i.reported_by_name}` : ''}
      </div>
      {i.description && <p className="desc">{i.description}</p>}

      {i.status !== 'REPORTED' && i.status !== 'RESOLVED' && (
        <div className="level">{t('esc.level', { n: i.escalation_level, name: i.level_name })}</div>
      )}
      <Countdown incident={i} clockOffset={clockOffset} />
      {pendingAction && <div className="muted small">⏳ {t('tasks.pendingSync', { action: t(`btn.${pendingAction}`) })}</div>}

      <div className="actions" onClick={(e) => e.stopPropagation()}>
        {onAssign && i.status === 'REPORTED' && (
          <>
            <select value={assignee} onChange={(e) => setAssignee(e.target.value)} aria-label={t('assign.to')}>
              {chain.map((id) => (
                <option key={id} value={id}>
                  {name(id)}
                </option>
              ))}
            </select>
            <button className="btn primary" onClick={() => onAssign(i, assignee)}>
              {t('btn.assign')}
            </button>
          </>
        )}
        {onAck && (i.status === 'ASSIGNED' || i.status === 'REPORTED') && !pendingAction && (
          <button className="btn primary" onClick={() => onAck(i)}>
            ✋ {t('btn.acknowledge')}
          </button>
        )}
        {onResolve && i.status !== 'RESOLVED' && pendingAction !== 'resolve' && (
          <button className="btn ok" onClick={() => onResolve(i)}>
            ✅ {t('btn.resolve')}
          </button>
        )}
      </div>
    </article>
  )
}
