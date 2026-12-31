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
set -o pipefail
ROOT=/workspace/master-betting
OPS=$ROOT/research/ops/github_mirror
BASE=/home/box/master-betting-mirror
REPO=$BASE/repo
LOG=$BASE/cron.log
SYNC_LOG=$BASE/sync.log
LOCK=$BASE/sync.lock
GITLEAKS=$BASE/bin/gitleaks
CFG=$OPS/gitleaks.toml
GATE=$OPS/hard_gate.py
CLEAN_SRC=/var/tmp/clean_db/betting_clean.db
export TZ=America/Los_Angeles
export GIT_TERMINAL_PROMPT=0
export SYNC_LOG
# cron uses a minimal PATH; gh and git-lfs may live in /usr/local/bin.
case ":$PATH:" in
  *:/usr/local/bin:*) ;;
  *) PATH="$PATH:/usr/local/bin" ;;
esac
export PATH

mkdir -p "$BASE" || exit 1
exec >>"$LOG" 2>&1
RUN_ID="$(date '+%Y%m%dT%H%M%S')-$$"
export RUN_ID
STEP=startup
PUSH_RC=not-attempted
log() {
  local msg
  msg="$(date '+%F %T %Z') [$RUN_ID] $*"
  echo "$msg"
  echo "$msg" >> "$SYNC_LOG"
}
on_exit() {
  local rc=$?
  trap - EXIT
  if [ "$rc" -ne 0 ]; then
    log "sync failed: exit_code=$rc step=$STEP push_exit_code=$PUSH_RC"
  else
    log "sync finished: exit_code=0 step=$STEP push_exit_code=$PUSH_RC"
  fi
  exit "$rc"
}
trap on_exit EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
log "sync starting args=$* pid=$$ parent_pid=$PPID"

to_pt() {
  if [ -n "$1" ]; then
    date -d "$1" '+%Y-%m-%d %H:%M:%S %Z' 2>/dev/null || echo "$1"
  else
    echo unavailable
  fi
}

verify_remote() {
  local local_sha remote_ref remote_sha remote_date="" meta="" api_date="" pushed_at="" api_sha=""
  STEP=verify-remote
  log "step verify-remote: checking origin/main"
  local_sha=$(git rev-parse HEAD) || return 1
  if ! remote_ref=$(timeout 60 git ls-remote --exit-code origin refs/heads/main); then
    log "remote verification failed: git ls-remote failed; local_sha=$local_sha"
    return 1
  fi
  remote_sha=$(printf '%s\n' "$remote_ref" | awk '$2 == "refs/heads/main" {print $1}')
  if [ -z "$remote_sha" ]; then
    log "remote verification failed: origin/main missing; local_sha=$local_sha"
    return 1
  fi

  if meta=$(timeout 30 gh api "repos/blainemt/master-betting-system/commits/$remote_sha" --jq '[.sha, .commit.committer.date] | @tsv' 2>/dev/null); then
    api_sha=$(printf '%s\n' "$meta" | cut -f1)
    if [ "$api_sha" = "$remote_sha" ]; then
      api_date=$(printf '%s\n' "$meta" | cut -f2)
    fi
  fi
  if [ -n "$api_date" ]; then
    remote_date=$(to_pt "$api_date")
  elif git cat-file -e "$remote_sha^{commit}" 2>/dev/null; then
    remote_date=$(to_pt "$(git log -1 --format=%cI "$remote_sha")")
  else
    remote_date=unavailable
  fi
  if pushed_at=$(timeout 30 gh api repos/blainemt/master-betting-system --jq .pushed_at 2>/dev/null) && [ -n "$pushed_at" ] && [ "$pushed_at" != "null" ]; then
    pushed_at=$(to_pt "$pushed_at")
  else
    pushed_at=unavailable
  fi
  log "remote state: origin/main sha=$remote_sha remote_commit_time=[$remote_date] github_pushed_at=[$pushed_at] local_sha=$local_sha"
  if [ "$remote_sha" != "$local_sha" ]; then
    log "remote verification failed: origin/main does not match local HEAD"
    return 1
  fi
  if [ "$remote_date" = "unavailable" ]; then
    log "remote verification failed: could not determine remote commit time"
    return 1
  fi
  log "remote verified"
}

push_and_verify() {
  local local_sha current_sha
  STEP=pre-push-gate
  local_sha=$(git rev-parse HEAD) || exit 1
  log "step pre-push-gate: scanning exact mirror content and outgoing commits local_sha=$local_sha"
  python3 "$GATE" gate --repo "$REPO" --gitleaks "$GITLEAKS" --config "$CFG" || {
    log "pre-push sanitization gate: result=abort; aborting push"
    exit 1
  }
  current_sha=$(git rev-parse HEAD) || exit 1
  [ "$current_sha" = "$local_sha" ] || { log "HEAD changed after sanitization gate; aborting push"; exit 1; }
  STEP=push
  log "step push: pushing local_sha=$local_sha to origin main (normal push)"
  if git push -q origin "$local_sha:refs/heads/main"; then
    PUSH_RC=0
  else
    PUSH_RC=$?
  fi
  log "push result: push_exit_code=$PUSH_RC local_sha=$local_sha"
  if [ "$PUSH_RC" -ne 0 ]; then
    log "push failed"
    exit "$PUSH_RC"
  fi
  log "pushed $(git rev-parse --short HEAD)"
  verify_remote || exit 1
  STEP=done
}

main() {
mkdir -p /var/tmp/gb183 || exit 1
exec 9>"$LOCK"
if ! flock -n 9; then
  STEP=locked
  log "another sync holds the lock; exiting"
  exit 0
fi

cd "$REPO" || exit 1
RESUME=0
case "${1:-}" in
  "") ;;
  --resume) RESUME=1 ;;
  *) echo "usage: sync_mirror.sh [--resume]" >&2; exit 2 ;;
esac
log "sync start ${1:-}"
STEP=scanner-setup
GITLEAKS=$(python3 "$GATE" ensure --repo "$REPO" --gitleaks "$GITLEAKS") || { log "gitleaks unavailable; aborting push"; exit 1; }
GL_VERSION=$("$GITLEAKS" version) || { log "cannot determine gitleaks version; aborting push"; exit 1; }
log "gitleaks version=$GL_VERSION"
if [ "$RESUME" = "0" ]; then
STEP=fetch
log "step fetch: fast-forwarding mirror checkout to origin/main"
git fetch -q origin main && git checkout -q main && git merge -q --ff-only origin/main || { log "cannot fast-forward to origin/main; aborting"; exit 1; }

# Keep mirror-only files that the export would otherwise delete.
KEEPDIR=$(mktemp -d /var/tmp/gb183/keep.XXXXXX)
for k in README.md .devcontainer; do
  [ -e "$REPO/$k" ] && cp -a "$REPO/$k" "$KEEPDIR/"
done

STEP=export
log "step export: exporting sanitized files"
nice -n 10 ionice -c2 -n7 python3 "$OPS/export_lean.py" || { log "export failed"; exit 1; }

for k in README.md .devcontainer; do
  if [ -e "$KEEPDIR/$k" ]; then
    rm -rf "$REPO/$k"
    cp -a "$KEEPDIR/$k" "$REPO/$k"
  fi
done
rm -rf "$KEEPDIR"
cp -f /workspace/system_architecture_overview.md "$REPO/ARCHITECTURE.md" 2>/dev/null || true
cp -f "$ROOT/DATA_MODEL.md" "$REPO/DATA_MODEL.md" 2>/dev/null || true

STEP=exclude
log "step exclude: removing forbidden files"
# Hard exclusions, in case the export rules ever change.
find "$REPO" ! \( -path "$REPO/.git" -o -path "$REPO/.git/*" \) \( -name '.env' -o -name '.env.*' -o -name 'game_model.py' -o -name 'picks.py' -o -name '*.pem' -o -name '*.key' \) -type f -print -delete
find "$REPO" ! \( -path "$REPO/.git" -o -path "$REPO/.git/*" \) \( -name '*.db' -o -name '*.sqlite' -o -name '*.sqlite3' -o -name 'master.db.*' -o -name 'snapshots.db.*' -o -name '*__master.db*' -o -name '*__snapshots.db*' \) -type f -print -delete

STEP=snapshot
log "step snapshot: checking clean DB snapshot"
# Refresh the clean DB snapshot from the latest daily build (read-only copy, then scan).
if [ -f "$CLEAN_SRC" ]; then
  TMPD=$(mktemp -d /var/tmp/gb183/clean.XXXXXX)
  python3 - "$CLEAN_SRC" "$TMPD/betting_clean.db" <<'PY'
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

STEP=hard-exclude
log "step hard-exclude: removing credentials and offload artifacts from mirror"
python3 "$GATE" clean --repo "$REPO" || { log "hard exclusion failed; aborting push"; exit 1; }

STEP=scrub
log "step scrub: scrubbing and checking personal data"
# Personal-data scrub, then verify.
nice -n 10 python3 "$OPS/scrub_mirror.py" "$REPO" || { log "scrub failed; aborting push"; exit 1; }
for p in "blaine""mtanner" "8a38""929e-c66c" "9951""6d7e"; do
  if git -C "$REPO" grep --untracked -I -i -q "$p" -- . ':!*.zst'; then
    log "personal data pattern still present after scrub; aborting push"
    exit 1
  else
    GREP_RC=$?
    if [ "$GREP_RC" != "1" ]; then log "personal data check failed; aborting push"; exit 1; fi
  fi
done

STEP=secret-scan
log "step secret-scan: running gitleaks"
# Secret scan. Withhold flagged files from the mirror; scanner errors abort the push.
REPORT=$BASE/gitleaks_sync.json
rm -f "$REPORT"
GOMEMLIMIT=512MiB GOMAXPROCS=2 nice -n 10 ionice -c2 -n7 "$GITLEAKS" dir "$REPO" --no-banner --redact=100 -c "$CFG" --exit-code 10 --report-format json --report-path "$REPORT" >/dev/null 2>&1
SCAN_RC=$?
N=$(python3 -c "import json,sys; x=json.load(open(sys.argv[1])); assert isinstance(x,list); print(len(x))" "$REPORT" 2>/dev/null || echo error)
python3 - "$REPORT" "$REPO" <<'PY' || { log "could not read gitleaks report; aborting push"; exit 1; }
import json, os, sys
report, root = sys.argv[1:]
data=json.load(open(report))
if not isinstance(data,list):
 sys.exit(1)
pairs=set()
for x in data:
 p=str(x.get("File","unknown"))
 if os.path.isabs(p):
  p=os.path.relpath(p,root)
 pairs.add((str(x.get("RuleID","unknown")),p))
for rule,p in sorted(pairs):
 print("preliminary gitleaks finding: rule="+json.dumps(rule)[1:-1]+" path="+json.dumps(p)[1:-1])
PY
log "preliminary gitleaks version=$GL_VERSION exit_code=$SCAN_RC findings=$N result=$([ "$SCAN_RC" = 0 ] && [ "$N" = 0 ] && echo pass || echo findings-or-error)"
if [ "$SCAN_RC" = "10" ] && [ "$N" != "error" ] && [ "$N" != "0" ]; then
  log "gitleaks findings: $N; withholding affected files"
  python3 "$OPS/quarantine_leaks.py" "$REPO" "$REPORT" || { log "quarantine failed; aborting push"; exit 1; }
elif [ "$SCAN_RC" != "0" ] || [ "$N" != "0" ]; then
  log "gitleaks scan failed (exit $SCAN_RC, findings $N); aborting push"
  exit 1
fi
log "scans clean"

STEP=stage
log "step stage: staging and checking mirror index"
git add -A || { log "git add failed; aborting push"; exit 1; }
python3 - "$REPO" <<'PY' || { log "forbidden file in mirror index; aborting push"; exit 1; }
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
python3 "$GATE" index --repo "$REPO" || { log "hard-excluded file is staged; aborting push"; exit 1; }

if git diff --cached --quiet; then
  if git rev-parse --verify -q origin/main >/dev/null && [ "$(git rev-list --count origin/main..HEAD)" != "0" ]; then
    log "no new changes; pushing previously unpushed commits"
    push_and_verify
    exit 0
  fi
  PUSH_RC=skipped
  log "no changes; push skipped"
  verify_remote || exit 1
  STEP=done
  exit 0
else
  DIFF_RC=$?
  if [ "$DIFF_RC" -ne 1 ]; then
    log "could not check staged changes (exit $DIFF_RC); aborting push"
    exit 1
  fi
fi
STEP=commit
log "step commit: committing sanitized mirror changes"
git -c user.name=blainemt -c user.email=48420644+blainemt@users.noreply.github.com commit -q -m "Daily mirror sync $(date '+%F %H:%M %Z')" || { log "commit failed"; exit 1; }
log "committed local_sha=$(git rev-parse HEAD)"
push_and_verify
}
main "$@"
