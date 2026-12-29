#!/usr/bin/env bash
# Lightweight 24/7 loop for hidden_sharp_crawler.py (zero Grok, read-only research).
# Usage: nohup bash run_hidden_sharp_loop.sh >/dev/null 2>&1 &
# Stop: kill "$(cat hidden_sharp_loop.pid)"
set -u
cd "$(dirname "$0")"
PIDFILE=hidden_sharp_loop.pid
OUT=hidden_sharp_loop.out
INTERVAL="${HIDDEN_SHARP_INTERVAL_SEC:-1800}"
MAX_JOBS="${HIDDEN_SHARP_MAX_JOBS:-16}"
MAX_FUPS="${HIDDEN_SHARP_MAX_FOLLOWUPS:-2}"

echo $$ > "$PIDFILE"
trap 'rm -f "$PIDFILE"; exit 0' TERM INT

while true; do
  nice -n 19 python3 hidden_sharp_crawler.py --once \
    --max-jobs "$MAX_JOBS" --max-followups "$MAX_FUPS" >> "$OUT" 2>&1
  sleep "$INTERVAL" &
  wait $!
done
