# SAMANVAY

**A coordination and accountability layer for the Puri Rath Yatra (Gundicha / Saradhabali / Bada Danda, Odisha).**

> Detection (CCTV/AI) is not enough. Alerts must reach the right officer, be acknowledged,
> escalate automatically if ignored, and leave a tamper-proof record.
>
> In the June 2025 Saradhabali stampede, AI surveillance existed, but coordination failed.
> SAMANVAY is the missing coordination + accountability layer.

Problem statement: **TX-MGT-02**, Integrated Event Operations Management and Real-Time Incident Response System.

## Screens

| Route      | Who                | What                                              |
|------------|--------------------|---------------------------------------------------|
| `/field`   | Volunteers (phone) | Report incidents, fill checklists, works offline |
| `/command` | Control room       | Live map, incident list, assign, escalation timers|
| `/audit`   | Anyone / judges    | Hash-chained audit log + "Verify chain"           |

## Tech stack

- **Backend:** Python 3.11+, FastAPI, SQLite (plain `sqlite3`), reportlab
- **Frontend:** React (Vite, plain JS), react-router. Coming later: PWA, maplibre-gl, idb
- **One URL:** FastAPI serves the built frontend in prod mode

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

Open **http://localhost:5173**. Vite forwards `/api/*` to FastAPI on port 8000.

## Run: prod mode (one URL)

```bash
cd frontend && npm run build
cd ../backend && uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000**.

## Tests

```bash
cd backend && pytest -q
```

## Health check

`GET /api/health` returns status, demo mode, escalation timeout, and seed counts.

## Demo data

- **Users** (pick-from-list login, no passwords): Volunteer Ramesh, Sector Officer, SP Puri, Collector Puri
- **Escalation chain:** Sector Officer → SP Puri → Collector Puri
- **Sectors:** Gundicha Temple Gate, Saradhabali, Balagandi Chhak, Bada Danda (Mid), Singhadwara

> ⚠️ **Sector coordinates are PLACEHOLDERS.** They're in `backend/app/seed.py`. Verify every
> lat/lng on a real map before the demo.

## Configuration (`.env`)

| Key                  | Default | Meaning                                         |
|----------------------|---------|-------------------------------------------------|
| `ESCALATION_SECONDS` | 30      | Unacknowledged time before escalating one level |
| `DEMO_MODE`          | true    | Enables tamper/reset/demo endpoints             |
| `DATABASE_PATH`      | samanvay.db | SQLite file (relative to `backend/`)        |
| `MAP_TILE_URL`       | OSM     | Raster tile URL template                        |

To reset all data, stop the server and delete `backend/samanvay.db`. It's recreated and re-seeded on start.

## How it works

*(Audit chain and offline queue explanations will be added in M2 and M4.)*

## Project layout

```
samanvay/
├── .env.example
├── backend/
│   ├── app/
│   │   ├── config.py   # reads .env
│   │   ├── db.py       # SQLite schema + connection
│   │   ├── seed.py     # demo users + sectors (PLACEHOLDER coords)
│   │   └── main.py     # FastAPI routes + serves frontend/dist
│   └── tests/
└── frontend/
    └── src/
        ├── App.jsx     # routes: /field /command /audit
        ├── api.js
        └── pages/
```
