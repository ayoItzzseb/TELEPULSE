"""Application paths and environment configuration."""
import os
from pathlib import Path

APP_NAME = "TELEPULSE"

def data_dir() -> Path:
    override = os.environ.get("TELEPULSE_DATA_DIR")
    if override:
        path = Path(override).expanduser()
    elif os.name == "nt":
        path = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / APP_NAME
    else:
        path = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / APP_NAME.lower()
    path.mkdir(parents=True, exist_ok=True)
    return path
