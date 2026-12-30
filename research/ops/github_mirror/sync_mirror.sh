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

mkdir -p "$BASE" /var/tmp/gb183
exec 9>"$LOCK"
if ! flock -n 9; then
  echo "$(date '+%F %T %Z') another sync holds the lock; exiting" >> "$LOG"
  exit 0
fi
log() { echo "$(date '+%F %T %Z') $*" >> "$LOG"; }

cd "$REPO" || exit 1
RESUME=0
case "${1:-}" in
  "") ;;
  --resume) RESUME=1 ;;
  *) echo "usage: sync_mirror.sh [--resume]" >&2; exit 2 ;;
esac
log "sync start ${1:-}"
if [ "$RESUME" = "0" ]; then
git fetch -q origin main && git checkout -q main && git merge -q --ff-only origin/main || { log "cannot fast-forward to origin/main; aborting"; exit 1; }

# Keep mirror-only files that the export would otherwise delete.
KEEPDIR=$(mktemp -d /var/tmp/gb183/keep.XXXXXX)
for k in README.md .devcontainer; do
  [ -e "$REPO/$k" ] && cp -a "$REPO/$k" "$KEEPDIR/"
done

nice -n 10 ionice -c2 -n7 python3 "$OPS/export_lean.py" >> "$LOG" 2>&1 || { log "export failed"; exit 1; }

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
find "$REPO" ! \( -path "$REPO/.git" -o -path "$REPO/.git/*" \) \( -name '.env' -o -name '.env.*' -o -name 'game_model.py' -o -name 'picks.py' -o -name '*.pem' -o -name '*.key' \) -type f -print -delete >> "$LOG" 2>&1
find "$REPO" ! \( -path "$REPO/.git" -o -path "$REPO/.git/*" \) \( -name '*.db' -o -name '*.sqlite' -o -name '*.sqlite3' -o -name 'master.db.*' -o -name 'snapshots.db.*' -o -name '*__master.db*' -o -name '*__snapshots.db*' \) -type f -print -delete >> "$LOG" 2>&1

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
    nice -n 10 zstd -3 -q -f -T2 "$TMPD/betting_clean.db" -o "$REPO/db_snapshots/betting_clean.db.zst" && log "clean DB snapshot refreshed"
  else
    log "clean DB copy missing or failed personal-data scan; keeping previous snapshot"
  fi
  rm -rf "$TMPD"
fi

fi

# Personal-data scrub, then verify.
nice -n 10 python3 "$OPS/scrub_mirror.py" "$REPO" >> "$LOG" 2>&1 || { log "scrub failed; aborting push"; exit 1; }
for p in "blaine""mtanner" "8a38""929e-c66c" "9951""6d7e"; do
  if git -C "$REPO" grep --untracked -I -i -q "$p" -- . ':!*.zst'; then
    log "personal data pattern still present after scrub; aborting push"
    exit 1
  else
    GREP_RC=$?
    if [ "$GREP_RC" != "1" ]; then log "personal data check failed; aborting push"; exit 1; fi
  fi
done

# Secret scan. Withhold flagged files from the mirror; scanner errors abort the push.
REPORT=$BASE/gitleaks_sync.json
rm -f "$REPORT"
GOMEMLIMIT=512MiB GOMAXPROCS=2 nice -n 10 ionice -c2 -n7 "$GITLEAKS" dir "$REPO" --no-banner --redact -c "$CFG" --exit-code 10 --report-format json --report-path "$REPORT" >> "$LOG" 2>&1
SCAN_RC=$?
N=$(python3 -c "import json,sys; x=json.load(open(sys.argv[1])); assert isinstance(x,list); print(len(x))" "$REPORT" 2>/dev/null || echo error)
if [ "$SCAN_RC" = "10" ] && [ "$N" != "error" ] && [ "$N" != "0" ]; then
  log "gitleaks findings: $N; withholding affected files"
  python3 "$OPS/quarantine_leaks.py" "$REPO" "$REPORT" >> "$LOG" 2>&1 || { log "quarantine failed; aborting push"; exit 1; }
elif [ "$SCAN_RC" != "0" ] || [ "$N" != "0" ]; then
  log "gitleaks scan failed (exit $SCAN_RC, findings $N); aborting push"
  exit 1
fi
log "scans clean"

git add -A || { log "git add failed; aborting push"; exit 1; }
python3 - "$REPO" >> "$LOG" 2>&1 <<'PY' || { log "forbidden file in mirror index; aborting push"; exit 1; }
import subprocess, sys, os
files=subprocess.check_output(["git","-C",sys.argv[1],"ls-files","-z"]).decode().split("\0")
bad=[]
for f in filter(None,files):
 n=os.path.basename(f).lower()
 if n in ("master.db","snapshots.db","pm.db","game_model.py","picks.py") or n.endswith((".db",".db-wal",".db-shm")):
  bad.append(f)
 elif ("master.db" in n or "snapshots.db" in n) and (".zst" in n or ".gz" in n or ".zip" in n):
  bad.append(f)
if bad:
 print("forbidden files:",len(bad),*bad[:20],sep="\n")
 sys.exit(1)
PY
if git diff --cached --quiet; then
  if git rev-parse --verify -q origin/main >/dev/null && [ "$(git rev-list --count origin/main..HEAD)" != "0" ]; then
    if git push -q origin main >> "$LOG" 2>&1; then log "pushed $(git rev-parse --short HEAD)"; exit 0; fi
    log "push failed"; exit 1
  fi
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
