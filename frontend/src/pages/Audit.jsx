// Hash-chained audit log + one big "Verify chain" button.
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { useConfig, useLiveState } from '../hooks.js'
import { useI18n } from '../i18n/index.jsx'
import { fmtTime, short } from '../lib/format.js'

function summary(e, name) {
  const p = e.payload
  switch (e.action) {
    case 'INCIDENT_REPORTED':
      return `${p.type} @ ${p.sector_id} (${p.severity})${p.description ? `: ${p.description}` : ''}`
    case 'ASSIGNED':
      return `→ ${name(p.assignee)} (level ${p.escalation_level})`
    case 'ESCALATED':
      return `${name(p.from_user)} → ${name(p.to_user)}: ${p.reason}`
    case 'ACKNOWLEDGED':
    case 'RESOLVED':
      return `from ${p.from_status}${p.status_unchanged ? ' (late, no state change)' : ''}`
    case 'NOTIFICATION_SENT':
      return `to ${name(p.to)} [${p.status}]: ${p.message}`
    case 'CHECKLIST_SUBMITTED':
      return `${p.sector_id}: ${p.passed} ok / ${p.failed} not ok${p.failed_items?.length ? ` (${p.failed_items.join(', ')})` : ''}`
    case 'DENSITY_ALERT':
      return `${p.sector_id}: ${p.density} people/m² > ${p.threshold}`
    default:
      return JSON.stringify(p)
  }
}

export default function Audit() {
  const { t } = useI18n()
  const config = useConfig()
  const { state } = useLiveState()
  const [entries, setEntries] = useState([])
  const [result, setResult] = useState(null)
  const [message, setMessage] = useState(null)
  const version = state?.version

  useEffect(() => {
    api('/audit').then(setEntries).catch(() => {})
  }, [version])

  const name = (id) => (id === 'system' ? 'SAMANVAY (auto)' : config?.users.find((u) => u.id === id)?.name || id)

  const verify = async () => {
    const r = await api('/audit/verify')
    setResult({ ...r, at: new Date().toISOString() })
  }
  const tamper = async () => {
    try {
      const r = await api('/demo/tamper', { method: 'POST' })
      setResult(null)
      setEntries(await api('/audit')) // show the edited row right away
      setMessage(`Entry #${r.tampered_index} was silently edited in the database (${r.field}: ${r.before} → ${r.after}). Now press "${t('audit.verify')}".`)
    } catch (e) {
      setMessage(e.message)
    }
  }
  const reset = async () => {
    await api('/demo/reset', { method: 'POST' })
    setResult(null)
    setMessage(null)
    setEntries([])
  }

  const broken = result && !result.valid ? result.first_broken_index : null

  return (
    <section className="page audit">
      <h1>{t('audit.title')}</h1>
      <p className="muted">{t('audit.how')}</p>

      <div className="verify-box">
        <button className="btn verify" onClick={verify}>
          🔍 {t('audit.verify')}
        </button>
        {result && (
          <div className={`verdict ${result.valid ? 'valid' : 'broken'}`}>
            {result.valid ? `✅ ${t('audit.valid')}` : `❌ ${t('audit.broken', { n: result.first_broken_index })}`}
            <small>
              {t('audit.checked', { n: result.checked })} · {fmtTime(result.at)}
            </small>
          </div>
        )}
      </div>

      {config?.demo_mode && (
        <div className="row gap">
          <button className="btn danger" onClick={tamper}>
            🕵 {t('audit.tamper')}
          </button>
          <button className="btn" onClick={reset}>
            ↺ {t('cmd.reset')}
          </button>
        </div>
      )}
      {message && <p className="toast">{message}</p>}

      {entries.length === 0 ? (
        <p className="muted">{t('audit.empty')}</p>
      ) : (
        <div className="table-wrap">
          <table className="audit-table">
            <thead>
              <tr>
                <th>#</th>
                <th>{t('common.action')}</th>
                <th>{t('common.actor')}</th>
                <th>{t('common.details')}</th>
                <th>{t('common.deviceTime')}</th>
                <th>{t('common.serverTime')}</th>
                <th>prev → {t('common.hash')}</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((e) => (
                <tr key={e.index} className={broken === e.index ? 'broken-row' : broken !== null && e.index > broken ? 'after-broken' : ''}>
                  <td>{e.index}</td>
                  <td>
                    <span className={`act act-${e.action}`}>{e.action}</span>
                  </td>
                  <td>{name(e.actor)}</td>
                  <td className="details">{summary(e, name)}</td>
                  <td>
                    {fmtTime(e.client_time)}
                    {e.delayed_sync && <span className="delayed">{t('audit.delayed')}</span>}
                  </td>
                  <td>{fmtTime(e.server_time)}</td>
                  <td className="mono" title={`prev: ${e.prev_hash}\nhash: ${e.entry_hash}`}>
                    {short(e.prev_hash, 6)} → {short(e.entry_hash, 8)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
