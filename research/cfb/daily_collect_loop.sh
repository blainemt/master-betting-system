#!/usr/bin/env bash
# Recurring CFB collect. Interval default 4 hours. Independent of the :8787 app,
# forever2, recorder, and stall_watchdog. Safe to start alongside those jobs.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
INTERVAL="${CFB_COLLECT_INTERVAL:-14400}"
LOG="data/logs/cfb_daily_collect.log"
LOCK="data/raw/cfb/daily_collect.lock"
mkdir -p data/logs data/raw/cfb
exec 9>"$LOCK"
flock -n 9 || { echo "another cfb daily collect is running" >&2; exit 0; }
echo "cfb daily collect loop start $(date) interval=${INTERVAL}s" | tee -a "$LOG"
while true; do
  echo "cfb daily collect pass $(date)" | tee -a "$LOG"
  /usr/bin/timeout 45m python3 -u research/cfb/daily_collect.py >>"$LOG" 2>&1 || echo "cfb daily collect pass failed $(date) exit=$?" | tee -a "$LOG"
  sleep "$INTERVAL"
done
