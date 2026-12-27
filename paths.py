import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent
RES = Path(getattr(sys, "_MEIPASS", ROOT))  # files packed inside the executable


def _data_dir() -> Path:
    if os.name != "nt":
        base = (Path.home() / "Library/Application Support" if sys.platform == "darwin"
                else Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"))
        return base / "WindBro"
    base = Path(os.environ.get("APPDATA", Path.home()))
    old, new = base / "PyAccess", base / "WindBro"
    if old.is_dir() and not new.exists():
        try:
            old.rename(new)  # keeps the saved sign-in and last location
        except OSError:
            return old  # in use; try again next start
    return new


APP_DIR = Path(os.environ.get("PYACCESS_DATA_DIR") or _data_dir())
APP_DIR.mkdir(parents=True, exist_ok=True)

APP_NAME = "WindBro"
ICON_PATH = RES / "favicon.ico"
LOGO_PATH = RES / "assets" / "logo.png"
ENGINE_NAME = "sing-box.exe" if os.name == "nt" else "sing-box"
_bundled = RES / "engine" / ENGINE_NAME
# packed with the app; otherwise (running from source) downloaded next to it
ENGINE_EXE = _bundled if _bundled.is_file() else ROOT / "engine" / ENGINE_NAME
CONFIG_PATH = APP_DIR / "config.json"
STOP_PATH = APP_DIR / "engine.stop"
LOG_DIR = APP_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)
APP_LOG = LOG_DIR / "log"
LOG_PATH = LOG_DIR / "engine.log"
DOMAIN_CACHE = APP_DIR / "api_domain.txt"
SECRETS_PATH = APP_DIR / "secrets.bin"
CACHE_DB = APP_DIR / "cache.db"
LAST_LOCATION = APP_DIR / "last_location.json"
VAULT_PATH = APP_DIR / "accounts.bin"      # saved accounts (encrypted on Windows)
SETTINGS_PATH = APP_DIR / "settings.json"  # warning level, theme, CLI folder (no secrets)
