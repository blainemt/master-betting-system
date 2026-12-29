#!/usr/bin/env bash
# Lifetime lock is independent of recorder and per-refresh locks.
set -eu
cd "$(dirname "$0")/.."
mkdir -p data
exec 8>data/kalshi_refresh_loop.lock
flock -n 8 || exit 0
sleep "${KALSHI_INITIAL_DELAY:-0}"
next_full=0
while true; do
    if python3 - <<'PYGAMES'
from recorder.kalshi_refresh import today_games
raise SystemExit(0 if today_games() else 1)
PYGAMES
    then
        # One nested NHL points series covers candidate players/strikes together.
        # No paid feeds; shared recorder throttle and HTTP backoff still apply.
        python3 -m recorder.kalshi_refresh --candidate-points --budget 8 || true
        if (( SECONDS >= next_full )); then
            python3 -m recorder.kalshi_refresh --budget 60 || true
            SCHEDULER=0 python3 -m scripts.rebuild_freezes || true
            next_full=$((SECONDS + 900))
        fi
    fi
    sleep 120
done
