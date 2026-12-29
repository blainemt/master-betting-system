#!/bin/bash
# Supervisor for the GB-175 paid-lane refill watchdog. Single instance via flock.
cd /workspace/master-betting/research/compute_lanes_gb175 || exit 1
exec 8>supervisor.lock
flock -n 8 || exit 0
echo $$ > supervisor.pid
while true; do
  nice -n 15 python3 -S -u lane_refill_watchdog.py >> watchdog.out 2>&1 8>&-
  echo "$(date '+%F %T %Z') watchdog exited rc=$?; restarting in 60s" >> watchdog.log
  sleep 60
done
