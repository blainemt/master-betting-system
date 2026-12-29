#!/usr/bin/env bash
# Restartable launcher for the CFB daily collect loop. Safe to re-run.
# Does not touch forever2, its watchdog, the recorder, stall_watchdog, or :8787.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
mkdir -p data/logs
PIDFILE=data/logs/cfb_daily_collect.pid
if [[ -f $PIDFILE ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  echo "cfb daily collect already running pid=$(cat "$PIDFILE")"
  exit 0
fi
nohup bash research/cfb/daily_collect_loop.sh >>data/logs/cfb_daily_collect.nohup 2>&1 &
echo $! > "$PIDFILE"
echo "started cfb daily collect pid=$(cat "$PIDFILE")"
