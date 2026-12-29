#!/usr/bin/env bash
# Supervisor for the CBB/NCAAB zero-Grok Python loop. Restarts it if it dies. Single instance via flock.
# Start: setsid nohup bash research/ncaab/pyloop/supervisor.sh >/dev/null 2>&1 &
cd /workspace/master-betting || exit 1
D=research/ncaab/pyloop
exec 7>"$D/supervisor.lock"
flock -n 7 || exit 0
echo $$ > "$D/supervisor.pid"
while true; do
  python3 -u research/ncaab/cbb_shadow_and_grade_loop.py --loop >> "$D/loop.out" 2>&1 7>&-
  echo "$(date '+%F %T %Z') loop exited rc=$?; restarting in 60s" >> "$D/loop.log"
  sleep 60
done
