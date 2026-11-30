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


# --- Core behaviour ---
ESCALATION_SECONDS = int(os.getenv("ESCALATION_SECONDS", "30"))
DEMO_MODE = _bool("DEMO_MODE", True)
# Tests switch the background escalation loop off and call the check directly.
ESCALATION_LOOP_ENABLED = _bool("ESCALATION_LOOP_ENABLED", True)
# A field write whose client_time is older than this (vs server_time) is flagged "delayed sync".
DELAYED_SYNC_SECONDS = int(os.getenv("DELAYED_SYNC_SECONDS", "60"))

_db = Path(os.getenv("DATABASE_PATH", "samanvay.db"))
DATABASE_PATH = _db if _db.is_absolute() else BACKEND_DIR / _db

# --- Map ---
MAP_TILE_URL = os.getenv("MAP_TILE_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
MAP_ATTRIBUTION = os.getenv("MAP_ATTRIBUTION", "© OpenStreetMap contributors")

# --- Notifications (M7) ---
NOTIFICATION_PROVIDER = os.getenv("NOTIFICATION_PROVIDER", "simulated")  # simulated | whatsapp
WHATSAPP_ENABLED = _bool("WHATSAPP_ENABLED", False)
WHATSAPP_API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v21.0")
WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN", "")

# --- Voice (M7): Bhashini ASR. All three must be set to enable it. ---
BHASHINI_USER_ID = os.getenv("BHASHINI_USER_ID", "")
BHASHINI_API_KEY = os.getenv("BHASHINI_API_KEY", "")
BHASHINI_PIPELINE_ID = os.getenv("BHASHINI_PIPELINE_ID", "")
BHASHINI_CONFIG_URL = os.getenv(
    "BHASHINI_CONFIG_URL", "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline"
)


def bhashini_enabled() -> bool:
    return bool(BHASHINI_USER_ID and BHASHINI_API_KEY and BHASHINI_PIPELINE_ID)
