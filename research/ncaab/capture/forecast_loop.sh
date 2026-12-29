#!/usr/bin/env bash
# Paper-only forecast custody scheduler: frozen model forecasts every 2 h. Not a protected process.
cd /workspace/master-betting
while true; do
  /usr/bin/timeout 20m nice python3 research/ncaab/capture/forecast_snapshot.py >> research/ncaab/capture/forecast_loop.out 2>&1
  sleep 7200
done
