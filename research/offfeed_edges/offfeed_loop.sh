#!/usr/bin/env bash
# offfeed_edges collector loop (Nov 25 2026). Separate from (never modifies) the recorder, run_loop.sh, forever2, lanes_supervisor, mass_search.
# Every ~5 min: Kalshi public ladders (+settlement), forecast wind (self-throttled ~hourly per game), W1 / S1 / N1 paper decisions,
# guarded Firecrawl daily pulls (fc_daily.py: NBA refs, NHL goalies, NFL practice reports).
# Paper only: no orders. Lock: /tmp/offfeed_loop.lock. Start: setsid nohup research/offfeed_edges/offfeed_loop.sh >/dev/null 2>&1 &
cd /workspace/master-betting/research/offfeed_edges || exit 1
exec 9>/tmp/offfeed_loop.lock; flock -n 9 || exit 0
echo $$ > offfeed_loop.pid
i=0
while true; do
  s=$(date +%s)
  timeout 300 nice -n 5 python3 kalshi_capture.py >> logs/loop.out 2>&1 9>&-
  timeout 120 nice -n 5 python3 n1_signals.py >> logs/loop.out 2>&1 9>&-
  timeout 120 nice -n 5 python3 s1_paper.py >> logs/loop.out 2>&1 9>&-
  if [ $((i % 6)) -eq 0 ]; then timeout 600 nice -n 5 python3 wind_capture.py >> logs/loop.out 2>&1 9>&-; fi
  timeout 300 nice -n 5 python3 fc_daily.py >> logs/loop.out 2>&1 9>&-
  timeout 120 nice -n 5 python3 w1_paper.py >> logs/loop.out 2>&1 9>&-
  if [ $((i % 66)) -eq 0 ]; then timeout 300 nice -n 5 python3 report_status.py >> logs/loop.out 2>&1 9>&-; fi
  echo "$(date '+%F %T %Z') loop $i done in $(( $(date +%s) - s ))s" >> logs/loop.out
  i=$((i+1)); sleep 300 9>&-
done
