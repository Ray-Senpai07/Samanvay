"""SAMANVAY backend: FastAPI app.

Run (from backend/):  uvicorn app.main:app --reload --port 8000
In prod mode it also serves the built React app from frontend/dist.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import config
from .db import get_conn, init_db
from .seed import seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed()
    yield


app = FastAPI(title="SAMANVAY", lifespan=lifespan)


# ---------- API ----------

@app.get("/api/health")
def health():
    with get_conn() as conn:
        sectors = conn.execute("SELECT COUNT(*) FROM sectors").fetchone()[0]
        users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    return {
        "status": "ok",
        "app": "SAMANVAY",
        "server_time": datetime.now(timezone.utc).isoformat(),
        "demo_mode": config.DEMO_MODE,
        "escalation_seconds": config.ESCALATION_SECONDS,
        "seed": {"users": users, "sectors": sectors},
    }


@app.get("/api/config")
def public_config():
    """Settings the frontend needs (map tiles etc.)."""
    return {
        "map_tile_url": config.MAP_TILE_URL,
        "map_attribution": config.MAP_ATTRIBUTION,
        "demo_mode": config.DEMO_MODE,
        "escalation_seconds": config.ESCALATION_SECONDS,
    }


@app.get("/api/users")
def list_users():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY escalation_rank IS NOT NULL, escalation_rank").fetchall()
    return [dict(r) for r in rows]


@app.get("/api/sectors")
def list_sectors():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM sectors").fetchall()
    return [dict(r) for r in rows]


# ---------- Frontend (prod mode) ----------
# Any non-API path returns a file from frontend/dist, or index.html so that
# client-side routes like /field, /command, /audit work on refresh.

@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404)
    index = config.FRONTEND_DIST / "index.html"
    if not index.exists():
        return {
            "message": "Frontend not built yet. Run `npm run build` in frontend/, "
                       "or use dev mode at http://localhost:5173",
        }
    candidate = (config.FRONTEND_DIST / full_path).resolve()
    if full_path and candidate.is_file() and config.FRONTEND_DIST.resolve() in candidate.parents:
        return FileResponse(candidate)
    return FileResponse(index)
