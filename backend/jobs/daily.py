"""Polite daily cell: one route × one source. Logs health even at 0 quotes."""

from __future__ import annotations

import json
import sys

from .collect import run_live_sample


def main() -> int:
    result = run_live_sample()
    print(json.dumps(result, default=str))
    return 0 if result.get("health") in ("AVAILABLE", "OK") or result.get("quotes", 0) else 0


if __name__ == "__main__":
    sys.exit(main())
