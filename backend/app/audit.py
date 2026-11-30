"""Hash-chained, append-only audit log.

Each entry stores the hash of the previous entry. entry_hash is the SHA-256 of
the canonical JSON (sorted keys, no whitespace) of every other field. Editing
any old row changes its hash, which no longer matches the next row's prev_hash
-> verify() reports exactly where the chain breaks.
"""
import hashlib
import json
import sqlite3

from . import config
from .db import now_iso, parse_iso

GENESIS_HASH = "0" * 64

ACTIONS = {
    "INCIDENT_REPORTED",
    "ASSIGNED",
    "ACKNOWLEDGED",
    "ESCALATED",
    "RESOLVED",
    "CHECKLIST_SUBMITTED",
    "DENSITY_ALERT",
    "NOTIFICATION_SENT",
}


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_hash(index: int, prev_hash: str, actor: str, action: str, entity_id, payload: dict,
                 client_time, server_time: str) -> str:
    body = {
        "index": index,
        "prev_hash": prev_hash,
        "actor": actor,
        "action": action,
        "entity_id": entity_id,
        "payload": payload,
        "client_time": client_time,
        "server_time": server_time,
    }
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


def is_delayed(client_time, server_time: str) -> bool:
    if not client_time:
        return False
    try:
        lag = (parse_iso(server_time) - parse_iso(client_time)).total_seconds()
    except ValueError:
        return False
    return lag > config.DELAYED_SYNC_SECONDS


def append(conn: sqlite3.Connection, actor: str, action: str, entity_id, payload: dict,
           client_time=None) -> dict:
    """Append one entry. MUST be called inside db.write_tx() (which holds the global lock)."""
    if action not in ACTIONS:
        raise ValueError(f"Unknown audit action {action}")
    server_time = now_iso()
    payload = dict(payload or {})
    if is_delayed(client_time, server_time):
        payload["delayed_sync"] = True

    last = conn.execute("SELECT idx, entry_hash FROM audit_log ORDER BY idx DESC LIMIT 1").fetchone()
    index = 0 if last is None else last["idx"] + 1
    prev_hash = GENESIS_HASH if last is None else last["entry_hash"]

    entry_hash = compute_hash(index, prev_hash, actor, action, entity_id, payload, client_time, server_time)
    conn.execute(
        "INSERT INTO audit_log (idx, prev_hash, actor, action, entity_id, payload, client_time, server_time, entry_hash)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (index, prev_hash, actor, action, entity_id, canonical_json(payload), client_time, server_time, entry_hash),
    )
    return {"index": index, "entry_hash": entry_hash, "prev_hash": prev_hash}


def row_to_entry(row) -> dict:
    payload = json.loads(row["payload"])
    return {
        "index": row["idx"],
        "prev_hash": row["prev_hash"],
        "actor": row["actor"],
        "action": row["action"],
        "entity_id": row["entity_id"],
        "payload": payload,
        "client_time": row["client_time"],
        "server_time": row["server_time"],
        "entry_hash": row["entry_hash"],
        "delayed_sync": bool(payload.get("delayed_sync")),
    }


def verify(conn: sqlite3.Connection) -> dict:
    """Walk the chain from genesis. Returns {valid, checked, first_broken_index}."""
    expected_prev = GENESIS_HASH
    checked = 0
    for i, row in enumerate(conn.execute("SELECT * FROM audit_log ORDER BY idx")):
        try:
            payload = json.loads(row["payload"])
        except ValueError:
            return {"valid": False, "checked": checked, "first_broken_index": row["idx"]}
        recomputed = compute_hash(row["idx"], row["prev_hash"], row["actor"], row["action"],
                                  row["entity_id"], payload, row["client_time"], row["server_time"])
        if row["idx"] != i or row["prev_hash"] != expected_prev or recomputed != row["entry_hash"]:
            return {"valid": False, "checked": checked, "first_broken_index": row["idx"]}
        expected_prev = row["entry_hash"]
        checked += 1
    return {"valid": True, "checked": checked, "first_broken_index": None}
