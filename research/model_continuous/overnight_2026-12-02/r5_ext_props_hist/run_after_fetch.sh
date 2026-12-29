#!/bin/bash
# waits for the R5 fetch to finish (or 06:30 PT cut-off), then scores once per PREREG. Output: out/, score.log
cd "$(dirname "$0")"
while pgrep -f "python3 fetch_candles.py" >/dev/null && [ "$(date +%H%M)" -lt 0630 ]; do sleep 30; done
pkill -f "python3 fetch_candles.py" 2>/dev/null
python3 score.py > score.log 2>&1; echo "SCORED $(date)" >> score.log
