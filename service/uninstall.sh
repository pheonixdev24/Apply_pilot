#!/bin/bash
set -euo pipefail
PLIST="$HOME/Library/LaunchAgents/com.applypilot.personal.plist"
launchctl bootout "gui/$(id -u)" "$PLIST" >/dev/null 2>&1 || true
rm -f "$PLIST"
echo "ApplyPilot personal service stopped and removed. Project data was kept."
