#!/usr/bin/env bash
# Supervised 24/7 wrapper for the read-only Kalshi listener (KMS-15).
# Usage:
#   bash scripts/kalshi_readonly_listener_supervisor.sh start    # background, idempotent
#   bash scripts/kalshi_readonly_listener_supervisor.sh stop
#   bash scripts/kalshi_readonly_listener_supervisor.sh restart
#   bash scripts/kalshi_readonly_listener_supervisor.sh status
#   bash scripts/kalshi_readonly_listener_supervisor.sh run      # foreground loop (used by start)
# Never uses the trading key; the listener itself refuses to start if asked to.
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/.."
RUN_DIR=data/logs/kalshi_readonly_listener
mkdir -p "$RUN_DIR"
SUP_PID="$RUN_DIR/supervisor.pid"
CHILD_PID="$RUN_DIR/listener.pid"

alive() { [ -n "${1:-}" ] && kill -0 "$1" 2>/dev/null; }

run_loop() {
  exec 9>"$RUN_DIR/supervisor.lock"
  flock -n 9 || { echo "supervisor already running"; exit 0; }
  echo $$ > "$SUP_PID"
  trap 'echo "$(date "+%F %T PT") supervisor stopping" >> "$RUN_DIR/supervisor.log"; [ -f "$CHILD_PID" ] && kill -TERM "$(cat "$CHILD_PID")" 2>/dev/null; rm -f "$SUP_PID"; exit 0' TERM INT
  backoff=5
  while true; do
    start=$(date +%s)
    # fd 9 closed in child so the lock is not inherited.
    MALLOC_ARENA_MAX=2 nice -n 10 python3 scripts/kalshi_readonly_listener.py 9>&- >> "$RUN_DIR/listener.out" 2>&1 &
    child=$!
    echo "$child" > "$CHILD_PID"
    wait "$child"
    rc=$?
    echo "$(date "+%F %T PT") listener exited rc=$rc" >> "$RUN_DIR/supervisor.log"
    if [ "$rc" -eq 3 ]; then
      echo "$(date "+%F %T PT") guard refused start; supervisor exiting" >> "$RUN_DIR/supervisor.log"
      rm -f "$SUP_PID"; exit 3
    fi
    if [ "$rc" -eq 75 ] && (( $(date +%s) - start > 60 )); then
      echo "$(date "+%F %T PT") listener requested RSS restart" >> "$RUN_DIR/supervisor.log"
      backoff=5
    elif (( $(date +%s) - start > 600 )); then backoff=5; else backoff=$(( backoff * 2 )); [ $backoff -gt 300 ] && backoff=300; fi
    sleep "$backoff" &
    wait $!
  done
}

case "${1:-status}" in
  run) run_loop ;;
  start)
    if [ -f "$SUP_PID" ] && alive "$(cat "$SUP_PID")"; then echo "already running supervisor pid $(cat "$SUP_PID")"; exit 0; fi
    setsid nohup bash "$0" run > /dev/null 2>&1 < /dev/null &
    sleep 2
    echo "started supervisor pid $(cat "$SUP_PID" 2>/dev/null || echo '?')" ;;
  stop)
    if [ -f "$SUP_PID" ] && alive "$(cat "$SUP_PID")"; then kill -TERM "$(cat "$SUP_PID")"; fi
    for i in $(seq 1 30); do
      if [ -f "$CHILD_PID" ] && alive "$(cat "$CHILD_PID")"; then sleep 1; else break; fi
    done
    if [ -f "$CHILD_PID" ] && alive "$(cat "$CHILD_PID")"; then kill -TERM "$(cat "$CHILD_PID")"; sleep 2; fi
    echo "stopped" ;;
  restart)
    bash "$0" stop
    for i in $(seq 1 10); do
      if { [ -f "$SUP_PID" ] && alive "$(cat "$SUP_PID")"; } || { [ -f "$CHILD_PID" ] && alive "$(cat "$CHILD_PID")"; }; then sleep 1; else break; fi
    done
    if [ -f "$CHILD_PID" ] && alive "$(cat "$CHILD_PID")"; then
      echo "listener still running; not starting a duplicate" >&2; exit 1
    fi
    sleep 1; bash "$0" start ;;
  status)
    if [ -f "$SUP_PID" ] && alive "$(cat "$SUP_PID")"; then echo "supervisor: running pid $(cat "$SUP_PID")"; else echo "supervisor: not running"; fi
    if [ -f "$CHILD_PID" ] && alive "$(cat "$CHILD_PID")"; then echo "listener: running pid $(cat "$CHILD_PID")"; else echo "listener: not running"; fi
    [ -f "$RUN_DIR/status.json" ] && cat "$RUN_DIR/status.json" ;;
  *) echo "usage: $0 start|stop|restart|status|run"; exit 2 ;;
esac
