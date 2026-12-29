#!/usr/bin/env bash
# Supervisor: restarts daily_grading_loop.py if it dies. Start: setsid nohup bash daily_grading_supervisor.sh >/dev/null 2>&1 &
cd /workspace/master-betting/research/ops/paused_routines_pyloops || exit 1
exec 7>daily_grading_supervisor.lock; flock -n 7 || exit 0
echo $$ > daily_grading_supervisor.pid
while true; do
  python3 -u daily_grading_loop.py 7>&-
  sleep 60
done
