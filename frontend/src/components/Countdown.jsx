import { useTick } from '../hooks.js'
import { useI18n } from '../i18n/index.jsx'

// "Escalates to SP Puri in 18s", computed from the server's due time + clock offset.
export default function Countdown({ incident, clockOffset = 0 }) {
  const { t } = useI18n()
  useTick(500)
  if (incident.status !== 'ASSIGNED') return null
  if (!incident.escalation_due_at) {
    return <div className="countdown top">⛔ {t('esc.top', { name: incident.level_name })}</div>
  }
  const msLeft = new Date(incident.escalation_due_at).getTime() - (Date.now() + clockOffset)
  const s = Math.max(0, Math.ceil(msLeft / 1000))
  const urgent = s <= 10
  return (
    <div className={`countdown ${urgent ? 'urgent' : ''}`}>
      ⏱ {s > 0 ? t('esc.in', { name: incident.next_level_name, s }) : t('esc.overdue', { name: incident.next_level_name })}
    </div>
  )
}
