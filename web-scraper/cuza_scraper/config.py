"""Environment and path defaults for the scraper."""

from __future__ import annotations

import os
from pathlib import Path

WEB_SCRAPER_DIR = Path(__file__).resolve().parent.parent
DEFAULT_WORKER_URL = "https://api.my-lab.ro"
DEFAULT_FILES_DIR = WEB_SCRAPER_DIR / "files"
DEFAULT_TEMP_DIR = WEB_SCRAPER_DIR / "temp"
DEFAULT_STATE_PATH = WEB_SCRAPER_DIR / "seen_urls.txt"
DEFAULT_CACHE_STATE_PATH = WEB_SCRAPER_DIR / ".cache" / "seen_urls.txt"


def get_worker_url() -> str:
    return os.environ.get("PUBLIC_WORKER_URL", DEFAULT_WORKER_URL)


def get_upload_password() -> str:
    return (
        os.environ.get("UPLOAD_PASSWORD")
        or os.environ.get("WORKER_UPLOAD_PASSWORD")
        or ""
    )


def load_local_env(env_path: Path) -> None:
    """Load KEY=VALUE pairs from a local .env file when variables are missing."""
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#") or "=" not in entry:
            continue

        key, value = entry.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
