#!/usr/bin/env bash
# Recurring CBB collect. Interval default 4 hours. Independent of the :8787 app,
# forever2, recorder, and stall_watchdog. Safe to start alongside those jobs.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
INTERVAL="${CBB_COLLECT_INTERVAL:-14400}"
LOG="data/logs/cbb_daily_collect.log"
LOCK="data/cbb/daily_collect.lock"
mkdir -p data/logs data/cbb
exec 9>"$LOCK"
flock -n 9 || { echo "another cbb daily collect is running" >&2; exit 0; }
echo "cbb daily collect loop start $(date) interval=${INTERVAL}s" | tee -a "$LOG"
while true; do
  echo "cbb daily collect pass $(date)" | tee -a "$LOG"
  /usr/bin/timeout 45m python3 -u research/cbb/daily_collect.py >>"$LOG" 2>&1 || echo "cbb daily collect pass failed $(date) exit=$?" | tee -a "$LOG"
  sleep "$INTERVAL"
done
