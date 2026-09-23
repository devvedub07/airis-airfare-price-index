"""Did the page actually search for the date we asked for?

A booking widget that is left on its default date answers a different
question from the one the sampling design asked. Filing those fares under
"T+7" would quietly mix booking windows (the very thing the index is built to
avoid), so a quote is indexable only when the requested departure date can be
found in the page, its URL, or its structured payload.

This is a guard, not a date-picker: it stops a wrong-window quote from being
indexed. Selecting the date is still the collector's job.
"""

from __future__ import annotations

import re
from datetime import date

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct",
           "Nov", "Dec"]
_FULL = ["January", "February", "March", "April", "May", "June", "July", "August",
         "September", "October", "November", "December"]


def date_variants(d: date) -> list[str]:
    """Spellings a booking page is likely to use for one date."""
    mon, full = _MONTHS[d.month - 1], _FULL[d.month - 1]
    day = str(d.day)
    dd = f"{d.day:02d}"
    return [
        d.isoformat(),                                   # 2026-10-07
        f"{dd}-{d.month:02d}-{d.year}",                  # 07-10-2026
        f"{dd}/{d.month:02d}/{d.year}",                  # 07/10/2026
        f"{d.year}{d.month:02d}{dd}",                    # 20261007
    ] + [f"{a} {m}" for a in (day, dd) for m in (mon, full)] + \
        [f"{m} {a}" for a in (day, dd) for m in (mon, full)]


def date_in_text(text: str, url: str, departure: date) -> bool:
    blob = f"{url or ''} {text or ''}"
    for v in date_variants(departure):
        if re.search(rf"(?<![\d]){re.escape(v)}(?![\d])", blob, re.I):
            return True
    return False
