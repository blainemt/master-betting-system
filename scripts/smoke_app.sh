#!/usr/bin/env bash
# GET primary UI routes on an already-running app; never start workers or refresh feeds.
set -uo pipefail
BASE=${1:-http://127.0.0.1:8788}
BASE=${BASE%/}
if [[ ! $BASE =~ ^https?://(127\.0\.0\.1|localhost|\[::1\])(:[0-9]+)?$ ]]; then
  echo 'Usage: scripts/smoke_app.sh [http://127.0.0.1:8788] (local origin only)' >&2
  exit 2
fi
command -v curl >/dev/null || { echo 'curl is required' >&2; exit 2; }
failed=0
printf '%-42s %-6s %s\n' 'Route' 'HTTP' 'Seconds'
for route in / /picks /top50 /alt50 '/alt50?sport=nfl' '/alt50?sport=nhl' '/top50?list=alt50' /gaps '/picks?tickets=1&book=Dabble&mode=hedge&size=12' /games /placeable '/top50?list=alt50&sport=nfl' '/top50?list=alt50&sport=nhl' /lab /unders /calibration /paper /bankroll /hc /outside /cappers /ledger /status; do
  if metrics=$(curl --silent --output /dev/null --connect-timeout 5 --max-time 60 \
      --write-out '%{http_code} %{time_total}' "$BASE$route" 2>/dev/null); then
    code=${metrics%% *}
  else
    code=${metrics%% *}
    failed=1
  fi
  printf '%-42s %-6s %s\n' "$route" "${code:-000}" "${metrics#* }"
  [[ $code == 200 ]] || failed=1
done
if (( failed )); then
  echo 'Smoke check failed: every route must return HTTP 200.' >&2
  exit 1
fi
echo 'Smoke check passed: all primary routes returned HTTP 200.'
