#!/usr/bin/env bash
# Supervised 24/7 wrapper for the GB-209 news-latency SHADOW loop (never places bets).
# Same pattern as scripts/kalshi_readonly_listener_supervisor.sh.
# Usage: bash research/live_snipe/news_latency_shadow_supervisor.sh start|stop|restart|status|run
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
RUN_DIR=research/main_line_75/news_shadow
mkdir -p "$RUN_DIR"
SUP_PID="$RUN_DIR/supervisor.pid"
CHILD_PID="$RUN_DIR/loop.pid"
STOP="$RUN_DIR/STOP"

alive() { [ -n "${1:-}" ] && kill -0 "$1" 2>/dev/null; }

run_loop() {
  exec 9>"$RUN_DIR/supervisor.lock"
  flock -n 9 || { echo "supervisor already running"; exit 0; }
  echo $$ > "$SUP_PID"
  trap 'echo "$(date "+%F %T PT") supervisor stopping" >> "$RUN_DIR/supervisor.log"; [ -f "$CHILD_PID" ] && kill -TERM "$(cat "$CHILD_PID")" 2>/dev/null; rm -f "$SUP_PID"; exit 0' TERM INT
  backoff=5
  while true; do
    [ -f "$STOP" ] && { rm -f "$SUP_PID"; exit 0; }
    start=$(date +%s)
    nice -n 12 python3 -u research/live_snipe/news_latency_shadow.py --loop --interval 120 9>&- >> "$RUN_DIR/loop.out" 2>&1 &
    child=$!
    echo "$child" > "$CHILD_PID"
    wait "$child"
    rc=$?
    echo "$(date "+%F %T PT") shadow loop exited rc=$rc" >> "$RUN_DIR/supervisor.log"
    if (( $(date +%s) - start > 600 )); then backoff=5; else backoff=$(( backoff * 2 )); [ $backoff -gt 300 ] && backoff=300; fi
    sleep "$backoff" &
    wait $!
  done
}

case "${1:-status}" in
  run) run_loop ;;
  start)
    rm -f "$STOP"
    if [ -f "$SUP_PID" ] && alive "$(cat "$SUP_PID")"; then echo "already running supervisor pid $(cat "$SUP_PID")"; exit 0; fi
    setsid nohup bash "$0" run > /dev/null 2>&1 < /dev/null &
    sleep 3
    echo "started supervisor pid $(cat "$SUP_PID" 2>/dev/null || echo '?')" ;;
  stop)
    touch "$STOP"
    if [ -f "$SUP_PID" ] && alive "$(cat "$SUP_PID")"; then kill -TERM "$(cat "$SUP_PID")"; fi
    sleep 2
    if [ -f "$CHILD_PID" ] && alive "$(cat "$CHILD_PID")"; then kill -TERM "$(cat "$CHILD_PID")"; fi
    echo "stopped" ;;
  restart) bash "$0" stop; sleep 2; bash "$0" start ;;
  status)
    if [ -f "$SUP_PID" ] && alive "$(cat "$SUP_PID")"; then echo "supervisor: running pid $(cat "$SUP_PID")"; else echo "supervisor: not running"; fi
    if [ -f "$CHILD_PID" ] && alive "$(cat "$CHILD_PID")"; then echo "loop: running pid $(cat "$CHILD_PID") rss_kb=$(ps -o rss= -p "$(cat "$CHILD_PID")")"; else echo "loop: not running"; fi
    [ -f "$RUN_DIR/status.json" ] && cat "$RUN_DIR/status.json" ;;
  *) echo "usage: $0 start|stop|restart|status|run"; exit 2 ;;
esac
