#!/usr/bin/env bash
# Starts the airis frontend dev server. Run from the airfare-index/ directory.
set -e
cd "$(dirname "$0")/frontend"

if [ ! -d "node_modules" ]; then
  echo "Installing frontend dependencies..."
  npm install
fi

echo "Starting dashboard on http://127.0.0.1:5173 ..."
npm run dev
