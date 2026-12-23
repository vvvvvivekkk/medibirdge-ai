"""Settings. Values come from api/.env or the real environment."""
import os
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent
_env = API_DIR / ".env"
if _env.exists():
    for line in _env.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())

DATA_DIR = Path(os.getenv("MEDIBRIDGE_DATA") or API_DIR / "data")
DATA_DIR.mkdir(parents=True, exist_ok=True)
FILES_DIR = DATA_DIR / "files"
FILES_DIR.mkdir(exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{DATA_DIR / 'medibridge.db'}"
AI_KEY = os.getenv("ANTHROPIC_API_KEY") or ""
AI_MODEL = os.getenv("MEDIBRIDGE_MODEL") or "claude-opus-5-6"
COOKIE_SECURE = os.getenv("COOKIE_SECURE") == "1"
MAX_UPLOAD = 10 * 1024 * 1024
WEB_DIST = API_DIR.parent / "web" / "dist"
# The Android app is served from these addresses, so the browser inside it may call the server.
APP_ORIGINS = [o.strip() for o in (os.getenv("MEDIBRIDGE_APP_ORIGINS")
               or "https://localhost,capacitor://localhost,http://localhost").split(",") if o.strip()]
