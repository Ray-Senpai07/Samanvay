"""Central configuration, read from the project-root .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

load_dotenv(PROJECT_ROOT / ".env")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


ESCALATION_SECONDS = int(os.getenv("ESCALATION_SECONDS", "30"))
DEMO_MODE = _bool("DEMO_MODE", True)

_db = Path(os.getenv("DATABASE_PATH", "samanvay.db"))
DATABASE_PATH = _db if _db.is_absolute() else BACKEND_DIR / _db

MAP_TILE_URL = os.getenv("MAP_TILE_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
MAP_ATTRIBUTION = os.getenv("MAP_ATTRIBUTION", "© OpenStreetMap contributors")
