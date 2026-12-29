#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
# Validate this Linux box before opening locks or starting workers.
# After pulling source changes, the operator must restart the app on :8787.
# This health watchdog leaves a healthy running process on its current code.
case "${1:-}" in
    ''|--dry-run) ;;
    *) echo 'Usage: ensure_running.sh [--dry-run]' >&2; exit 2 ;;
esac
for required in python3 flock nohup; do
    command -v "$required" >/dev/null 2>&1 || { echo "Missing dependency: $required" >&2; exit 3; }
done
if [ "${1:-}" = --dry-run ]; then
    echo "Offline preflight OK: $PWD; watchdog, recorder and Kalshi loop were not started."
    echo 'After pull: operator restart required for the app on :8787; a healthy process is not reloaded.'
    exit 0
fi
mkdir -p data/logs
# Serialize external launchers as well as the recorder's own lifetime lock.
exec 9>data/ensure_running.lock
flock -n 9 || exit 0
# The helper only signals a verified app.py, after consecutive HTTP failures.
app_status=0
python3 scripts/app_watchdog.py || app_status=$?
if [ "${RECORDER:-1}" != 0 ] && python3 - <<'PYLOCK'
import fcntl
from recorder.storage import path
p=path();p.parent.mkdir(parents=True,exist_ok=True)
with open(str(p)+'.lock','a') as lock:
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise SystemExit(1)
PYLOCK
then
    # The child itself takes <db>.lock without blocking: losing a race exits safely.
    nohup python3 -m recorder.run --loop >>data/logs/recorder.log 2>&1 9>&- </dev/null &
fi

# Persistent across slate boundaries; its own lifetime lock prevents duplicates.
if [ "${KALSHI_REFRESH_LOOP:-1}" != 0 ]; then
    nohup bash scripts/kalshi_refresh_loop.sh >>data/kalshi_refresh_loop.log 2>&1 9>&- </dev/null &
fi

# Report app recovery failure after independent worker launch checks.
# This separate watchdog only writes alerts. Its lifetime lock prevents duplicates.
nohup python3 research/ops/watchdog.py --loop >>data/logs/ops_watchdog.log 2>&1 9>&- </dev/null &
exit "$app_status"
