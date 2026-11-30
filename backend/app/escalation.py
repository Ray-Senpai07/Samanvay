"""Auto-escalation.

A background asyncio task runs check_escalations() every second. An ASSIGNED
incident that nobody acknowledged within ESCALATION_SECONDS (since assignment or
the last escalation) moves one step up: Sector Officer -> SP -> Collector.
Acknowledging stops it.
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from . import audit, config, notifications
from .db import parse_iso, read_conn, write_tx
from .incidents import sector_name, user_name
from .seed import ESCALATION_CHAIN

log = logging.getLogger("samanvay.escalation")
TOP_LEVEL = len(ESCALATION_CHAIN) - 1


def _due_ids(conn, now: datetime) -> list:
    rows = conn.execute(
        "SELECT id, last_escalated_at FROM incidents WHERE status='ASSIGNED' AND escalation_level < ?",
        (TOP_LEVEL,),
    ).fetchall()
    limit = timedelta(seconds=config.ESCALATION_SECONDS)
    return [r["id"] for r in rows if r["last_escalated_at"] and now >= parse_iso(r["last_escalated_at"]) + limit]


def check_escalations(now: datetime | None = None) -> list:
    """Escalate every overdue incident. Returns the escalated incident ids."""
    now = now or datetime.now(timezone.utc)
    with read_conn() as conn:  # cheap read first, so we don't take the write lock every second
        if not _due_ids(conn, now):
            return []

    escalated = []
    with write_tx() as conn:
        for incident_id in _due_ids(conn, now):  # re-check under the lock (an ack may have just landed)
            row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
            old_level = row["escalation_level"]
            new_level = old_level + 1
            new_user = ESCALATION_CHAIN[new_level]
            stamp = now.isoformat(timespec="milliseconds")
            conn.execute(
                "UPDATE incidents SET escalation_level=?, assigned_to=?, last_escalated_at=? WHERE id=?",
                (new_level, new_user, stamp, incident_id),
            )
            audit.append(conn, "system", "ESCALATED", incident_id, {
                "from_level": old_level, "to_level": new_level,
                "from_user": ESCALATION_CHAIN[old_level], "to_user": new_user,
                "reason": f"Not acknowledged within {config.ESCALATION_SECONDS}s",
            })
            notifications.notify(
                conn, new_user,
                f"⚠️ ESCALATED to you: {row['type'].replace('_', ' ')} at {sector_name(conn, row['sector_id'])} "
                f"was NOT acknowledged by {user_name(conn, ESCALATION_CHAIN[old_level])} "
                f"within {config.ESCALATION_SECONDS}s. Please acknowledge now.",
                incident_id,
            )
            escalated.append(incident_id)
    return escalated


async def escalation_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(check_escalations)
        except Exception:  # keep the loop alive no matter what
            log.exception("escalation check failed")
        await asyncio.sleep(1)
