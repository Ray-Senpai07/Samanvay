"""SQLite connection helper and schema. Plain sqlite3, no ORM."""
import sqlite3

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    role            TEXT NOT NULL,          -- VOLUNTEER | SECTOR_OFFICER | SP | COLLECTOR
    escalation_rank INTEGER                 -- 0 = Sector Officer, 1 = SP, 2 = Collector, NULL = not in chain
);

CREATE TABLE IF NOT EXISTS sectors (
    id             TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    lat            REAL NOT NULL,
    lng            REAL NOT NULL,
    is_placeholder INTEGER NOT NULL DEFAULT 1   -- 1 = coordinates NOT yet verified on the ground
);

CREATE TABLE IF NOT EXISTS incidents (
    id               TEXT PRIMARY KEY,      -- client-generated UUID (makes retries idempotent)
    type             TEXT NOT NULL,
    sector_id        TEXT NOT NULL REFERENCES sectors(id),
    description      TEXT,
    lat              REAL,
    lng              REAL,
    severity         TEXT NOT NULL DEFAULT 'MEDIUM',   -- LOW | MEDIUM | HIGH | CRITICAL
    status           TEXT NOT NULL DEFAULT 'REPORTED', -- REPORTED | ASSIGNED | ACKNOWLEDGED | RESOLVED
    escalation_level INTEGER NOT NULL DEFAULT 0,       -- index into the escalation chain
    reported_by      TEXT REFERENCES users(id),
    assigned_to      TEXT,
    client_time      TEXT NOT NULL,         -- when the field device says it happened (ISO 8601)
    server_time      TEXT NOT NULL          -- when the server received it (ISO 8601, UTC)
);
"""


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
