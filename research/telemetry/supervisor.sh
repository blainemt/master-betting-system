#!/usr/bin/env bash
set -u
cd /workspace/master-betting || exit 1
D=research/telemetry
mkdir -p "$D"
exec 9>"$D/supervisor.lock"
flock -n 9 || exit 0
echo $$ > "$D/supervisor.pid"
while true; do
  nice -n 15 python3 -u research/telemetry/refresh_hourly.py --loop --interval 3600 >> "$D/supervisor.log" 2>&1 9>&-
  echo "$(date '+%F %T %Z') telemetry refresh_hourly exited rc=$?; restarting in 30s" >> "$D/supervisor.log"
  sleep 30
done
