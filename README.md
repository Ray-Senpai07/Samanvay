# SAMANVAY

**A coordination and accountability layer for the Puri Rath Yatra (Gundicha / Saradhabali / Bada Danda, Odisha).**

> Detection (CCTV/AI) is not enough. Alerts must reach the right officer, be acknowledged,
> escalate automatically if ignored, and leave a tamper-proof record.
>
> In the June 2025 Saradhabali stampede, AI surveillance existed, but coordination failed.
> SAMANVAY is the missing coordination + accountability layer.

Problem statement: **TX-MGT-02**, Integrated Event Operations Management and Real-Time Incident Response System.

![Architecture](docs/architecture.png)

Full architecture notes and diagrams: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). 3-minute demo script: [DEMO.md](DEMO.md).

## What it does

| Loop | Flow |
|------|------|
| **Loop 1: Incidents** | Volunteer reports from phone → pin on control-room map → assigned to Sector Officer → **auto-escalates** to SP, then Collector, if nobody acknowledges → acknowledged → resolved |
| **Loop 2: Checklists** | Pre-Yatra sector safety checklist filled on phone (works offline) → PDF audit report → failed critical item auto-creates an incident |
| **Density** | Per-sector slider (stands in for CCTV/AI) → crossing *critical* auto-creates a `DENSITY_ALERT` incident that enters the same escalation flow |
| **Accountability** | Every action is written to a **SHA-256 hash-chained audit log**. One click verifies it; any silent edit shows up as "BROKEN at entry N" |

## Screens

| Route      | Who                | What                                              |
|------------|--------------------|---------------------------------------------------|
| `/field`   | Volunteers & officers (phone) | Report, My tasks (acknowledge/resolve), Checklist, Outbox. Works offline, installable |
| `/command` | Control room (laptop) | Live map, incident cards with escalation countdown, assign, density sliders, WhatsApp-style feed, PDF reports, demo button |
| `/audit`   | Anyone / judges    | Full audit log, big **Verify chain** button, tamper simulation |

UI languages: English, Odia, Hindi (switch in the top bar). **The Odia and Hindi text is a first draft; have a native speaker review it.**

## Tech stack

- **Backend:** Python 3.11+, FastAPI, SQLite (plain `sqlite3`), reportlab
- **Frontend:** React (Vite, plain JS) PWA (`vite-plugin-pwa`), maplibre-gl, idb (IndexedDB), react-router
- **Live updates:** Server-Sent Events, falling back to polling every 2 s
- **One URL:** in prod mode FastAPI serves the built frontend

## Setup (once)

```bash
# 1. Config
cp .env.example .env

# 2. Backend
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Frontend (new terminal)
cd frontend
npm install
```

## Run: dev mode (two terminals, hot reload)

```bash
# Terminal 1
cd backend && source .venv/bin/activate
uvicorn app.main:app --reload --port 8000

# Terminal 2
cd frontend
npm run dev
```

Open **http://localhost:5173/command** and, in another tab or on your phone, **http://localhost:5173/field**.
The service worker (offline mode) is **off** in dev mode; use prod mode to test offline.

## Run: prod mode (one URL, offline works)

```bash
cd frontend && npm run build
cd ../backend && uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000**. To open it from phones, see "Share with judges over HTTPS" in [DEMO.md](DEMO.md).

## Tests

```bash
cd backend && pytest -q        # 30 tests: audit chain + tamper, lifecycle, idempotency, escalation, offline/late sync, checklist PDF, density
```

## How it works

### The audit chain (tamper-proof record)
Every action (report, assign, acknowledge, escalate, resolve, checklist, density alert, notification) appends a row to `audit_log`.
Each row stores the **hash of the previous row** (`prev_hash`) and its own `entry_hash = SHA-256(canonical JSON of all its other fields)`. The first row's `prev_hash` is 64 zeros.
If anyone edits an old row directly in the database, its hash no longer matches, and the next row's `prev_hash` no longer matches either. `GET /api/audit/verify` walks the chain from the start and reports the first broken entry.
All writes go through **one lock and one transaction** (`db.write_tx()`), so two requests can never fork the chain.
*One sentence for judges: "Each record is sealed with the fingerprint of the one before it, so changing history breaks the seal."*

### The offline queue (works with no network)
On the field screen, every write (report, acknowledge, resolve, checklist) is first saved to the phone's **IndexedDB** and shown as "Saved offline, sync pending".
When the browser comes back online (and on app start, and every 10 s), the queue sends the items **in their original order**.
Each item carries a client-generated **UUID**, so if a retry reaches the server twice, the server ignores the duplicate.
The server records both the **device time** and the **server time**, and flags "delayed sync" when they're more than 60 s apart. Escalations that happened meanwhile are never rolled back.
The **service worker** caches the app itself, so `/field` opens even with zero network.
*One sentence for judges: "The phone writes to its own outbox first and posts it when the network returns, and the server makes double-sending harmless."*

### Auto-escalation
A background task checks every second. An incident that is ASSIGNED but not ACKNOWLEDGED within `ESCALATION_SECONDS` moves up one level (Sector Officer → SP Puri → Collector Puri). Each step writes an `ESCALATED` audit entry and sends a WhatsApp-style notification. Acknowledging stops it.

## Demo data

- **Users** (pick-from-list login, no passwords): Volunteer Ramesh, Control Room Operator, Sector Officer, SP Puri, Collector Puri
- **Escalation chain:** Sector Officer → SP Puri → Collector Puri
- **Permissions:** volunteers report and fill checklists; officers and the control room assign, acknowledge and resolve
- **Sectors:** Gundicha Temple Gate, Saradhabali, Balagandi Chhak, Bada Danda (Mid), Singhadwara

> ⚠️ **Sector coordinates are PLACEHOLDERS.** Edit them in `backend/app/seed.py` after checking a real map,
> then delete `backend/samanvay.db` so they're re-seeded.
>
> ⚠️ **Density thresholds are illustrative** (`backend/app/thresholds.py`): <2 normal, 2–4 watch, 4–5 warning, >5 critical people/m².
> Verify against Fruin and G. Keith Still before quoting them.

## Configuration (`.env`)

| Key | Default | Meaning |
|-----|---------|---------|
| `ESCALATION_SECONDS` | 30 | Unacknowledged time before escalating one level |
| `DEMO_MODE` | true | Enables tamper / reset / demo-scenario endpoints |
| `DELAYED_SYNC_SECONDS` | 60 | Device-vs-server time gap that is flagged "delayed sync" |
| `DATABASE_PATH` | samanvay.db | SQLite file (relative to `backend/`) |
| `MAP_TILE_URL` | OSM | Raster tile URL template |
| `NOTIFICATION_PROVIDER` | simulated | `simulated` or `whatsapp` (stub) |
| `WHATSAPP_ENABLED` | false | Must be true for the WhatsApp stub to send |
| `BHASHINI_USER_ID` / `BHASHINI_API_KEY` / `BHASHINI_PIPELINE_ID` | empty | Enable Bhashini voice-to-text |

To wipe all data: press **Reset all data** on `/command` (demo mode), or stop the server and delete `backend/samanvay.db`.

## Voice input
The 🎤 button tries, in order: **Bhashini ASR** (if all three `BHASHINI_*` keys are set; the browser records audio, converts it to 16 kHz WAV, and the server calls Bhashini's pipeline config + compute APIs), then the **browser's speech recognition** (Chrome/Edge/Android), then hides itself so you can type. A voice failure never blocks a report.
Bhashini API flow is based on the official docs at dibd-bhashini.gitbook.io/bhashini-apis. It's untested without real credentials, so test it with your keys before the demo.

## API (short)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/health` | Health check |
| GET | `/api/config` | Users, sectors, checklist, thresholds (cached offline by the field app) |
| GET | `/api/state` | Everything the dashboard shows |
| GET | `/api/stream` | SSE change notifications |
| POST | `/api/incidents` | Report (idempotent by `id`) |
| POST | `/api/incidents/{id}/assign` · `/acknowledge` · `/resolve` | Lifecycle actions (idempotent by `op_id`) |
| POST | `/api/checklists` · GET `/api/checklists/{id}/report.pdf` | Checklist + PDF |
| POST | `/api/sectors/{id}/density` | Density slider |
| GET | `/api/audit` · `/api/audit/verify` | Audit log + verification |
| POST | `/api/demo/tamper` · `/reset` · `/scenario` | Demo mode only |
| POST | `/api/voice/asr` | Bhashini proxy |

Interactive API docs: **http://localhost:8000/docs** (FastAPI auto-generated).

## Project layout

```
samanvay/
├── .env.example
├── README.md · DEMO.md
├── docs/            ARCHITECTURE.md, architecture.svg/.png
├── backend/
│   ├── app/
│   │   ├── main.py          routes, SSE, serves frontend/dist
│   │   ├── db.py            schema + the single write lock
│   │   ├── audit.py         hash chain
│   │   ├── incidents.py     lifecycle + idempotency
│   │   ├── escalation.py    background escalation loop
│   │   ├── density.py       density → DENSITY_ALERT
│   │   ├── thresholds.py    the ONE place density thresholds live
│   │   ├── checklists.py    checklist submission
│   │   ├── reports.py       reportlab PDF
│   │   ├── notifications.py adapter (simulated / WhatsApp stub)
│   │   ├── voice.py         Bhashini ASR
│   │   ├── demo.py          tamper / reset / demo scenario
│   │   └── seed.py          users, sectors (PLACEHOLDER coords), checklist
│   └── tests/
└── frontend/
    ├── vite.config.js   PWA + dev proxy
    └── src/
        ├── offline/queue.js   IndexedDB outbox
        ├── hooks.js           live state (SSE/poll), config cache
        ├── i18n/              en / or / hi
        ├── components/        map, incident card, countdown, voice…
        └── pages/             Field, Command, Audit
```
