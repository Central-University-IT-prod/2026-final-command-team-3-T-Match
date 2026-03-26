from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = SRC_DIR / "static"
UPLOADS_DIR = STATIC_DIR / "uploads"
USER_PHOTOS_DIR = UPLOADS_DIR / "users"
