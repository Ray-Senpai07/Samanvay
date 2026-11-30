"""DEMO_MODE-only helpers: tamper, reset, and the scripted demo scenario."""
import asyncio
import json
import uuid
from datetime import datetime, timezone

from . import audit, config, density, events, incidents
from .db import WRITE_LOCK, get_conn, now_iso, read_conn, write_tx
from .errors import ServiceError
from .seed import seed

scenario = {"running": False, "steps": [], "started_at": None}


def _step(text: str) -> None:
    scenario["steps"].append({"time": now_iso(), "text": text})
    events.bump()


# ---------- tamper / reset ----------

def tamper() -> dict:
    """Silently edit one OLD audit row directly in SQLite, bypassing the app (like a rogue DB admin)."""
    with WRITE_LOCK:
        conn = get_conn()
        try:
            rows = conn.execute("SELECT * FROM audit_log ORDER BY idx").fetchall()
            if len(rows) < 2:
                raise ServiceError(409, "Need at least 2 audit entries to tamper with")
            # Prefer an early ASSIGNED entry: "someone rewrote who was responsible".
            target = next((r for r in rows[:-1] if r["action"] == "ASSIGNED"), rows[len(rows) // 3])
            payload = json.loads(target["payload"])
            if "assignee" in payload:
                field, before = "payload.assignee", payload["assignee"]
                payload["assignee"] = "u-ramesh"
                conn.execute("UPDATE audit_log SET payload = ? WHERE idx = ?",
                             (audit.canonical_json(payload), target["idx"]))
                after = "u-ramesh"
            else:
                field, before, after = "actor", target["actor"], "u-ramesh"
                conn.execute("UPDATE audit_log SET actor = ? WHERE idx = ?", (after, target["idx"]))
            conn.commit()
        finally:
            conn.close()
    events.bump()
    return {"tampered_index": target["idx"], "field": field, "before": before, "after": after}


def reset() -> None:
    with write_tx() as conn:
        for table in ("audit_log", "incidents", "processed_ops", "checklists", "notifications"):
            conn.execute(f"DELETE FROM {table}")
        conn.execute("UPDATE sectors SET density = 1.0")
    seed()
    if not scenario["running"]:
        scenario["steps"] = []


# ---------- scripted scenario ----------

async def _wait_for(predicate, timeout: float) -> bool:
    end = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < end:
        if await asyncio.to_thread(predicate):
            return True
        await asyncio.sleep(0.5)
    return False


def _incident(incident_id: str):
    with read_conn() as conn:
        return conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()


def _ts() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


async def run_scenario() -> None:
    t = asyncio.to_thread
    try:
        await t(reset)
        scenario["steps"] = []
        _step("Demo started: data reset. Watch the Saradhabali circle on the map.")
        await asyncio.sleep(2)

        alert_id = None
        for value in (1.8, 2.6, 3.4, 4.3, 5.6):
            r = await t(density.set_density, "s-saradhabali", value, "u-control")
            _step(f"Saradhabali density {value} people/m² → {r['level'].upper()}")
            if r["alert_incident"]:
                alert_id = r["alert_incident"]["id"]
                _step("CRITICAL: DENSITY_ALERT incident auto-created and assigned to Sector Officer.")
            await asyncio.sleep(2)

        if alert_id:
            await asyncio.sleep(2)
            await t(incidents.acknowledge, alert_id, str(uuid.uuid4()), "u-sector-officer", _ts())
            _step("Sector Officer ACKNOWLEDGED the density alert (good path) and opened a diversion.")
            await asyncio.sleep(2)
            await t(density.set_density, "s-saradhabali", 3.8, "u-control")
            _step("Saradhabali density back down to 3.8 (WATCH).")
            await asyncio.sleep(2)

        report_id = str(uuid.uuid4())
        await t(incidents.create, {
            "id": report_id, "type": "MEDICAL", "sector_id": "s-saradhabali",
            "description": "Elderly pilgrim collapsed near barricade 3", "lat": None, "lng": None,
            "severity": "HIGH", "reported_by": "u-ramesh", "client_time": _ts(),
        })
        _step("Volunteer Ramesh reported: MEDICAL, elderly pilgrim collapsed near barricade 3.")
        await asyncio.sleep(3)
        await t(incidents.assign, report_id, str(uuid.uuid4()), "u-control", "u-sector-officer", _ts())
        _step(f"Control Room assigned it to Sector Officer. Nobody acknowledges… "
              f"auto-escalation in {config.ESCALATION_SECONDS}s.")

        escalated = await _wait_for(lambda: (_incident(report_id)["escalation_level"] or 0) >= 1,
                                    config.ESCALATION_SECONDS + 15)
        if escalated:
            _step("AUTO-ESCALATED to SP Puri (no acknowledgement). WhatsApp-style alert sent.")
        await asyncio.sleep(4)
        await t(incidents.acknowledge, report_id, str(uuid.uuid4()), "u-sp", _ts())
        _step("SP Puri ACKNOWLEDGED. Medical team dispatched.")
        await asyncio.sleep(4)
        await t(incidents.resolve, report_id, str(uuid.uuid4()), "u-sp", _ts())
        _step("SP Puri RESOLVED the incident.")
        await asyncio.sleep(3)

        result = await t(tamper)
        with read_conn() as conn:
            v = audit.verify(conn)
        _step(f"Someone silently edited audit entry #{result['tampered_index']} ({result['field']}) "
              f"directly in the database.")
        _step(f"Chain check: {'VALID' if v['valid'] else 'BROKEN at entry ' + str(v['first_broken_index'])}. "
              f"Open /audit and press Verify chain.")
    except Exception as exc:
        _step(f"Demo stopped with error: {exc}")
    finally:
        scenario["running"] = False
        events.bump()


def start_scenario() -> None:
    if scenario["running"]:
        raise ServiceError(409, "Demo scenario is already running")
    scenario.update(running=True, steps=[], started_at=now_iso())
    scenario["_task"] = asyncio.get_running_loop().create_task(run_scenario())  # keep a reference


def public_state() -> dict:
    return {k: v for k, v in scenario.items() if not k.startswith("_")}
