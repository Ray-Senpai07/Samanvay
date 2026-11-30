"""Demo seed data: users (pick-from-list login) and sectors.

!!! SECTOR COORDINATES ARE PLACEHOLDERS !!!
They are rough guesses along Bada Danda between Shree Jagannath Temple and
Gundicha Temple, Puri. Verify every lat/lng on a real map (or on the ground)
before showing this to anyone as accurate.
"""
from .db import get_conn

USERS = [
    # id, name, role, escalation_rank
    ("u-ramesh", "Volunteer Ramesh", "VOLUNTEER", None),
    ("u-sector-officer", "Sector Officer", "SECTOR_OFFICER", 0),
    ("u-sp", "SP Puri", "SP", 1),
    ("u-collector", "Collector Puri", "COLLECTOR", 2),
]

# Escalation chain, lowest to highest. Index = incident.escalation_level.
ESCALATION_CHAIN = ["u-sector-officer", "u-sp", "u-collector"]

SECTORS = [
    # id, name, lat, lng   -- ALL PLACEHOLDERS, verify before use
    ("s-gundicha", "Gundicha Temple Gate", 19.8128, 85.8346),
    ("s-saradhabali", "Saradhabali", 19.8112, 85.8322),
    ("s-balagandi", "Balagandi Chhak", 19.8095, 85.8290),
    ("s-badadanda-mid", "Bada Danda (Mid)", 19.8075, 85.8250),
    ("s-singhadwara", "Singhadwara (Jagannath Temple)", 19.8050, 85.8185),
]


def seed() -> None:
    """Insert seed rows. Safe to run many times (INSERT OR IGNORE)."""
    with get_conn() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO users (id, name, role, escalation_rank) VALUES (?, ?, ?, ?)",
            USERS,
        )
        conn.executemany(
            "INSERT OR IGNORE INTO sectors (id, name, lat, lng, is_placeholder) VALUES (?, ?, ?, ?, 1)",
            SECTORS,
        )
