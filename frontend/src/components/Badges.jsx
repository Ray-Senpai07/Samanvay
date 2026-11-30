import { useI18n } from '../i18n/index.jsx'
import { STATUS_COLORS } from '../lib/format.js'

export function StatusBadge({ status, pending }) {
  const { t } = useI18n()
  return (
    <span className="badge" style={{ background: STATUS_COLORS[status] }}>
      {t(`st.${status}`)}
      {pending ? ' ⏳' : ''}
    </span>
  )
}

export function SeverityBadge({ severity }) {
  const { t } = useI18n()
  return <span className={`sev sev-${severity}`}>{t(`sev.${severity}`)}</span>
}

export function NetBadge({ online, pending }) {
  const { t } = useI18n()
  return (
    <span className={`net ${online ? 'net-on' : 'net-off'}`}>
      ● {online ? t('net.online') : t('net.offline')}
      {pending > 0 && <span className="net-pending">{t('net.pending', { n: pending })}</span>}
    </span>
  )
}

export function LiveBadge({ mode }) {
  const { t } = useI18n()
  return <span className={`live live-${mode}`}>{t(`live.${mode}`)}</span>
}
