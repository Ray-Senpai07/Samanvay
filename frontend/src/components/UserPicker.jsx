import { useI18n } from '../i18n/index.jsx'

/** Demo login: a list of big buttons. No passwords. */
export function UserPicker({ users, onPick, filter }) {
  const { t } = useI18n()
  const list = filter ? users.filter(filter) : users
  return (
    <div className="card login">
      <h2>{t('login.title')}</h2>
      <p className="muted">{t('login.hint')}</p>
      <div className="login-list">
        {list.map((u) => (
          <button key={u.id} className="btn big" onClick={() => onPick(u)}>
            {u.name}
            <small>{u.role.replace('_', ' ')}</small>
          </button>
        ))}
      </div>
    </div>
  )
}

/** Compact "acting as" dropdown for the command dashboard. */
export function ActingAs({ users, user, onChange }) {
  const { t } = useI18n()
  return (
    <label className="acting-as">
      {t('login.actingAs')}{' '}
      <select value={user?.id || ''} onChange={(e) => onChange(users.find((u) => u.id === e.target.value))}>
        {users.map((u) => (
          <option key={u.id} value={u.id}>
            {u.name}
          </option>
        ))}
      </select>
    </label>
  )
}
