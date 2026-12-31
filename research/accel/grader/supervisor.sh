#!/bin/bash
# GB-221 auto-grader supervisor: grades placed + pool legs from public Kalshi settlement every 10 min.
cd /workspace/master-betting || exit 1
D=research/accel/grader
exec 7>"$D/supervisor.lock"
flock -n 7 || exit 0
echo $$ > "$D/supervisor.pid"
(
  while true; do
    [ -f "$D/STOP" ] && break
    nice -n 10 timeout 600 python3 -u research/accel/ladder/shadow_more_legs.py >> research/accel/ladder/shadow/shadow.log 2>&1
    sleep 3600
  done
) 7>&- &
while true; do
  [ -f "$D/STOP" ] && break
  nice -n 10 python3 -u "$D/auto_grader.py" --loop --interval 600 >> "$D/grader.log" 2>&1 7>&-
  echo "$(date '+%F %T %Z') grader exited rc=$?; restarting in 60s" >> "$D/grader.log"
  sleep 60
done
