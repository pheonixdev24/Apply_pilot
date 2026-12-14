#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${APPLYPILOT_PYTHON:-$ROOT/backend/.venv/bin/python}"
export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"

cd "$ROOT/backend"
"$PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port 8002 &
backend_pid=$!

cd "$ROOT/frontend"
VITE_API_TARGET=http://127.0.0.1:8002 /usr/local/bin/npm run dev -- --host 127.0.0.1 --port 5174 &
frontend_pid=$!

cleanup() {
  kill "$frontend_pid" "$backend_pid" 2>/dev/null || true
  wait "$frontend_pid" "$backend_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM
while kill -0 "$backend_pid" 2>/dev/null && kill -0 "$frontend_pid" 2>/dev/null; do
  sleep 2
done
