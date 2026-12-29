#!/usr/bin/env bash
# Lightweight 24/7 launcher for alpha_info_scanner.py (zero Grok tokens, stdlib-only).
#
# - Single instance: PID file here + fcntl flock inside the scanner.
# - Low priority (nice -n 19), bounded per-cycle timeout, virtual-memory ceiling (~30 MB RSS in practice).
# - Sleeps ALPHA_SCAN_INTERVAL_SEC between cycles (default 1800 = 30 min).
#
# Usage:
#   nohup bash run_alpha_scanner_loop.sh >/dev/null 2>&1 &
#   tail -f alpha_scanner.log
# Stop:
#   kill "$(cat alpha_scanner_loop.pid)"
set -u

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PYTHON:-python3}"
LOG="$DIR/alpha_scanner.log"
PIDFILE="$DIR/alpha_scanner_loop.pid"
INTERVAL="${ALPHA_SCAN_INTERVAL_SEC:-1800}"
MAX_JOBS="${ALPHA_SCAN_MAX_JOBS:-12}"
MAX_FU="${ALPHA_SCAN_MAX_FOLLOWUPS:-2}"
CYCLE_TIMEOUT="${ALPHA_SCAN_CYCLE_TIMEOUT:-420}"

if [[ -f "$PIDFILE" ]] && kill -0 "$(cat "$PIDFILE" 2>/dev/null)" 2>/dev/null; then
  echo "alpha_scanner loop already running (pid $(cat "$PIDFILE"))"
  exit 0
fi

echo $$ > "$PIDFILE"
trap 'rm -f "$PIDFILE"; exit 0' TERM INT

while true; do
  (
    ulimit -v 1800000 2>/dev/null || true
    nice -n 19 timeout "$CYCLE_TIMEOUT" "$PY" "$DIR/alpha_info_scanner.py" --once \
      --max-jobs "$MAX_JOBS" --max-followups "$MAX_FU" >> "$LOG" 2>&1
  ) || true
  sleep "$INTERVAL" &
  wait $!
done
