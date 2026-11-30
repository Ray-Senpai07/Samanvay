"""Demo seed data: users (pick-from-list login), sectors, checklist template.

!!! SECTOR COORDINATES ARE PLACEHOLDERS !!!
They are rough guesses along Bada Danda between Shree Jagannath Temple and
Gundicha Temple, Puri. Verify every lat/lng on a real map (or on the ground)
before showing this to anyone as accurate.
"""
from .db import get_conn

USERS = [
    # id, name, role, escalation_rank, phone (fake, demo only)
    ("u-ramesh", "Volunteer Ramesh", "VOLUNTEER", None, "+910000000001"),
    ("u-control", "Control Room Operator", "CONTROL_ROOM", None, "+910000000002"),
    ("u-sector-officer", "Sector Officer", "SECTOR_OFFICER", 0, "+910000000003"),
    ("u-sp", "SP Puri", "SP", 1, "+910000000004"),
    ("u-collector", "Collector Puri", "COLLECTOR", 2, "+910000000005"),
]

# Escalation chain, lowest to highest. Index = incident.escalation_level.
ESCALATION_CHAIN = ["u-sector-officer", "u-sp", "u-collector"]

# Roles allowed to assign / acknowledge / resolve. Volunteers can only report and fill checklists.
OFFICER_ROLES = {"SECTOR_OFFICER", "SP", "COLLECTOR", "CONTROL_ROOM"}

SECTORS = [
    # id, name, lat, lng   -- ALL PLACEHOLDERS, verify before use
    ("s-gundicha", "Gundicha Temple Gate", 19.8128, 85.8346),
    ("s-saradhabali", "Saradhabali", 19.8112, 85.8322),
    ("s-balagandi", "Balagandi Chhak", 19.8095, 85.8290),
    ("s-badadanda-mid", "Bada Danda (Mid)", 19.8075, 85.8250),
    ("s-singhadwara", "Singhadwara (Jagannath Temple)", 19.8050, 85.8185),
]

INCIDENT_TYPES = ["CROWD_SURGE", "MEDICAL", "LOST_CHILD", "FIRE", "BARRICADE_BREACH", "OTHER",
                  "DENSITY_ALERT", "CHECKLIST_FAILURE"]

CHECKLIST_TEMPLATE = {
    "id": "pre-yatra-sector-safety",
    "title": "Pre-Yatra Sector Safety Checklist",
    "items": [
        {"id": "barricades", "label": "Barricades in place and secured", "critical": True},
        {"id": "exit_clear", "label": "Emergency exit routes clear", "critical": True},
        {"id": "ambulance_route", "label": "Ambulance route clear", "critical": True},
        {"id": "medical_point", "label": "Medical point staffed", "critical": True},
        {"id": "water", "label": "Drinking water available", "critical": False},
        {"id": "lighting", "label": "Lighting working", "critical": False},
        {"id": "pa_system", "label": "PA system tested", "critical": False},
        {"id": "volunteers", "label": "Volunteer count as per plan", "critical": False},
        {"id": "signage", "label": "Signage and lost-and-found desk visible", "critical": False},
        {"id": "fire_safety", "label": "Fire extinguishers available", "critical": False},
    ],
}


def seed() -> None:
    """Insert seed rows. Safe to run many times (INSERT OR IGNORE)."""
    conn = get_conn()
    try:
        conn.executemany(
            "INSERT OR IGNORE INTO users (id, name, role, escalation_rank, phone) VALUES (?, ?, ?, ?, ?)",
            USERS,
        )
        conn.executemany(
            "INSERT OR IGNORE INTO sectors (id, name, lat, lng, is_placeholder) VALUES (?, ?, ?, ?, 1)",
            SECTORS,
        )
        conn.commit()
    finally:
        conn.close()
