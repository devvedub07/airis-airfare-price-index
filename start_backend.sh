#!/usr/bin/env bash
# Starts the airis backend. Run from the airfare-index/ directory.
set -e
cd "$(dirname "$0")"

if [ ! -f "data/airis.db" ]; then
  echo "No database found — seeding synthetic history (~60-90s)..."
  python3 -m backend.seed
fi

echo "Starting API on http://127.0.0.1:8833 ..."
python3 -m uvicorn backend.main:app --host 127.0.0.1 --port 8833
