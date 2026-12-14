#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.applypilot.personal.plist"
mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/storage/logs"
sed "s|__PROJECT_ROOT__|$ROOT|g" "$ROOT/service/com.applypilot.personal.plist" > "$PLIST"
launchctl bootout "gui/$(id -u)" "$PLIST" >/dev/null 2>&1 || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
launchctl kickstart -k "gui/$(id -u)/com.applypilot.personal"
echo "ApplyPilot personal service installed. Open http://127.0.0.1:5174"
