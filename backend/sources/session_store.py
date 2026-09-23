"""Persist Playwright storage_state per host. Cookies the site issued; not a login bypass."""

from __future__ import annotations

from pathlib import Path

from ..config import SESSION_DIR


def session_path(netloc: str) -> Path:
    safe = (netloc or "unknown").split(":")[0].replace(".", "_")
    return SESSION_DIR / f"{safe}.json"


def load_storage(netloc: str) -> str | None:
    path = session_path(netloc)
    if path.exists() and path.stat().st_size > 0:
        return str(path)
    return None


def save_storage(context, netloc: str) -> str:
    path = session_path(netloc)
    path.parent.mkdir(parents=True, exist_ok=True)
    context.storage_state(path=str(path))
    return str(path)
