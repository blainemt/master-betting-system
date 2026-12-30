#!/usr/bin/env bash
# GB-200 backup for the 4:30 AM PT ladder: make sure Dec 30 NBA/NHL prop forecasts are fresh.
# 03:30 PT: if ensure_forecasts --loop is dead, refresh now. If alive, let its 03:45 slot run.
# 04:05 PT: if either sport is still stale (>2h) or the loop is dead, run ensure_forecasts --run.
# 04:20 PT: final check, same rule. Logs to research/bulletproof/forecast_backup_0430.log
cd /workspace/master-betting
LOG=research/bulletproof/forecast_backup_0430.log
DAY=2026-12-30
wait_until() { target=$(date -d "$1" +%s); now=$(date +%s); [ $target -gt $now ] && sleep $((target-now)); }
echo "$(date '+%F %T %Z') backup armed pid $$" >> $LOG
wait_until "2026-12-30 03:30"
if ! pgrep -f "ensure_forecasts.py --loop" >/dev/null; then
  echo "$(date '+%F %T %Z') loop dead at 03:30; refreshing" >> $LOG
  timeout 40m python3 research/live_snipe/ensure_forecasts.py --date $DAY --run >> $LOG 2>&1
else
  echo "$(date '+%F %T %Z') loop alive at 03:30; waiting for 03:45 slot" >> $LOG
fi
for T in 04:05 04:20; do
  wait_until "2026-12-30 $T"
  if ! python3 research/live_snipe/ensure_forecasts.py --date $DAY >/dev/null 2>&1; then
    echo "$(date '+%F %T %Z') stale at $T; refreshing" >> $LOG
    timeout 35m python3 research/live_snipe/ensure_forecasts.py --date $DAY --run >> $LOG 2>&1
  else
    echo "$(date '+%F %T %Z') fresh at $T" >> $LOG
  fi
  python3 research/live_snipe/ensure_forecasts.py --date $DAY >> $LOG 2>&1
  ls -la --time-style=+%F_%T research/ncaab/capture/forecasts/ | tail -2 >> $LOG
done
echo "$(date '+%F %T %Z') backup done" >> $LOG
