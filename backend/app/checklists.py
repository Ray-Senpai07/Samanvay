"""Pre-Yatra checklist submissions (Loop 2).

A failed CRITICAL item auto-creates a CHECKLIST_FAILURE incident. Its id is
derived from (checklist id, item id), so a retried sync can never duplicate it.
"""
import json
import uuid

from . import audit
from .db import now_iso, read_conn, write_tx
from .errors import ServiceError
from .incidents import clean_time, create_in_tx, require_user, user_name
from .seed import CHECKLIST_TEMPLATE

_NS = uuid.UUID("6f1d2c3a-1b2c-4d5e-8f90-abcdef123456")


def submit(data: dict) -> dict:
    template = CHECKLIST_TEMPLATE
    if data.get("template_id", template["id"]) != template["id"]:
        raise ServiceError(400, "Unknown checklist template")
    answers = {a["item_id"]: a for a in data.get("items", [])}
    known = {i["id"] for i in template["items"]}
    if not answers or set(answers) - known:
        raise ServiceError(400, "Checklist items do not match the template")

    client_time = clean_time(data.get("client_time")) or now_iso()
    with write_tx() as conn:
        existing = conn.execute("SELECT * FROM checklists WHERE id = ?", (data["id"],)).fetchone()
        if existing:
            return {"duplicate": True, "checklist": summary(conn, existing)}
        require_user(conn, data["submitted_by"])
        if not conn.execute("SELECT 1 FROM sectors WHERE id = ?", (data["sector_id"],)).fetchone():
            raise ServiceError(400, "Unknown sector")

        # Unanswered items count as failed: "not checked" is not "OK".
        items = []
        for t in template["items"]:
            a = answers.get(t["id"], {})
            items.append({"item_id": t["id"], "passed": bool(a.get("passed")), "note": a.get("note", "")})
        failed = [i for i in items if not i["passed"]]

        conn.execute(
            "INSERT INTO checklists (id, template_id, sector_id, submitted_by, items, passed_count, failed_count,"
            " client_time, server_time) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (data["id"], template["id"], data["sector_id"], data["submitted_by"], json.dumps(items),
             len(items) - len(failed), len(failed), client_time, now_iso()),
        )
        audit.append(conn, data["submitted_by"], "CHECKLIST_SUBMITTED", data["id"], {
            "template_id": template["id"], "sector_id": data["sector_id"],
            "passed": len(items) - len(failed), "failed": len(failed),
            "failed_items": [i["item_id"] for i in failed],
        }, client_time)

        labels = {t["id"]: t for t in template["items"]}
        for item in failed:
            if labels[item["item_id"]]["critical"]:
                create_in_tx(
                    conn, id=str(uuid.uuid5(_NS, f"{data['id']}:{item['item_id']}")),
                    type="CHECKLIST_FAILURE", sector_id=data["sector_id"],
                    description=f"Critical checklist item failed: {labels[item['item_id']]['label']}"
                                + (f" ({item['note']})" if item["note"] else ""),
                    lat=None, lng=None, severity="HIGH", reported_by=data["submitted_by"],
                    client_time=client_time, source="CHECKLIST",
                )
        row = conn.execute("SELECT * FROM checklists WHERE id = ?", (data["id"],)).fetchone()
        return {"duplicate": False, "checklist": summary(conn, row)}


def summary(conn, row) -> dict:
    d = dict(row)
    d["items"] = json.loads(d["items"])
    d["submitted_by_name"] = user_name(conn, d["submitted_by"])
    s = conn.execute("SELECT name FROM sectors WHERE id = ?", (d["sector_id"],)).fetchone()
    d["sector_name"] = s["name"] if s else d["sector_id"]
    return d


def list_all(conn) -> list:
    rows = conn.execute("SELECT * FROM checklists ORDER BY server_time DESC").fetchall()
    return [summary(conn, r) for r in rows]


def get(checklist_id: str) -> dict:
    with read_conn() as conn:
        row = conn.execute("SELECT * FROM checklists WHERE id = ?", (checklist_id,)).fetchone()
        if not row:
            raise ServiceError(404, "Checklist not found")
        return summary(conn, row)
