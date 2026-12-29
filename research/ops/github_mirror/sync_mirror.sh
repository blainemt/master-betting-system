#!/usr/bin/env bash
# Daily sanitized sync of /workspace/master-betting to the private GitHub mirror.
# Code, docs, ledgers, and small data sync every run. DB snapshots refresh on Sundays
# (weekly) or when SYNC_DBS=1. Never pushes if the secret scan finds anything.
# Usage: sync_mirror.sh [--loop]
set -u
ROOT=/workspace/master-betting
OPS=$ROOT/research/ops/github_mirror
BASE=/home/box/master-betting-mirror
REPO=$BASE/repo
SNAP=$BASE/db_snapshots
LOG=$BASE/sync.log
LOCK=$BASE/sync.lock
GITLEAKS=$BASE/bin/gitleaks
CFG=$OPS/gitleaks.toml
REMOTE=https://github.com/blainemt/master-betting-system.git
export TZ=America/Los_Angeles

mkdir -p "$BASE" "$SNAP"
exec 9>"$LOCK"
if ! flock -n 9; then
  echo "$(date '+%F %T %Z') another sync holds the lock; exiting" >> "$LOG"
  exit 0
fi

log() { echo "$(date '+%F %T %Z') $*" >> "$LOG"; }

mem_ok() {
  awk '/MemAvailable:/ { exit !($2 >= 3*1024*1024) }' /proc/meminfo
}

scan() {
  local report=$BASE/gitleaks_sync.json
  rm -f "$report"
  if [ ! -x "$GITLEAKS" ]; then
    log "gitleaks missing at $GITLEAKS; aborting push"
    return 1
  fi
  nice -n 19 ionice -c3 "$GITLEAKS" dir "$REPO" --no-banner --redact -c "$CFG" \
    --report-format json --report-path "$report" >> "$LOG" 2>&1
  local n
  n=$(python3 -c "import json,sys; print(len(json.load(open(sys.argv[1]))))" "$report" 2>/dev/null || echo error)
  if [ "$n" != "0" ]; then
    log "secret scan findings: $n; aborting push"
    return 1
  fi
  log "secret scan clean"
  return 0
}

sync_once() {
  log "sync start"
  cd "$ROOT" || return 1
  nice -n 19 ionice -c3 python3 "$OPS/export_lean.py" >> "$LOG" 2>&1 || { log "export failed"; return 1; }

  # Keep generated mirror docs. export_lean.py preserves README.md, DATA.md, ARCHITECTURE.md, DATA_MODEL.md.
  cp -f /workspace/system_architecture_overview.md "$REPO/ARCHITECTURE.md" 2>/dev/null || true
  cp -f "$ROOT/DATA_MODEL.md" "$REPO/DATA_MODEL.md" 2>/dev/null || true
  if [ -f "$ROOT/README.md" ] && [ ! -f "$REPO/README_APP.md" ]; then
    cp -f "$ROOT/README.md" "$REPO/README_APP.md"
  fi
  # The export copies the source README.md over the mirror README. Restore the mirror README if that happened.
  if [ -f "$OPS/MIRROR_README.md" ]; then
    if ! cmp -s "$OPS/MIRROR_README.md" "$REPO/README.md"; then
      if [ -f "$REPO/README.md" ] && ! grep -q "private mirror" "$REPO/README.md"; then
        cp -f "$REPO/README.md" "$REPO/README_APP.md"
      fi
      cp -f "$OPS/MIRROR_README.md" "$REPO/README.md"
    fi
  fi

  local dow
  dow=$(date +%u)   # 7 = Sunday
  if [ "${SYNC_DBS:-0}" = "1" ] || [ "$dow" = "7" ]; then
    if pgrep -f "github_mirror/snapshot_dbs.py" >/dev/null 2>&1; then
      log "snapshot already running; skipping DB refresh"
    else
      log "weekly DB snapshot refresh start"
      mkdir -p "$SNAP"
      # Priority order. Each DB is snapshotted read-only, one at a time.
      nice -n 19 ionice -c3 python3 "$OPS/snapshot_dbs.py" \
        data/odds_hist.db data/pm.db data/master.db data/snapshots.db \
        data/game_lines.db research/offfeed_edges/data/offfeed.db data/edge_watch/news_watch.db \
        data/live_snipe/shadow/wave16.sqlite3 research/line_movement/clv/cache/ladder.sqlite \
        data/live_snipe/shadow/ledger.sqlite3 data/dabble_board.db data/nhl_goalie_pretip.sqlite3 \
        data/lineups.db data/predictions/p0_ledger.db data/x_news.db >> "$LOG" 2>&1
      if [ -f "$OPS/stage_lfs.py" ]; then
        nice -n 19 ionice -c3 python3 "$OPS/stage_lfs.py" >> "$LOG" 2>&1 || log "staging LFS snapshots failed"
      fi
    fi
  fi

  cd "$REPO" || return 1
  if [ ! -d .git ]; then
    git init -q -b main
    git lfs install --local >/dev/null
  fi
  git remote get-url origin >/dev/null 2>&1 || git remote add origin "$REMOTE"
  git config user.name "blainemt"
  git config user.email "48420644+blainemt@users.noreply.github.com"

  if ! scan; then
    return 1
  fi

  git add -A
  if git diff --cached --quiet; then
    log "no changes"
    return 0
  fi
  git commit -q -m "Daily mirror sync $(date '+%F %H:%M %Z')" || { log "commit failed"; return 1; }
  if git push -q origin main >> "$LOG" 2>&1; then
    log "pushed $(git rev-parse --short HEAD)"
  else
    log "push failed"
    return 1
  fi
}

if [ "${1:-}" = "--loop" ]; then
  echo $$ > "$BASE/sync_loop.pid"
  log "sync loop started"
  while true; do
    now=$(date +%s)
    target=$(date -d "today 02:00" +%s)
    if [ "$now" -ge "$target" ]; then
      target=$(date -d "tomorrow 02:00" +%s)
    fi
    sleep $(( target - now ))
    # Skip if today's sync already succeeded.
    if grep -q "$(date '+%F').*pushed\|$(date '+%F').*no changes" "$LOG" 2>/dev/null; then
      log "already synced today"
      continue
    fi
    sync_once || log "sync failed"
    date '+%F %T %Z' > "$BASE/sync_loop.heartbeat"
  done
else
  sync_once
fi
