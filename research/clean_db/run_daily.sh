#!/usr/bin/env bash
# Daily rebuild of the clean betting DB and the Sheet export. No cron and no paid compute needed.
# Registered with the fleet supervisor by research/ops/fleet_manifest.d/clean_db.json,
# which research/ops/start_all.sh brings back after a reboot.
# Usage: run_daily.sh            loop forever
#        run_daily.sh --once     rebuild now
set -u
HERE=/workspace/master-betting/research/clean_db
STATE=${CLEAN_DB_HOME:-/var/tmp/clean_db}
export TZ=America/Los_Angeles
AT=${CLEAN_DB_AT:-02:30}
mkdir -p "$STATE"
LOG=$STATE/daily.log
log() { echo "$(date '+%F %T %Z') $*" >> "$LOG"; }
low() { nice -n 19 ionice -c3 "$@"; }

rebuild() {
  [ "$(stat -c %s "$LOG" 2>/dev/null || echo 0)" -gt 5000000 ] && mv -f "$LOG" "$LOG.1"
  local waited=0
  # Respect the 3 GiB MemAvailable floor; the caller retries later.
  until awk '/MemAvailable:/ { exit !($2 >= 3*1024*1024) }' /proc/meminfo; do
    touch "$STATE/heartbeat"
    [ "$waited" -ge 1800 ] && { log "MemAvailable under 3 GiB; retrying later"; return 1; }
    sleep 60; waited=$((waited + 60))
  done
  log "rebuild start"
  ( while sleep 300; do touch "$STATE/heartbeat"; done ) &
  local beat=$!
  local rc=0
  CLEAN_DB_STRICT=1 low timeout 3h python3 "$HERE/build_clean_db.py" --out "$STATE/betting_clean.db" --wait-mem 900 >> "$LOG" 2>&1 || rc=1
  if [ "$rc" = 0 ]; then
    rm -rf "$STATE/sheets.next"
    if low timeout 20m python3 "$HERE/export_sheets.py" "$STATE/betting_clean.db" "$STATE/sheets.next" >> "$LOG" 2>&1; then
      rm -rf "$STATE/sheets.old"
      [ -d "$STATE/sheets" ] && mv "$STATE/sheets" "$STATE/sheets.old"
      mv "$STATE/sheets.next" "$STATE/sheets" && rm -rf "$STATE/sheets.old"
    else
      rc=1
    fi
  fi
  kill "$beat" 2>/dev/null
  grep -q "another build is running" <(tail -n 2 "$LOG") || rm -f "$STATE/betting_clean.db.building"
  log "rebuild finished rc=$rc"
  return $rc
}

if [ "${1:-}" = "--once" ]; then rebuild; exit $?; fi

exec 8>"$STATE/daily.lock"
flock -n 8 || exit 0
echo $$ > "$STATE/daily.pid"
log "loop started, daily at $AT PT"
next_try=0
while true; do
  touch "$STATE/heartbeat"
  now=$(date +%s)
  due=$(date -d "today $AT" +%s)
  [ "$now" -lt "$due" ] && due=$(date -d "yesterday $AT" +%s)
  last=$(stat -c %Y "$STATE/sheets/manifest.json" 2>/dev/null || echo 0)
  # Catches up after downtime or if /var/tmp was wiped.
  if { [ "$last" -lt "$due" ] || [ ! -s "$STATE/betting_clean.db" ]; } && [ "$now" -ge "$next_try" ]; then
    rebuild 8>&- || next_try=$(( $(date +%s) + 1800 ))
  fi
  sleep 300
done
