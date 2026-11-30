import { useEffect, useState } from 'react'
import { api } from '../api.js'

// Laptop dashboard. For M0 it just proves the backend is reachable.
export default function Command() {
  const [health, setHealth] = useState(null)
  const [sectors, setSectors] = useState([])
  const [error, setError] = useState(null)

  useEffect(() => {
    Promise.all([api('/health'), api('/sectors')])
      .then(([h, s]) => { setHealth(h); setSectors(s) })
      .catch((e) => setError(e.message))
  }, [])

  return (
    <section className="page">
      <h1>Command</h1>
      <p className="framing">
        Detection is not enough. Alerts must reach the right officer, be acknowledged,
        escalate automatically if ignored, and leave a tamper-proof record.
      </p>

      {error && <p className="bad">Backend not reachable: {error}</p>}
      {health && (
        <p className="ok">
          Backend OK · demo mode {health.demo_mode ? 'ON' : 'OFF'} · escalation after{' '}
          {health.escalation_seconds}s
        </p>
      )}

      <h2>Sectors</h2>
      <ul>
        {sectors.map((s) => (
          <li key={s.id}>
            {s.name} ({s.lat}, {s.lng})
            {s.is_placeholder ? <span className="warn"> PLACEHOLDER coords: verify</span> : null}
          </li>
        ))}
      </ul>
    </section>
  )
}
