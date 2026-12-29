#!/usr/bin/env bash
# Codex Manager, Dec 15 2026 ~9:20 PM PT: post-restore restart of paper-only forward loggers/collectors (idempotent).
# Never touches forever2/watchdogs/recorder/stall_watchdog/ops watchdog/:8787.
cd /workspace/master-betting || exit 1
LOG=research/codex_manager/logs/restore_restart_dec15.log; mkdir -p research/codex_manager/logs
alive() { local p; p=$(cat "$1" 2>/dev/null); [ -n "$p" ] && kill -0 "$p" 2>/dev/null && tr '\0' ' ' < /proc/$p/cmdline | grep -q "$2"; }
start() { # pidfile pattern logfile cmd...
  local pf=$1 pat=$2 lg=$3; shift 3
  if alive "$pf" "$pat"; then echo "alive $pat pid=$(cat $pf)"; return; fi
  setsid nohup nice -n 10 ionice -c3 "$@" >> "$lg" 2>&1 < /dev/null & echo $! > "$pf"
  echo "$(date '+%F %T %Z') started $pat pid=$!" | tee -a "$LOG"
}
B=research/codex_manager/builds
start $B/2026-12-03_asof_capture/collector.pid collector.py $B/2026-12-03_asof_capture/collector.log python3 $B/2026-12-03_asof_capture/collector.py
start $B/2026-12-04_overconf_fwd/capture.pid capture.py $B/2026-12-04_overconf_fwd/capture.log python3 $B/2026-12-04_overconf_fwd/capture.py --loop
start $B/2026-12-11_quant_eq_r2_capture/capture.pid capture.py $B/2026-12-11_quant_eq_r2_capture/capture.log python3 $B/2026-12-11_quant_eq_r2_capture/capture.py
start $B/2026-12-11_quant_eq_r2_capture/archiver.pid asof_archiver.py $B/2026-12-11_quant_eq_r2_capture/archiver.log python3 $B/2026-12-11_quant_eq_r2_capture/asof_archiver.py --loop
A=research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_2
start $A/collector.pid forward_logger.py $A/collector.log python3 $A/forward_logger.py
start research/codex_manager/matchup_forward/forward_logger.pid run_forever.sh research/codex_manager/matchup_forward/run_forever.out bash research/codex_manager/matchup_forward/run_forever.sh
bash research/live_game/capture/run.sh ensure
bash research/codex_manager/ensure_scheduler.sh
