#!/usr/bin/env bash
# Codex Manager, 2026-12-03 12:15 AM PT. Keeps the two Dec 3 paper-only forward loggers alive through the Dec 3 slate.
# Checks every 5 min; restarts a logger only if its pid file points at a dead process. Paper only; never touches
# forever2/watchdogs/recorder/stall_watchdog/ops watchdog/:8787. Stops itself after Dec 4 12:00 PT.
cd /workspace/master-betting || exit 1
L=research/codex_buckwild_2026-11-17/lanes
LOG=research/codex_manager/logs/forward_logger_keepalive.log
END=$(date -d '2026-12-04 12:00' +%s)
check() { # pidfile script
  local pf=$1 sc=$2 p
  p=$(cat "$pf" 2>/dev/null)
  if [ -n "$p" ] && kill -0 "$p" 2>/dev/null && tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null | grep -q "$sc"; then return; fi
  setsid nohup nice -n 10 ionice -c3 python3 "$sc" >> "$(dirname "$sc")/keepalive_restart.out" 2>&1 < /dev/null &
  echo $! > "$pf"
  echo "$(date '+%F %T %Z') restarted $sc pid=$! (old=$p)" >> "$LOG"
}
while [ "$(date +%s)" -lt "$END" ]; do
  check $L/alt_line_coeffs/round_2/collector.pid $L/alt_line_coeffs/round_2/forward_logger.py
  check $L/quant_equations/round_1/forward_logger.pid $L/quant_equations/round_1/forward_logger.py
  sleep 300
done
echo "$(date '+%F %T %Z') keepalive window ended" >> "$LOG"
