"""Daily polite collection: today's rotating cells, every enabled source.

Exit codes (so a scheduler can tell them apart):
  0  quotes were collected, or every source was blocked by policy (expected)
  1  the job itself crashed
  3  no quotes and at least one source failed technically (parse / network /
     JS): something to look at
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from .collect import DEFAULT_BUDGET, FAILURE_HEALTH, run_collection


def _summary_md(res: dict) -> str:
    lines = [f"### airis daily collection {res['day']}",
             f"- cells planned: {len(res['planned_cells'])}",
             f"- observations appended: {res['appended']}", ""]
    for code, s in res["sources"].items():
        lines.append(f"- **{code}**: {s['quotes']} quotes, {s['verified']} date-verified, "
                     f"health {s['health']}")
    return "\n".join(lines)


def exit_code(res: dict) -> int:
    if res["appended"] > 0:
        return 0
    failed = any(h in FAILURE_HEALTH for s in res["sources"].values() for h in s["health"])
    return 3 if failed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET,
                    help="cells per source per day")
    ap.add_argument("--source", action="append", help="limit to these source codes")
    args = ap.parse_args(argv)
    try:
        res = run_collection(sources=args.source, budget=args.budget)
    except Exception as exc:
        print(f"collection crashed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(res, default=str))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(_summary_md(res) + "\n")
    return exit_code(res)


if __name__ == "__main__":
    sys.exit(main())
