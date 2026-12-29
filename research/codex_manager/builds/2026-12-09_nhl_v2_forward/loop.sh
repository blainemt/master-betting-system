#!/usr/bin/env bash
set -u
cd "$(dirname "$0")" || exit 1
exec 9>forward_loop.lock
flock -n 9 || { printf '%s another loop holds the lock\n' "$(date -u -Is)"; exit 1; }
printf '%s\n' "$$" > forward_loop.pid
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
while :; do
  free_kb=$(df -Pk / | awk 'NR==2 {print $4}')
  if [ "$free_kb" -lt 3145728 ]; then
    printf '\nDisk guard: forward loop stopped at %s because / fell below 3 GiB free.\n' "$(date -u -Is)" >> REPORT.md
    exit 1
  fi
  if [ -f forward_loop.log ] && [ "$(wc -c < forward_loop.log)" -ge 10485760 ]; then
    printf '%s log limit reached; loop stopping\n' "$(date -u -Is)"
    exit 1
  fi
  today=$(TZ=America/Los_Angeles date +%F)
  if [ ! -e "predictions_${today}.jsonl" ]; then
    printf '%s attempting %s\n' "$(date -u -Is)" "$today"
    python3 runner.py || printf '%s attempt failed; will retry\n' "$(date -u -Is)"
  fi
  sleep 900
done
