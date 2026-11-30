"""Density slider (stands in for CCTV/AI crowd counting).

Crossing INTO the critical level auto-creates a DENSITY_ALERT incident that is
auto-assigned to the Sector Officer, so it enters the normal escalation flow.
"""
import uuid

from . import audit, thresholds
from .db import write_tx
from .errors import ServiceError
from .incidents import assign_in_tx, create_in_tx, require_user, to_dict
from .seed import ESCALATION_CHAIN


def set_density(sector_id: str, density: float, actor: str) -> dict:
    if density < 0 or density > 10:
        raise ServiceError(400, "Density must be between 0 and 10 people/m²")
    with write_tx() as conn:
        require_user(conn, actor)
        sector = conn.execute("SELECT * FROM sectors WHERE id = ?", (sector_id,)).fetchone()
        if not sector:
            raise ServiceError(404, f"Unknown sector {sector_id}")
        old_level = thresholds.density_level(sector["density"])
        new_level = thresholds.density_level(density)
        conn.execute("UPDATE sectors SET density = ? WHERE id = ?", (density, sector_id))

        result = {"sector_id": sector_id, "density": density, "level": new_level, "alert_incident": None}
        if new_level == "critical" and old_level != "critical":
            open_alert = conn.execute(
                "SELECT id FROM incidents WHERE sector_id=? AND type='DENSITY_ALERT' AND status != 'RESOLVED'",
                (sector_id,),
            ).fetchone()
            if not open_alert:
                incident_id = str(uuid.uuid4())
                audit.append(conn, "system", "DENSITY_ALERT", incident_id, {
                    "sector_id": sector_id, "density": density,
                    "threshold": thresholds.DENSITY_CRITICAL, "set_by": actor,
                })
                create_in_tx(
                    conn, id=incident_id, type="DENSITY_ALERT", sector_id=sector_id,
                    description=f"Crowd density {density:.1f} people/m² exceeds critical "
                                f"threshold {thresholds.DENSITY_CRITICAL} (illustrative).",
                    lat=None, lng=None, severity="CRITICAL", reported_by="system",
                    client_time=None, source="DENSITY", actor="system",
                )
                assign_in_tx(conn, incident_id, "system", ESCALATION_CHAIN[0])
                row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
                result["alert_incident"] = to_dict(conn, row)
        return result
