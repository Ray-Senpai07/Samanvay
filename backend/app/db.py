"""SQLite schema, connections, and the single write lock.

Every write goes through `write_tx()`: one global lock + one transaction.
That is what keeps the audit hash chain from ever forking.
"""
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config, events

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    role            TEXT NOT NULL,          -- VOLUNTEER | SECTOR_OFFICER | SP | COLLECTOR | CONTROL_ROOM
    escalation_rank INTEGER,                -- 0 = Sector Officer, 1 = SP, 2 = Collector, NULL = not in chain
    phone           TEXT                    -- demo only, used by the WhatsApp stub
);

CREATE TABLE IF NOT EXISTS sectors (
    id             TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    lat            REAL NOT NULL,
    lng            REAL NOT NULL,
    is_placeholder INTEGER NOT NULL DEFAULT 1,  -- 1 = coordinates NOT yet verified on the ground
    density        REAL NOT NULL DEFAULT 1.0    -- people per m², set by the slider (stands in for CV)
);

CREATE TABLE IF NOT EXISTS incidents (
    id                TEXT PRIMARY KEY,     -- client-generated UUID (makes retries idempotent)
    type              TEXT NOT NULL,
    sector_id         TEXT NOT NULL REFERENCES sectors(id),
    description       TEXT,
    lat               REAL,
    lng               REAL,
    severity          TEXT NOT NULL DEFAULT 'MEDIUM',   -- LOW | MEDIUM | HIGH | CRITICAL
    status            TEXT NOT NULL DEFAULT 'REPORTED', -- REPORTED | ASSIGNED | ACKNOWLEDGED | RESOLVED
    escalation_level  INTEGER NOT NULL DEFAULT 0,       -- index into the escalation chain
    reported_by       TEXT,
    assigned_to       TEXT,                 -- user currently responsible
    assigned_at       TEXT,
    last_escalated_at TEXT,                 -- escalation timer starts from here
    acknowledged_by   TEXT,
    acknowledged_at   TEXT,
    resolved_by       TEXT,
    resolved_at       TEXT,
    source            TEXT NOT NULL DEFAULT 'FIELD',    -- FIELD | DENSITY | CHECKLIST
    client_time       TEXT NOT NULL,
    server_time       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    idx         INTEGER PRIMARY KEY,        -- 0, 1, 2, ... (the "index" in the hash)
    prev_hash   TEXT NOT NULL,
    actor       TEXT NOT NULL,
    action      TEXT NOT NULL,
    entity_id   TEXT,
    payload     TEXT NOT NULL,              -- canonical JSON
    client_time TEXT,
    server_time TEXT NOT NULL,
    entry_hash  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS processed_ops (
    op_id      TEXT PRIMARY KEY,            -- client UUID of an action (assign/ack/resolve/...)
    kind       TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS checklists (
    id           TEXT PRIMARY KEY,          -- client UUID
    template_id  TEXT NOT NULL,
    sector_id    TEXT NOT NULL REFERENCES sectors(id),
    submitted_by TEXT NOT NULL,
    items        TEXT NOT NULL,             -- JSON list of {item_id, passed, note}
    passed_count INTEGER NOT NULL,
    failed_count INTEGER NOT NULL,
    client_time  TEXT NOT NULL,
    server_time  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    to_user     TEXT NOT NULL,
    channel     TEXT NOT NULL,              -- simulated-whatsapp | whatsapp
    message     TEXT NOT NULL,
    incident_id TEXT,
    status      TEXT NOT NULL,              -- SENT | FAILED
    server_time TEXT NOT NULL
);
"""

WRITE_LOCK = threading.Lock()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def parse_iso(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DATABASE_PATH, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def read_conn():
    conn = get_conn()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def write_tx():
    """Serialize ALL writes: take the global lock, run one transaction, commit, notify listeners."""
    with WRITE_LOCK:
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    events.bump()  # tell live dashboards something changed


def init_db() -> None:
    conn = get_conn()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
