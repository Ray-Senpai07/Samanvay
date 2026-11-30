"""Crowd density thresholds (people per square metre).

!!! ILLUSTRATIVE VALUES — verify against Fruin (Pedestrian Planning and Design)
!!! and G. Keith Still (crowd safety / crowd dynamics) sources before any real use.

This is the ONE place these numbers live. The frontend reads them via /api/config.
"""

DENSITY_WATCH = 2.0     # >= 2  -> watch   (amber)
DENSITY_WARNING = 4.0   # >= 4  -> warning (orange)
DENSITY_CRITICAL = 5.0  # >  5  -> critical (red) -> auto DENSITY_ALERT incident

LEVEL_COLORS = {
    "normal": "#2e7d32",
    "watch": "#f9a825",
    "warning": "#ef6c00",
    "critical": "#c62828",
}

SOURCE_NOTE = "Illustrative thresholds — verify against Fruin / G. Keith Still sources."


def density_level(ppm2: float) -> str:
    """Map people-per-m² to a named level."""
    if ppm2 > DENSITY_CRITICAL:
        return "critical"
    if ppm2 >= DENSITY_WARNING:
        return "warning"
    if ppm2 >= DENSITY_WATCH:
        return "watch"
    return "normal"


def as_dict() -> dict:
    return {
        "watch": DENSITY_WATCH,
        "warning": DENSITY_WARNING,
        "critical": DENSITY_CRITICAL,
        "colors": LEVEL_COLORS,
        "note": SOURCE_NOTE,
    }
