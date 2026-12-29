#!/usr/bin/env bash
# Paper-only 30-min scheduler for capture_asks.py --once. Not a protected process.
cd /workspace/master-betting
while true; do
  /usr/bin/timeout 15m python3 research/ncaab/capture/capture_asks.py --once >> research/ncaab/capture/loop.out 2>&1
  sleep 1800
done

