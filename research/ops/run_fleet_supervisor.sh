#!/usr/bin/env bash
# Tiny shell supervisor: keeps fleet_supervisor.py alive 24/7. Single instance via flock.
# Start: cd /workspace/master-betting && setsid nohup bash research/ops/run_fleet_supervisor.sh >/dev/null 2>&1 &
cd /workspace/master-betting || exit 1
D=research/ops/fleet_runtime
mkdir -p "$D"
exec 7>"$D/shell_supervisor.lock"
flock -n 7 || exit 0
echo $$ > "$D/shell_supervisor.pid"
while true; do
  nice -n 15 python3 -S -u research/ops/fleet_supervisor.py --loop >> "$D/loop.out" 2>&1 7>&-
  echo "$(date '+%F %T %Z') fleet_supervisor exited rc=$?; restarting in 30s" >> "$D/fleet_supervisor.log"
  sleep 30
done
