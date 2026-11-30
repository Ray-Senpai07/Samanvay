# SAMANVAY Architecture

![SAMANVAY architecture](architecture.png)

(Editable source: `architecture.svg`. The PNG is ready to drop into a pitch deck.)

## 1. System overview

```mermaid
flowchart LR
  subgraph Devices["Users & devices"]
    F["📱 Field PWA /field<br/>volunteers + officers<br/>IndexedDB queue · service worker"]
    C["🖥 Command /command<br/>MapLibre · countdowns · density sliders"]
    A["🔍 Audit /audit<br/>Verify chain"]
  end

  subgraph API["FastAPI (one process, one URL)"]
    R["REST /api/*<br/>idempotent writes"]
    S["SSE /api/stream<br/>(2s polling fallback)"]
    I["Incident lifecycle"]
    E["⏱ Escalation engine<br/>asyncio, every 1s"]
    D["Density alerts<br/>thresholds.py"]
    K["Checklist + PDF<br/>reportlab"]
    N["Notification adapter<br/>simulated WhatsApp"]
    V["Voice proxy<br/>Bhashini ASR"]
    L["🔗 Hash-chained audit log<br/>one write lock"]
  end

  DB[("SQLite")]
  X["External (optional):<br/>WhatsApp Cloud API · Bhashini · OSM tiles<br/>future CCTV/AI · ICCC · ERSS-112"]

  F -- "queued writes" --> R
  C -- "assign / density" --> R
  A -- "verify" --> R
  S -- "something changed" --> C
  S --> F
  R --> I & D & K & V
  E --> I
  I & D & K & E --> N
  I & D & K & E & N --> L
  L --> DB
  I --> DB
  N -.-> X
  V -.-> X
```

## 2. Incident lifecycle (state machine)

```mermaid
stateDiagram-v2
  [*] --> REPORTED: field report / density alert / failed checklist item
  REPORTED --> ASSIGNED: Control room assigns (or auto for density)
  ASSIGNED --> ASSIGNED: no ACK in ESCALATION_SECONDS → escalate<br/>Sector Officer → SP → Collector
  ASSIGNED --> ACKNOWLEDGED: officer acknowledges (escalation stops)
  REPORTED --> RESOLVED
  ASSIGNED --> RESOLVED
  ACKNOWLEDGED --> RESOLVED
  RESOLVED --> [*]
```

Rules:
- Status only moves **forward**. A late offline action is still accepted and audited (`status_unchanged: true`) but never rolls anything back.
- Escalation level is never rolled back, even if the original officer's acknowledgement arrives late.
- Every transition writes an audit entry; every notification writes a `NOTIFICATION_SENT` entry.

## 3. Auto-escalation sequence

```mermaid
sequenceDiagram
  participant V as Volunteer (phone)
  participant API as FastAPI
  participant ESC as Escalation loop (1s)
  participant SO as Sector Officer
  participant SP as SP Puri
  participant LOG as Audit chain

  V->>API: POST /incidents {uuid, client_time}
  API->>LOG: INCIDENT_REPORTED
  Note over API: Control room assigns
  API->>LOG: ASSIGNED
  API->>SO: 🚨 WhatsApp-style alert
  API->>LOG: NOTIFICATION_SENT
  loop every second
    ESC->>API: anything ASSIGNED and overdue?
  end
  Note over ESC: 30s, no ACK
  ESC->>LOG: ESCALATED (SO → SP)
  ESC->>SP: ⚠️ escalated alert
  ESC->>LOG: NOTIFICATION_SENT
  SP->>API: POST /acknowledge {op_id}
  API->>LOG: ACKNOWLEDGED (escalation stops)
```

## 4. Offline sync sequence

```mermaid
sequenceDiagram
  participant UI as Field screen
  participant Q as IndexedDB queue
  participant SW as Service worker
  participant API as FastAPI

  Note over UI,SW: No network. App shell still loads from SW cache
  UI->>Q: enqueue(report, uuid, client_time)
  Q-->>UI: "Saved offline, sync pending"
  Note over UI: browser fires "online"
  Q->>API: POST items in original order
  API-->>Q: 200 (duplicate uuid → ignored, still 200)
  Q-->>UI: "Synced"
  Note over API: audit stores client_time + server_time, flags "delayed sync" if lag > 60s
```

## 5. Audit hash chain

| Field        | Meaning                                         |
|--------------|-------------------------------------------------|
| `index`      | 0, 1, 2, … (no gaps allowed)                    |
| `prev_hash`  | `entry_hash` of the previous entry (genesis = 64 zeros) |
| `actor`      | user id, or `system` for automatic actions      |
| `action`     | `INCIDENT_REPORTED`, `ASSIGNED`, `ACKNOWLEDGED`, `ESCALATED`, `RESOLVED`, `CHECKLIST_SUBMITTED`, `DENSITY_ALERT`, `NOTIFICATION_SENT` |
| `entity_id`  | incident / checklist id                         |
| `payload`    | action details (JSON)                           |
| `client_time`| when the device says it happened                |
| `server_time`| when the server recorded it                     |
| `entry_hash` | `SHA-256(canonical JSON of all fields above)`, sorted keys, no whitespace |

`GET /api/audit/verify` recomputes every hash from genesis and returns `{valid, checked, first_broken_index}`.

All writes go through `db.write_tx()`: one global lock and one SQLite transaction. Two requests can therefore never read the same "last hash" and fork the chain. `tests/test_audit.py::test_concurrent_writes_never_fork` checks this with 5 threads × 20 writes.

## 6. Module map

| File | Responsibility |
|------|----------------|
| `backend/app/main.py` | Routes, SSE, serves the built frontend |
| `backend/app/db.py` | Schema, connections, the single write lock |
| `backend/app/audit.py` | Hash chain: append, verify |
| `backend/app/incidents.py` | Lifecycle, idempotency, permissions |
| `backend/app/escalation.py` | Background escalation loop |
| `backend/app/density.py` + `thresholds.py` | Density levels, DENSITY_ALERT |
| `backend/app/checklists.py` + `reports.py` | Checklist submission, PDF |
| `backend/app/notifications.py` | Adapter: simulated / WhatsApp stub |
| `backend/app/voice.py` | Bhashini ASR proxy |
| `backend/app/demo.py` | Tamper, reset, scripted demo |
| `frontend/src/offline/queue.js` | IndexedDB queue + ordered flush |
| `frontend/src/hooks.js` | Live state (SSE/poll), config cache, queue hook |
| `frontend/src/pages/*` | Field, Command, Audit screens |
| `frontend/src/i18n/strings.js` | English / Odia / Hindi strings |

## 7. Production path (not built, by design)

| Demo choice | Production replacement |
|-------------|------------------------|
| Density slider | CCTV/AI counting service posting to `/api/sectors/{id}/density` |
| Pick-from-list login | Real auth (OTP / government SSO) + role-based access |
| Simulated WhatsApp | WhatsApp Cloud API templates, SMS, IVR, ERSS-112 via the same adapter |
| SQLite + in-process lock | PostgreSQL; serialize audit appends with an advisory lock |
| Single server | ICCC integration; periodic anchoring of the latest audit hash (e.g. printed/emailed to the Collector) |
