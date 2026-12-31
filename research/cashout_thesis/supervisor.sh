#!/bin/bash
# GB-218 shadow cash-out supervisor (shadow only; never sells)
cd /workspace/master-betting
echo $$ > research/cashout_thesis/supervisor.pid
while true; do
  nice -n 10 python3 -u research/cashout_thesis/shadow_daemon.py --loop --interval 90 >> research/cashout_thesis/daemon.log 2>&1
  sleep 30
done
