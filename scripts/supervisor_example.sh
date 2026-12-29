#!/usr/bin/env bash
# Opt-in foreground example; nothing installs or starts this automatically.
# Run from an external startup hook or terminal:
#   SCHEDULER=0 bash scripts/supervisor_example.sh 600
# Interval is seconds, limited to 5–15 minutes. Ctrl-C stops this supervisor;
# app/recorder/Kalshi children started by ensure_running retain their lifetimes.
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [ "${1:-}" = --dry-run ]; then
    exec bash scripts/ensure_running.sh --dry-run
fi
interval=${1:-600}
case "$interval" in
    ''|*[!0-9]*) echo 'Interval must be 300–900 seconds.' >&2; exit 2 ;;
esac
# Bound length before arithmetic (also avoids overflow and octal interpretation).
if [ "${#interval}" -ne 3 ] || [ "$interval" -lt 300 ] || [ "$interval" -gt 900 ]; then
    echo 'Interval must be 300–900 seconds.' >&2
    exit 2
fi
mkdir -p data/logs
# Separate lifetime lock for this example; never reuse ensure_running.lock here.
# FD 8 is closed in children so a launched worker cannot retain this lock.
exec 8>data/supervisor_example.lock
flock -n 8 || exit 0
# Disable the credit-using app scheduler unless the operator explicitly enables it.
export SCHEDULER=${SCHEDULER:-0}
while true; do
    # ensure_running serializes launch attempts and workers own lifetime locks.
    # A failed app check is logged; supervision continues at the normal interval.
    if bash scripts/ensure_running.sh 8>&- >>data/logs/supervisor.log 2>&1; then
        :
    else
        status=$?
        printf '%s ensure_running exit=%s\n' "$(date -u +%FT%TZ)" "$status" >>data/logs/supervisor.log
    fi
    sleep "$interval" 8>&-
done
