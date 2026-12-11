"""Runtime configuration. Every value can be overridden with an environment variable."""
import os
import secrets
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("FIM_DATA_DIR", PROJECT_ROOT / "data")).resolve()
# Only folders inside these roots may be monitored (separate several with ';' on Windows, ':' elsewhere).
WATCH_ROOTS = [
    Path(p).resolve()
    for p in os.getenv("FIM_WATCH_ROOTS", str(PROJECT_ROOT / "watched")).split(os.pathsep)
    if p
]
MAX_UPLOAD_BYTES = int(os.getenv("FIM_MAX_UPLOAD_MB", "25")) * 1024 * 1024
MAX_SNAPSHOT_BYTES = 1024 * 1024  # folder files up to this size are copied so changes can be diffed
MAX_FILES_PER_FOLDER = 5000
WEBHOOK_URL = os.getenv("FIM_WEBHOOK_URL", "")

VAULT_DIR = DATA_DIR / "vault"          # current copy of uploaded files
BASELINE_DIR = DATA_DIR / "baselines"   # trusted copy, used for diffs
DB_PATH = DATA_DIR / "fim.db"


def ensure_dirs() -> None:
    for d in (DATA_DIR, VAULT_DIR, BASELINE_DIR):
        d.mkdir(parents=True, exist_ok=True)


def jwt_secret() -> str:
    """Use FIM_SECRET if set, otherwise generate one on first run and keep it in the data folder."""
    if os.getenv("FIM_SECRET"):
        return os.environ["FIM_SECRET"]
    ensure_dirs()
    path = DATA_DIR / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        os.chmod(path, 0o600)
    return path.read_text().strip()
