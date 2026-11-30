"""Incident lifecycle: REPORTED -> ASSIGNED -> ACKNOWLEDGED -> RESOLVED.

Rules (kept deliberately simple):
- Every write is idempotent: incidents by their client UUID, actions by op_id.
- Status only moves forward. A late (offline) action that arrives after the
  incident has moved on is still accepted and audited, but never rolls it back.
- Escalation level is never rolled back either.
"""
import hashlib
from datetime import timedelta

from . import audit, config, notifications
from .db import now_iso, parse_iso, read_conn, write_tx
from .errors import ServiceError
from .seed import ESCALATION_CHAIN, INCIDENT_TYPES, OFFICER_ROLES

STATUS_ORDER = {"REPORTED": 0, "ASSIGNED": 1, "ACKNOWLEDGED": 2, "RESOLVED": 3}
SEVERITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}


# ---------- helpers ----------

def clean_time(value):
    """Accept an ISO time from the client, or None if missing/garbled."""
    if not value:
        return None
    try:
        parse_iso(value)
        return value
    except (ValueError, TypeError):
        return None


def get_user(conn, user_id):
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def user_name(conn, user_id) -> str:
    if user_id == "system":
        return "SAMANVAY (auto)"
    u = get_user(conn, user_id)
    return u["name"] if u else (user_id or "")


def require_user(conn, user_id):
    u = get_user(conn, user_id)
    if not u:
        raise ServiceError(400, f"Unknown user {user_id}")
    return u


def require_officer(conn, user_id):
    u = require_user(conn, user_id)
    if u["role"] not in OFFICER_ROLES:
        raise ServiceError(403, f"{u['name']} is not allowed to do this")
    return u


def op_already_done(conn, op_id: str, kind: str) -> bool:
    """Record op_id; return True if we've seen it before (duplicate retry)."""
    if not op_id:
        raise ServiceError(400, "op_id is required")
    seen = conn.execute("SELECT 1 FROM processed_ops WHERE op_id = ?", (op_id,)).fetchone()
    if seen:
        return True
    conn.execute("INSERT INTO processed_ops (op_id, kind, created_at) VALUES (?, ?, ?)", (op_id, kind, now_iso()))
    return False


def get_incident_row(conn, incident_id):
    row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
    if not row:
        raise ServiceError(404, f"Incident {incident_id} not found")
    return row


def level_name(conn, level: int) -> str:
    return user_name(conn, ESCALATION_CHAIN[level])


def to_dict(conn, row) -> dict:
    """Incident as JSON, plus computed fields the dashboard needs."""
    d = dict(row)
    sector = conn.execute("SELECT name FROM sectors WHERE id = ?", (d["sector_id"],)).fetchone()
    d["sector_name"] = sector["name"] if sector else d["sector_id"]
    d["assigned_to_name"] = user_name(conn, d["assigned_to"]) if d["assigned_to"] else None
    d["reported_by_name"] = user_name(conn, d["reported_by"]) if d["reported_by"] else None
    d["level_name"] = level_name(conn, d["escalation_level"])
    d["escalation_due_at"] = None
    d["next_level_name"] = None
    if d["status"] == "ASSIGNED" and d["escalation_level"] < len(ESCALATION_CHAIN) - 1 and d["last_escalated_at"]:
        due = parse_iso(d["last_escalated_at"]) + timedelta(seconds=config.ESCALATION_SECONDS)
        d["escalation_due_at"] = due.isoformat(timespec="milliseconds")
        d["next_level_name"] = level_name(conn, d["escalation_level"] + 1)
    return d


def list_incidents(conn) -> list:
    rows = conn.execute(
        "SELECT * FROM incidents ORDER BY (status = 'RESOLVED'), server_time DESC"
    ).fetchall()
    return [to_dict(conn, r) for r in rows]


# ---------- create ----------

def create_in_tx(conn, *, id, type, sector_id, description, lat, lng, severity, reported_by,
                 client_time, source="FIELD", actor=None):
    """Create an incident inside an existing transaction. Returns (row, duplicate)."""
    existing = conn.execute("SELECT * FROM incidents WHERE id = ?", (id,)).fetchone()
    if existing:
        return existing, True
    if type not in INCIDENT_TYPES:
        raise ServiceError(400, f"Unknown incident type {type}")
    severity = (severity or "MEDIUM").upper()
    if severity not in SEVERITIES:
        raise ServiceError(400, f"Unknown severity {severity}")
    sector = conn.execute("SELECT * FROM sectors WHERE id = ?", (sector_id,)).fetchone()
    if not sector:
        raise ServiceError(400, f"Unknown sector {sector_id}")
    if reported_by != "system":
        require_user(conn, reported_by)
    client_time = clean_time(client_time) or now_iso()
    if lat is None or lng is None:
        # No GPS: place near the sector centre, nudged by a stable offset from the id so pins don't stack.
        h = int(hashlib.sha256(id.encode()).hexdigest()[:8], 16)
        lat = sector["lat"] + ((h % 1000) / 1000 - 0.5) * 0.0006
        lng = sector["lng"] + (((h // 1000) % 1000) / 1000 - 0.5) * 0.0006

    conn.execute(
        "INSERT INTO incidents (id, type, sector_id, description, lat, lng, severity, status, escalation_level,"
        " reported_by, source, client_time, server_time) VALUES (?, ?, ?, ?, ?, ?, ?, 'REPORTED', 0, ?, ?, ?, ?)",
        (id, type, sector_id, description or "", lat, lng, severity, reported_by, source, client_time, now_iso()),
    )
    audit.append(conn, actor or reported_by, "INCIDENT_REPORTED", id, {
        "type": type, "sector_id": sector_id, "severity": severity,
        "description": description or "", "lat": lat, "lng": lng, "source": source,
    }, client_time)
    return conn.execute("SELECT * FROM incidents WHERE id = ?", (id,)).fetchone(), False


def create(data: dict) -> dict:
    with write_tx() as conn:
        row, duplicate = create_in_tx(conn, **data)
        return {"duplicate": duplicate, "incident": to_dict(conn, row)}


# ---------- assign ----------

def assign_in_tx(conn, incident_id, actor, assignee, client_time=None):
    row = get_incident_row(conn, incident_id)
    if assignee not in ESCALATION_CHAIN:
        raise ServiceError(400, "Assignee must be in the escalation chain")
    if STATUS_ORDER[row["status"]] >= STATUS_ORDER["ACKNOWLEDGED"]:
        raise ServiceError(409, f"Incident is already {row['status']}")
    level = ESCALATION_CHAIN.index(assignee)
    level = max(level, row["escalation_level"])  # never roll an escalation back
    assignee = ESCALATION_CHAIN[level]
    now = now_iso()
    conn.execute(
        "UPDATE incidents SET status='ASSIGNED', escalation_level=?, assigned_to=?, assigned_at=?,"
        " last_escalated_at=? WHERE id=?",
        (level, assignee, now, now, incident_id),
    )
    audit.append(conn, actor, "ASSIGNED", incident_id,
                 {"assignee": assignee, "escalation_level": level}, client_time)
    notifications.notify(
        conn, assignee,
        f"🚨 {row['type'].replace('_', ' ')} at {sector_name(conn, row['sector_id'])} ({row['severity']}). "
        f"Assigned to you. Please ACKNOWLEDGE within {config.ESCALATION_SECONDS}s or it escalates.",
        incident_id, actor,
    )


def sector_name(conn, sector_id) -> str:
    s = conn.execute("SELECT name FROM sectors WHERE id = ?", (sector_id,)).fetchone()
    return s["name"] if s else sector_id


def assign(incident_id, op_id, actor, assignee, client_time=None) -> dict:
    with write_tx() as conn:
        require_officer(conn, actor)
        get_incident_row(conn, incident_id)
        if op_already_done(conn, op_id, "assign"):
            return {"duplicate": True, "incident": to_dict(conn, get_incident_row(conn, incident_id))}
        assign_in_tx(conn, incident_id, actor, assignee, clean_time(client_time))
        return {"duplicate": False, "incident": to_dict(conn, get_incident_row(conn, incident_id))}


# ---------- acknowledge / resolve ----------

def _advance(incident_id, op_id, actor, client_time, target: str, action: str) -> dict:
    client_time = clean_time(client_time)
    with write_tx() as conn:
        require_officer(conn, actor)
        row = get_incident_row(conn, incident_id)
        if op_already_done(conn, op_id, action.lower()):
            return {"duplicate": True, "incident": to_dict(conn, row)}

        moved = STATUS_ORDER[target] > STATUS_ORDER[row["status"]]
        now = now_iso()
        if moved:
            if target == "ACKNOWLEDGED":
                conn.execute("UPDATE incidents SET status='ACKNOWLEDGED', acknowledged_by=?, acknowledged_at=? "
                             "WHERE id=?", (actor, now, incident_id))
            else:
                conn.execute("UPDATE incidents SET status='RESOLVED', resolved_by=?, resolved_at=? "
                             "WHERE id=?", (actor, now, incident_id))
        payload = {"from_status": row["status"], "escalation_level": row["escalation_level"]}
        if not moved:
            payload["status_unchanged"] = True  # late action: accepted + recorded, no rollback
        audit.append(conn, actor, action, incident_id, payload, client_time)
        return {"duplicate": False, "incident": to_dict(conn, get_incident_row(conn, incident_id))}


def acknowledge(incident_id, op_id, actor, client_time=None) -> dict:
    return _advance(incident_id, op_id, actor, client_time, "ACKNOWLEDGED", "ACKNOWLEDGED")


def resolve(incident_id, op_id, actor, client_time=None) -> dict:
    return _advance(incident_id, op_id, actor, client_time, "RESOLVED", "RESOLVED")


def get_all() -> list:
    with read_conn() as conn:
        return list_incidents(conn)
