#!/usr/bin/env bash
# Restartable launcher; the Python process holds an exclusive lock.
set -euo pipefail
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$D/logs"
if [[ -f "$D/logs/nba_injury_scheduler.pid" ]] && kill -0 "$(cat "$D/logs/nba_injury_scheduler.pid")" 2>/dev/null; then
  echo "nba_injury_scheduler already running pid=$(cat "$D/logs/nba_injury_scheduler.pid")"
  exit 0
fi
nohup python3 -u "$D/nba_injury_scheduler.py" >> "$D/logs/nba_injury_scheduler.nohup" 2>&1 &
echo "started nba_injury_scheduler pid=$!"
