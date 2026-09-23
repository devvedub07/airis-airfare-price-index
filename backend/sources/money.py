"""Small parsing helpers shared by the collectors."""

from __future__ import annotations

import re
from typing import Optional

_MONEY = re.compile(r"[\d,]+")


def parse_money(text: str) -> Optional[float]:
    """'₹ 5,499' -> 5499.0. Returns None on anything unparseable, which the
    cleaning stage then records as a rejected observation."""
    if not text:
        return None
    m = _MONEY.search(text.replace("\u20b9", "").strip())
    if not m:
        return None
    try:
        return float(m.group().replace(",", ""))
    except ValueError:
        return None
