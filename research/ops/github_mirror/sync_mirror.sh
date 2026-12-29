#!/usr/bin/env bash
# Daily sanitized sync of /workspace/master-betting to the GitHub mirror.
# 1. Re-exports code, docs, ledgers and small data (export_lean.py excludes secrets,
#    .env files, bank records, databases and the protected game_model.py / picks.py).
# 2. Refreshes db_snapshots/betting_clean.db.zst from the latest clean-DB build.
# 3. Runs the personal-data scrub (scrub_mirror.py) and a personal-data grep.
# 4. Runs gitleaks. Pushes a normal commit to main only if every check is clean.
# Never force-pushes. Never pushes protected originals or secrets.
# Usage: sync_mirror.sh        (cron: 0 2 * * * America/Los_Angeles)
set -u
ROOT=/workspace/master-betting
OPS=$ROOT/research/ops/github_mirror
BASE=/home/box/master-betting-mirror
REPO=$BASE/repo
LOG=$BASE/sync.log
LOCK=$BASE/sync.lock
GITLEAKS=$BASE/bin/gitleaks
CFG=$OPS/gitleaks.toml
CLEAN_SRC=/var/tmp/clean_db/betting_clean.db
export TZ=America/Los_Angeles

mkdir -p "$BASE"
exec 9>"$LOCK"
if ! flock -n 9; then
  echo "$(date '+%F %T %Z') another sync holds the lock; exiting" >> "$LOG"
  exit 0
fi
log() { echo "$(date '+%F %T %Z') $*" >> "$LOG"; }

cd "$REPO" || exit 1
log "sync start"
git fetch -q origin main && git checkout -q main && git merge -q --ff-only origin/main || { log "cannot fast-forward to origin/main; aborting"; exit 1; }

# Keep mirror-only files that the export would otherwise delete.
KEEPDIR=$(mktemp -d /var/tmp/gb183/keep.XXXXXX)
for k in README.md .devcontainer; do
  [ -e "$REPO/$k" ] && cp -a "$REPO/$k" "$KEEPDIR/"
done

nice -n 19 ionice -c3 python3 "$OPS/export_lean.py" >> "$LOG" 2>&1 || { log "export failed"; exit 1; }

for k in README.md .devcontainer; do
  if [ -e "$KEEPDIR/$k" ]; then
    rm -rf "$REPO/$k"
    cp -a "$KEEPDIR/$k" "$REPO/$k"
  fi
done
rm -rf "$KEEPDIR"
cp -f /workspace/system_architecture_overview.md "$REPO/ARCHITECTURE.md" 2>/dev/null || true
cp -f "$ROOT/DATA_MODEL.md" "$REPO/DATA_MODEL.md" 2>/dev/null || true

# Hard exclusions, in case the export rules ever change.
find "$REPO" -path "$REPO/.git" -prune -o \( -name '.env' -o -name '.env.*' -o -name 'game_model.py' -o -name 'picks.py' -o -name '*.pem' -o -name '*.key' \) -type f -print -delete >> "$LOG" 2>&1
find "$REPO" -path "$REPO/.git" -prune -o \( -name '*.db' -o -name '*.sqlite' -o -name '*.sqlite3' \) -type f -print -delete >> "$LOG" 2>&1

# Refresh the clean DB snapshot from the latest daily build (read-only copy, then scan).
if [ -f "$CLEAN_SRC" ]; then
  TMPD=$(mktemp -d /var/tmp/gb183/clean.XXXXXX)
  python3 - "$CLEAN_SRC" "$TMPD/betting_clean.db" <<'PY' >> "$LOG" 2>&1
import sqlite3, sys
s = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
s.execute("PRAGMA query_only=ON")
d = sqlite3.connect(sys.argv[2])
s.backup(d)
d.close(); s.close()
PY
  if [ -f "$TMPD/betting_clean.db" ] && ! grep -a -q -i -E 'blaine''mtanner|8a38''929e-c66c|9951''6d7e' "$TMPD/betting_clean.db"; then
    nice -n 19 zstd -3 -q -f -T2 "$TMPD/betting_clean.db" -o "$REPO/db_snapshots/betting_clean.db.zst" && log "clean DB snapshot refreshed"
  else
    log "clean DB copy missing or failed personal-data scan; keeping previous snapshot"
  fi
  rm -rf "$TMPD"
fi

# Personal-data scrub, then verify.
nice -n 19 python3 "$OPS/scrub_mirror.py" "$REPO" >> "$LOG" 2>&1 || { log "scrub failed; aborting push"; exit 1; }
for p in "blaine""mtanner" "8a38""929e-c66c" "9951""6d7e"; do
  if git -C "$REPO" grep -I -i -q "$p" -- . ':!*.zst'; then
    log "personal data pattern still present after scrub; aborting push"
    exit 1
  fi
done

# Secret scan.
REPORT=$BASE/gitleaks_sync.json
rm -f "$REPORT"
nice -n 19 ionice -c3 "$GITLEAKS" dir "$REPO" --no-banner --redact -c "$CFG" --report-format json --report-path "$REPORT" >> "$LOG" 2>&1
N=$(python3 -c "import json,sys; print(len(json.load(open(sys.argv[1]))))" "$REPORT" 2>/dev/null || echo error)
if [ "$N" != "0" ]; then
  log "gitleaks findings: $N; aborting push"
  exit 1
fi
log "scans clean"

git add -A
if git diff --cached --quiet; then
  log "no changes"
  exit 0
fi
git -c user.name=blainemt -c user.email=48420644+blainemt@users.noreply.github.com commit -q -m "Daily mirror sync $(date '+%F %H:%M %Z')" || { log "commit failed"; exit 1; }
if git push -q origin main >> "$LOG" 2>&1; then
  log "pushed $(git rev-parse --short HEAD)"
else
  log "push failed"
  exit 1
fi
