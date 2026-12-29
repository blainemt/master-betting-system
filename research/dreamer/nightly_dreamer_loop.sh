#!/usr/bin/env bash
# Lightweight zero-Grok nightly scheduler for the dreamer stack.
# Runs hypothesis_roi_ledger.py then nightly_dreamer.py once per night at
# 02:00 America/Los_Angeles (DREAMER_RUN_AT overrides, e.g. "02:00").
#
# Usage:
#   ./nightly_dreamer_loop.sh            # foreground loop (use nohup/systemd/cron to detach)
#   ./nightly_dreamer_loop.sh --once     # run both scripts once and exit
#   ./nightly_dreamer_loop.sh --dry-run  # pass --dry-run to both scripts (writes nothing)
#
# Logs: research/dreamer/logs/nightly_dreamer.log
set -uo pipefail

REPO="/workspace/master-betting"
DREAMER="$REPO/research/dreamer"
LOG_DIR="$DREAMER/logs"
LOG="$LOG_DIR/nightly_dreamer.log"
LOCK="$DREAMER/.nightly_dreamer_loop.lock"
RUN_AT="${DREAMER_RUN_AT:-02:00}"

MODE="loop"
DRY=""
for arg in "$@"; do
  case "$arg" in
    --once) MODE="once" ;;
    --dry-run) DRY="--dry-run" ;;
    *) echo "usage: $0 [--once] [--dry-run]" >&2; exit 2 ;;
  esac
done

mkdir -p "$LOG_DIR"

run_once() {
  local rc=0
  {
    echo "=== $(date --iso-8601=seconds) nightly dreamer run (PT $(TZ=America/Los_Angeles date '+%F %T')) ==="
    python3 "$DREAMER/hypothesis_roi_ledger.py" $DRY || { echo "ledger failed rc=$?"; rc=1; }
    python3 "$DREAMER/nightly_dreamer.py" $DRY || { echo "dreamer failed rc=$?"; rc=1; }
    echo "=== done rc=$rc ==="
  } >>"$LOG" 2>&1
  return $rc
}

exec 9>"$LOCK"
if ! flock -n 9; then
  echo "nightly dreamer loop already running"
  exit 0
fi

if [ "$MODE" = "once" ]; then
  run_once
  exit $?
fi

echo "nightly dreamer loop started (pid $$); next run at $RUN_AT America/Los_Angeles; log=$LOG"
while true; do
  now=$(date +%s)
  target=$(TZ=America/Los_Angeles date -d "today $RUN_AT" +%s)
  if [ "$target" -le "$now" ]; then
    target=$((target + 86400))
  fi
  sleep $((target - now))
  run_once || true
  sleep 60
done
