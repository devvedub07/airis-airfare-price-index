"""Timezone-safe UTC clock. Replaces the deprecated utcnow().

Stored as naive UTC so existing SQLite columns and comparisons keep working.
"""

from __future__ import annotations

from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)
