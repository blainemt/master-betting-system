#!/usr/bin/env bash
# Keep this parent in a managed command session; nohup children alone may be reaped.
set -u
cd /workspace/mb-pm
export MB_DATA_DIR=/workspace/master-betting/data
mkdir -p "$MB_DATA_DIR/raw/pm/logs"
nohup python3 scripts/pm/collect.py kalshi > "$MB_DATA_DIR/raw/pm/logs/kalshi.log" 2>&1 < /dev/null &
PM_KALSHI_PID=$!
nohup python3 scripts/pm/collect.py polymarket > "$MB_DATA_DIR/raw/pm/logs/polymarket.log" 2>&1 < /dev/null &
PM_POLY_PID=$!
wait "$PM_KALSHI_PID"
PM_KALSHI_EXIT=$?
wait "$PM_POLY_PID"
PM_POLY_EXIT=$?
python3 scripts/pm/coverage.py
printf 'Collector exit status: kalshi=%s polymarket=%s\n' "$PM_KALSHI_EXIT" "$PM_POLY_EXIT"
