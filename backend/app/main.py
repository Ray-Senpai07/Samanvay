"""SAMANVAY backend: FastAPI app.

Run (from backend/):  uvicorn app.main:app --reload --port 8000
In prod mode it also serves the built React app from frontend/dist.
"""
import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from . import (audit, checklists, config, demo, density, escalation, events, incidents, reports,
               thresholds, voice)
from .db import init_db, now_iso, read_conn
from .errors import ServiceError
from .seed import CHECKLIST_TEMPLATE, ESCALATION_CHAIN, INCIDENT_TYPES, seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed()
    task = asyncio.create_task(escalation.escalation_loop()) if config.ESCALATION_LOOP_ENABLED else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="SAMANVAY", version="1.0.0", lifespan=lifespan)


@app.exception_handler(ServiceError)
async def service_error_handler(request: Request, exc: ServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


# ---------- request bodies ----------

class IncidentIn(BaseModel):
    id: str = Field(..., description="Client-generated UUID")
    type: str
    sector_id: str
    description: str = ""
    lat: Optional[float] = None
    lng: Optional[float] = None
    severity: str = "MEDIUM"
    reported_by: str
    client_time: Optional[str] = None


class ActionIn(BaseModel):
    op_id: str = Field(..., description="Client-generated UUID for this action")
    actor: str
    client_time: Optional[str] = None


class AssignIn(ActionIn):
    assignee: str


class ChecklistItemIn(BaseModel):
    item_id: str
    passed: bool
    note: str = ""


class ChecklistIn(BaseModel):
    id: str
    template_id: str = CHECKLIST_TEMPLATE["id"]
    sector_id: str
    submitted_by: str
    items: list[ChecklistItemIn]
    client_time: Optional[str] = None


class DensityIn(BaseModel):
    density: float
    actor: str = "u-control"


class VoiceIn(BaseModel):
    audio_base64: str
    language: str = "or"
    sampling_rate: int = 16000


# ---------- basics ----------

@app.get("/api/health")
def health():
    with read_conn() as conn:
        sectors = conn.execute("SELECT COUNT(*) FROM sectors").fetchone()[0]
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    return {
        "status": "ok",
        "app": "SAMANVAY",
        "server_time": now_iso(),
        "demo_mode": config.DEMO_MODE,
        "escalation_seconds": config.ESCALATION_SECONDS,
        "seed": {"users": users, "sectors": sectors},
    }


@app.get("/api/config")
def public_config():
    """Everything static the frontend needs (cached by the field app for offline use)."""
    with read_conn() as conn:
        users = [dict(r) for r in conn.execute("SELECT * FROM users")]
        sectors = [dict(r) for r in conn.execute("SELECT id, name, lat, lng, is_placeholder FROM sectors")]
    return {
        "map_tile_url": config.MAP_TILE_URL,
        "map_attribution": config.MAP_ATTRIBUTION,
        "demo_mode": config.DEMO_MODE,
        "escalation_seconds": config.ESCALATION_SECONDS,
        "escalation_chain": ESCALATION_CHAIN,
        "incident_types": INCIDENT_TYPES,
        "density_thresholds": thresholds.as_dict(),
        "checklist_template": CHECKLIST_TEMPLATE,
        "bhashini_enabled": config.bhashini_enabled(),
        "users": users,
        "sectors": sectors,
    }


@app.get("/api/users")
def list_users():
    with read_conn() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM users")]


@app.get("/api/sectors")
def list_sectors():
    with read_conn() as conn:
        return [_sector(r) for r in conn.execute("SELECT * FROM sectors")]


def _sector(row) -> dict:
    d = dict(row)
    d["level"] = thresholds.density_level(d["density"])
    d["color"] = thresholds.LEVEL_COLORS[d["level"]]
    return d


# ---------- live state ----------

@app.get("/api/state")
def state():
    """One call that gives the dashboard everything it shows."""
    with read_conn() as conn:
        notes = [dict(r) for r in conn.execute("SELECT * FROM notifications ORDER BY id DESC LIMIT 50")]
        names = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM users")}
        for n in notes:
            n["to_name"] = names.get(n["to_user"], n["to_user"])
        return {
            "server_time": now_iso(),
            "version": events.current(),
            "incidents": incidents.list_incidents(conn),
            "sectors": [_sector(r) for r in conn.execute("SELECT * FROM sectors")],
            "notifications": notes,
            "checklists": checklists.list_all(conn),
            "scenario": demo.public_state(),
            "escalation_seconds": config.ESCALATION_SECONDS,
        }


@app.get("/api/stream")
async def stream(request: Request):
    """Server-Sent Events: pushes the change counter; browsers then re-fetch /api/state."""
    async def gen():
        last, idle = None, 0
        while not await request.is_disconnected():
            v = events.current()
            if v != last:
                last, idle = v, 0
                yield f"data: {v}\n\n"
            else:
                idle += 1
                if idle >= 30:  # heartbeat every ~15s keeps proxies/tunnels from closing it
                    idle = 0
                    yield ": ping\n\n"
            await asyncio.sleep(0.5)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------- incidents (Loop 1) ----------

@app.get("/api/incidents")
def list_all_incidents():
    return incidents.get_all()


@app.post("/api/incidents")
def report_incident(body: IncidentIn):
    return incidents.create(body.model_dump())


@app.post("/api/incidents/{incident_id}/assign")
def assign_incident(incident_id: str, body: AssignIn):
    return incidents.assign(incident_id, body.op_id, body.actor, body.assignee, body.client_time)


@app.post("/api/incidents/{incident_id}/acknowledge")
def acknowledge_incident(incident_id: str, body: ActionIn):
    return incidents.acknowledge(incident_id, body.op_id, body.actor, body.client_time)


@app.post("/api/incidents/{incident_id}/resolve")
def resolve_incident(incident_id: str, body: ActionIn):
    return incidents.resolve(incident_id, body.op_id, body.actor, body.client_time)


# ---------- checklists (Loop 2) ----------

@app.get("/api/checklist-template")
def checklist_template():
    return CHECKLIST_TEMPLATE


@app.post("/api/checklists")
def submit_checklist(body: ChecklistIn):
    return checklists.submit(body.model_dump())


@app.get("/api/checklists")
def list_checklists():
    with read_conn() as conn:
        return checklists.list_all(conn)


@app.get("/api/checklists/{checklist_id}/report.pdf")
def checklist_report(checklist_id: str):
    pdf = reports.build_checklist_pdf(checklist_id)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="samanvay-checklist-{checklist_id[:8]}.pdf"'})


# ---------- density (replaces CV) ----------

@app.post("/api/sectors/{sector_id}/density")
def set_sector_density(sector_id: str, body: DensityIn):
    return density.set_density(sector_id, body.density, body.actor)


# ---------- audit ----------

@app.get("/api/audit")
def get_audit():
    with read_conn() as conn:
        return [audit.row_to_entry(r) for r in conn.execute("SELECT * FROM audit_log ORDER BY idx DESC")]


@app.get("/api/audit/verify")
def verify_audit():
    with read_conn() as conn:
        return audit.verify(conn)


# ---------- notifications + voice ----------

@app.get("/api/notifications")
def get_notifications():
    with read_conn() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM notifications ORDER BY id DESC LIMIT 100")]


@app.post("/api/voice/asr")
def voice_asr(body: VoiceIn):
    return {"text": voice.transcribe(body.audio_base64, body.language, body.sampling_rate)}


# ---------- demo (DEMO_MODE only) ----------

def _require_demo():
    if not config.DEMO_MODE:
        raise HTTPException(status_code=404)


@app.post("/api/demo/tamper")
def demo_tamper():
    _require_demo()
    return demo.tamper()


@app.post("/api/demo/reset")
def demo_reset():
    _require_demo()
    demo.reset()
    return {"reset": True}


@app.post("/api/demo/scenario")
async def demo_scenario():
    _require_demo()
    demo.start_scenario()
    return {"started": True}


# ---------- Frontend (prod mode) ----------
# Any non-API path returns a file from frontend/dist, or index.html so that
# client-side routes like /field, /command, /audit work on refresh.

@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404)
    index = config.FRONTEND_DIST / "index.html"
    if not index.exists():
        return {"message": "Frontend not built yet. Run `npm run build` in frontend/, "
                           "or use dev mode at http://localhost:5173"}
    candidate = (config.FRONTEND_DIST / full_path).resolve()
    if full_path and candidate.is_file() and config.FRONTEND_DIST.resolve() in candidate.parents:
        headers = {"Cache-Control": "no-cache"} if candidate.name in ("sw.js", "index.html") else None
        return FileResponse(candidate, headers=headers)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
