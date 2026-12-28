"""Configuration from environment variables (optionally from a .env file)."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = Path(os.getenv("DATA_DIR") or BASE_DIR / "data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{DATA_DIR / 'constructed.db'}"

# DEMO_MODE=true keeps the demo account, demo players (PIN 1024 / 2048) and Instant Demo.
DEMO_MODE = os.getenv("DEMO_MODE", "true").strip().lower() in {"1", "true", "yes", "on"}
# false = nobody else can create author accounts (after you have made yours).
ALLOW_REGISTRATION = os.getenv("ALLOW_REGISTRATION", "true").strip().lower() in {"1", "true", "yes", "on"}
DEMO_EMAIL = "host@demo.io"
DEMO_PASSWORD = "demo1234"

# Address phones open (e.g. http://192.168.1.20:8000). Empty = auto-detect.
PUBLIC_BASE_URL = (os.getenv("PUBLIC_BASE_URL") or "").strip().rstrip("/")

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))


def _load_secret_key() -> str:
    """SECRET_KEY from the environment; otherwise one generated once and kept in data/."""
    env_key = os.getenv("SECRET_KEY", "").strip()
    if env_key:
        return env_key
    key_file = DATA_DIR / ".secret_key"
    try:
        with open(key_file, "x", encoding="utf-8") as handle:
            handle.write(secrets.token_urlsafe(48))
        key_file.chmod(0o600)
    except FileExistsError:
        pass
    return key_file.read_text(encoding="utf-8").strip()


SECRET_KEY = _load_secret_key()
