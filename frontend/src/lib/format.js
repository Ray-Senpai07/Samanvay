export const fmtTime = (iso) => {
  if (!iso) return '-'
  const d = new Date(iso)
  return isNaN(d) ? iso : d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

export const fmtDateTime = (iso) => {
  if (!iso) return '-'
  const d = new Date(iso)
  return isNaN(d) ? iso : d.toLocaleString([], { dateStyle: 'short', timeStyle: 'medium' })
}

export const short = (hash, n = 10) => (hash ? `${hash.slice(0, n)}…` : '')

export const TYPE_ICONS = {
  CROWD_SURGE: '👥',
  MEDICAL: '🚑',
  LOST_CHILD: '🧒',
  FIRE: '🔥',
  BARRICADE_BREACH: '🚧',
  OTHER: '❗',
  DENSITY_ALERT: '📈',
  CHECKLIST_FAILURE: '📋',
}

export const STATUS_COLORS = {
  REPORTED: '#c62828',
  ASSIGNED: '#ef6c00',
  ACKNOWLEDGED: '#1565c0',
  RESOLVED: '#6b7280',
}
