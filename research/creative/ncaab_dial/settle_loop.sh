#!/usr/bin/env bash
# Free 24/7 NCAAB settled-quote grading loop. No LLM. Restarts itself.
# Rebuilds the event map and settles last pre-tip quotes against final scores.
cd /workspace/master-betting || exit 1
D=research/creative/ncaab_dial
mkdir -p "$D"
exec 8>"$D/settle_loop.lock"
flock -n 8 || exit 0
echo $$ > "$D/settle_loop.pid"
while true; do
  if [ -f "$D/STOP_SETTLE" ]; then
    echo "$(date '+%F %T %Z') stopped by STOP_SETTLE" >> "$D/settle_loop.log"
    exit 0
  fi
  /usr/bin/timeout 20m python3 research/ncaab/capture/build_event_map.py >> "$D/settle_loop.log" 2>&1
  /usr/bin/timeout 25m python3 research/ncaab/capture/settle.py >> "$D/settle_loop.log" 2>&1
  echo "$(date '+%F %T %Z') settle pass rc=$?" >> "$D/settle_loop.log"
  sleep 3600
done
