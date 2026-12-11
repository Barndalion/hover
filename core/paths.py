from pathlib import Path
import os

APP_DATA = Path(os.environ["LOCALAPPDATA"]) / "Hover"

PREVIEW_DIR = APP_DATA / "previews"
DATABASE_DIR = APP_DATA / "database"
CONFIG_DIR = APP_DATA / "config"

PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_DIR.mkdir(parents=True, exist_ok=True)