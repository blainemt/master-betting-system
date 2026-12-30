#!/usr/bin/env bash
# Nightly shrunken backup of master-betting -> zstd-19 tarball split into parts + sha256 files.
# Read-only on the live app: SQLite DBs are copied with VACUUM INTO from read-only connections
# (scripts/backup_sqlite.py); nothing is stopped or written in the app tree (quick_check is on
# the copy only). The live file tree is streamed through tar|zstd and is never extracted into
# the stage next to uncompressed DBs.
#
# Disk safety (2026-11-29): keep at least FLOOR_BYTES (default 12 GiB) free at all times.
# Large DBs are copied one at a time: VACUUM INTO a temp file, quick_check the copy, zstd+split
# it, then delete the uncompressed copy before the next DB. A DB whose source size (plus WAL)
# would push free space under the floor is skipped rather than filling the disk; mandatory
# snapshots.db / master.db skips mean the full did not complete and last_full is left unchanged.
# The unsplitted archive is never kept beside its parts (scripts/backup_split.py hashes a stream).
#
# Upload is NOT done here: the 2 AM routine uploads $W/<name>-<date>-{full,incr}.tar.zst.part-*
# + *.sha256, any sidecar $W/<tag>-data-*.db.zst.part-* + *.sha256, and $W/<tag>.BACKUP_MANIFEST.txt,
# and refreshes the Drive Google Doc "Master Betting App - Rebuild Guide" from $W/REBUILD.md.
#
# Env: APP (source, default /workspace/master-betting)  W (output dir, default /var/tmp/master-betting-backups, separate from /workspace)
#      D (date tag, default today PT)  SPLIT_SIZE (95M)  ZLEVEL (19)
#      ZPY (python with `zstandard`, default /workspace/backups/tools/venv/bin/python; falls back to xz -9)
#      FLOOR_BYTES (default 12 GiB): abort / skip rather than go under this much free space.
#      PM_DB_EVERY_DAYS (7): data/pm.db (static, regenerable public PM history) is only
#        included when it changed since, or is >= this many days older than, its last inclusion.
#      MODE (auto|full|incr) + FULL_EVERY_DAYS (7): a FULL archive (everything, incl. models/ and
#        pm.db) is made when the last full is >= FULL_EVERY_DAYS old; otherwise an INCR archive holds every DB
#        (except unchanged pm.db) plus only files modified since the last full. Restore = base full
#        (tar + any sidecar DB zsts) + newest incr (tar + its sidecars). Names:
#        <name>-<date>-full.tar.zst / <name>-<date>-incr.tar.zst; BACKUP_MANIFEST.txt names the base full
#        and any sidecars. Drive retention must keep the full each kept incr depends on.
#      GIT_BUNDLE (auto): full `git bundle --all` in full archives (auto), always (1) or never (0).
# Restore: see docs/REBUILD.md. For each archive X and each sidecar S:
#          sha256sum -c X.tar.zst.parts.sha256 && cat X.tar.zst.part-* | python3 scripts/zst.py -d | tar -x
#          sha256sum -c S.zst.parts.sha256 && cat S.zst.part-* | python3 scripts/zst.py -d > master-betting/data/<db>
set -euo pipefail
export TZ=America/Los_Angeles
APP=${APP:-/workspace/master-betting}; W=${W:-/var/tmp/master-betting-backups}; D=${D:-$(date +%F)}
SPLIT_SIZE=${SPLIT_SIZE:-95M}; ZLEVEL=${ZLEVEL:-19}; ZPY=${ZPY:-/workspace/backups/tools/venv/bin/python}
PM_DB_EVERY_DAYS=${PM_DB_EVERY_DAYS:-7}; GIT_BUNDLE=${GIT_BUNDLE:-auto}; MODE=${MODE:-auto}; FULL_EVERY_DAYS=${FULL_EVERY_DAYS:-7}
FLOOR_BYTES=${FLOOR_BYTES:-$((12 * 1024 * 1024 * 1024))}
STREAM_DB_MIN_BYTES=${STREAM_DB_MIN_BYTES:-$((256 * 1024 * 1024))}
NAME=$(basename "$APP"); ST=$W/stage; S=$ST/$NAME; STATE=$W/.backup_state; HERE=$APP/scripts
ZST_PY=${ZST_PY:-$HERE/zst.py}
SPLIT_PY=${SPLIT_PY:-$HERE/backup_split.py}
COMPLETED=0
MAIN_TAR_OK=0
WATCHER_PID=
WATCH_PID=

log(){ echo "[$(date '+%F %T %Z')] $*"; }

parse_size() {
  local s=$1 n
  case $s in
    *GiB|*GIB|*gib) n=${s%[Gg][Ii][Bb]}; echo $((n * 1024 * 1024 * 1024));;
    *[Gg])          n=${s%[Gg]};         echo $((n * 1024 * 1024 * 1024));;
    *MiB|*MIB|*mib) n=${s%[Mm][Ii][Bb]}; echo $((n * 1024 * 1024));;
    *[Mm])          n=${s%[Mm]};         echo $((n * 1024 * 1024));;
    *KiB|*KIB|*kib) n=${s%[Kk][Ii][Bb]}; echo $((n * 1024));;
    *[Kk])          n=${s%[Kk]};         echo $((n * 1024));;
    *)              echo "$s";;
  esac
}
SPLIT_BYTES=$(parse_size "$SPLIT_SIZE")

avail_bytes() {
  local p="$W"
  while [ ! -e "$p" ]; do p=$(dirname "$p"); done
  df -B1 --output=avail "$p" | tail -n1 | tr -d ' '
}

# True if we can allocate $1 more bytes and still have FLOOR_BYTES free.
can_fit() {
  local need=$1 have
  have=$(avail_bytes)
  [ $((have - need)) -ge "$FLOOR_BYTES" ]
}

require_space() {
  local need=$1 why=$2 have
  have=$(avail_bytes)
  if [ $((have - need)) -lt "$FLOOR_BYTES" ]; then
    log "FATAL: not enough space for $why (need $need bytes + $FLOOR_BYTES floor; have $have free)"
    return 1
  fi
  return 0
}

src_db_bytes() {
  # Live file size plus WAL (VACUUM INTO includes committed WAL pages). Never opens the DB.
  local f=$1 n=0
  [ -f "$f" ] && n=$(stat -c %s "$f")
  [ -f "${f}-wal" ] && n=$((n + $(stat -c %s "${f}-wal")))
  [ -f "${f}-Wal" ] && n=$((n + $(stat -c %s "${f}-Wal")))
  echo "$n"
}

kill_watcher() {
  if [ -n "${WATCHER_PID:-}" ]; then
    kill "$WATCHER_PID" 2>/dev/null || true
    wait "$WATCHER_PID" 2>/dev/null || true
    WATCHER_PID=
  fi
  WATCH_PID=
}

# Background check: if free space drops under the floor, kill the watched PID and set a flag.
watch_floor() {
  local label=$1
  kill_watcher
  rm -f "$W/.floor_abort"
  (
    while true; do
      have=$(avail_bytes)
      if [ "$have" -lt "$FLOOR_BYTES" ]; then
        log "FATAL: disk free $have dropped under floor $FLOOR_BYTES during $label"
        echo "$have" > "$W/.floor_abort"
        if [ -n "${WATCH_PID:-}" ]; then kill "$WATCH_PID" 2>/dev/null || true; fi
        exit 1
      fi
      sleep 2
    done
  ) &
  WATCHER_PID=$!
}

check_floor_abort() {
  if [ -f "$W/.floor_abort" ]; then
    rm -f "$W/.floor_abort"
    return 1
  fi
  return 0
}

cleanup() {
  local rc=$?
  kill_watcher
  if [ "${COMPLETED:-0}" != 1 ]; then
    log "incomplete run (exit $rc); removing stage"
    rm -rf "$ST"
    if [ "$MAIN_TAR_OK" != 1 ]; then
      rm -f "$W/$TAG".tar.zst* 2>/dev/null || true
    fi
  fi
}
trap cleanup EXIT

tar_ok(){ local rc=0; "$@" || rc=$?; [ "$rc" -eq 1 ] && { echo "warning: tar exit 1 (files changed or ignored unreadable); continuing" >&2; return 0; }; return "$rc"; }

mkdir -p "$W" "$STATE"
exec 7>"$W/.backup.lock"
flock -n 7 || { log "FATAL: another backup is running in $W"; exit 8; }
if [ "$W" = /var/tmp/master-betting-backups ]; then
  for oldstate in last_full pm_db; do
    if [ ! -e "$STATE/$oldstate" ] && [ -e "/workspace/backups/run/.backup_state/$oldstate" ]; then
      cp "/workspace/backups/run/.backup_state/$oldstate" "$STATE/$oldstate"
    fi
  done
fi
rm -rf "$ST"; mkdir -p "$S"
RUN_START=$(date +%s)
read -r FULL_EPOCH FULL_DATE 2>/dev/null < "$STATE/last_full" || { FULL_EPOCH=0; FULL_DATE=none; }
if [ "$MODE" = auto ]; then
  if [ "$FULL_EPOCH" = 0 ] || [ $(( (RUN_START - FULL_EPOCH) / 86400 )) -ge "$FULL_EVERY_DAYS" ]; then MODE=full; else MODE=incr; fi
fi
[ "$MODE" = incr ] && [ "$FULL_EPOCH" = 0 ] && { log "FATAL: incr requested but no previous full recorded"; exit 3; }
TAG=$NAME-$D-$MODE
log "start: TAG=$TAG MODE=$MODE floor=$FLOOR_BYTES free=$(avail_bytes) APP=$APP"
have0=$(avail_bytes)
if [ "$have0" -lt "$FLOOR_BYTES" ]; then
  log "FATAL: already under 12 GiB floor (free $have0)"; exit 2
fi

{ echo "mode: $MODE"; echo "date: $D"; [ "$MODE" = incr ] && echo "base_full: $NAME-$FULL_DATE-full (files newer than $(date -d @"$FULL_EPOCH" '+%F %T %Z'))"; echo "disk_floor_bytes: $FLOOR_BYTES"; } > "$S/BACKUP_MANIFEST.txt"

cd "$APP"
# 1) Files: code, models, research notes, docs. Excludes regenerable/huge/sensitive content.
# The live tree is NOT copied into the stage (that used to sit next to uncompressed DBs and
# fill the disk). Only metadata, git extras, and small in-tar DB copies live in $S; the file
# tree is streamed from $APP through tar|zstd later.
EXCL=( --exclude='.git' --exclude='data/raw' --exclude='screenshots' --exclude='__pycache__' --exclude='.pytest_cache'
  --exclude='*cache*' --exclude='.firecrawl' --exclude='*/.firecrawl' --exclude='venv' --exclude='.venv' --exclude='node_modules'
  --exclude='*.log' --exclude='logs' --exclude='*.lock' --exclude='*.pid' --exclude='*.whl' --exclude='*.pyc'
  --exclude='*.db' --exclude='*.sqlite' --exclude='*.sqlite3' --exclude='*-wal' --exclude='*-shm' --exclude='*-journal'
  --exclude='*.bak-*' --exclude='*.box-store-snap-*' --exclude='*.before.sqlite'
  --exclude='config.env' --exclude='*.env' --exclude='.env*' --exclude='*secret*' --exclude='*credential*' --exclude='*token*'
  --exclude='*.pem' --exclude='*.key' --exclude='id_rsa*' )
NEWER=(); [ "$MODE" = incr ] && NEWER=( --newer-mtime="@$FULL_EPOCH" )

# Full file list of the live tree so an incr restore can tell which files exist (and which were deleted).
# --ignore-failed-read: skip unreadable files; never chmod to make tar work.
tar -cf /dev/null --ignore-failed-read "${EXCL[@]}" -v . 2>/dev/null | sed 's#^\./##' > "$S/_FILELIST.txt" || true
cp config.env.example "$S/" 2>/dev/null || true

# Log unreadable / disappearing files that would have been in the file tree; skip them.
python3 - "$APP" "$S/SKIPPED_UNREADABLE.txt" << 'PY' || true
import os, sys
app, outp = sys.argv[1], sys.argv[2]
skip_dir_names = {"__pycache__", ".pytest_cache", "venv", ".venv", "node_modules", "logs", "screenshots"}
def skip_dir(rel):
    parts = rel.split("/")
    if parts[0] == ".git" or rel == "data/raw" or rel.startswith("data/raw/"):
        return True
    if "cache" in rel.lower() or ".firecrawl" in parts or any(p in skip_dir_names for p in parts):
        return True
    return False
def skip_file(rel, name):
    if name.endswith((".log", ".lock", ".pid", ".whl", ".pyc")): return True
    if name.endswith((".db", ".sqlite", ".sqlite3")): return True
    if name.endswith(("-wal", "-shm", "-journal")): return True
    if ".bak-" in name or ".box-store-snap-" in name or name.endswith(".before.sqlite"): return True
    if name == "config.env" or name.endswith(".env") or name.startswith(".env"): return True
    low = name.lower()
    if "secret" in low or "credential" in low or "token" in low: return True
    if name.endswith((".pem", ".key")) or name.startswith("id_rsa"): return True
    return False
rows = []
for root, dirs, files in os.walk(app, topdown=True, followlinks=False):
    rel_root = os.path.relpath(root, app)
    if rel_root == ".": rel_root = ""
    keep = []
    for d in dirs:
        rel = d if not rel_root else rel_root + "/" + d
        if not skip_dir(rel): keep.append(d)
    dirs[:] = keep
    for name in files:
        rel = name if not rel_root else rel_root + "/" + name
        if skip_file(rel, name): continue
        fp = os.path.join(root, name)
        try:
            if not os.path.isfile(fp) or os.path.islink(fp) and not os.path.exists(fp):
                rows.append(f"{rel}\tmissing-or-dangling")
                continue
            if not os.access(fp, os.R_OK):
                mode = oct(os.lstat(fp).st_mode & 0o777)
                rows.append(f"{rel}\tunreadable mode={mode}")
                continue
            os.stat(fp)
        except OSError as e:
            rows.append(f"{rel}\t{e}")
with open(outp, "w") as f:
    f.write(f"# skipped unreadable/missing files ({len(rows)}); permissions were not changed\n")
    f.write("\n".join(rows) + ("\n" if rows else ""))
print(f"skipped_unreadable={len(rows)}")
PY
log "unreadable/missing files logged to $S/SKIPPED_UNREADABLE.txt ($(wc -l < "$S/SKIPPED_UNREADABLE.txt") lines)"

# 2) SQLite DBs via VACUUM INTO (skip caches, research scratch copies, box snapshots, .bak files).
# Small DBs that fit next to the metadata stage go into the main tar. Large DBs (or any DB
# that would not leave 12 GiB free) are deferred as sidecars and copied only after the stage
# is deleted and the main tar has been split.
mapfile -t DBS < <(find . \( -path ./.git -o -path ./data/raw -o -path '*cache*' -o -path ./research/loop_runs \) -prune -o \
  -type f \( -name '*.db' -o -name '*.sqlite' -o -name '*.sqlite3' \) ! -name '*.box-store-snap-*' ! -name '*.bak-*' -print | sort)
PM_SIG=$(stat -c '%s-%Y' data/pm.db 2>/dev/null || echo none); PM_LAST=$(cat "$STATE/pm_db" 2>/dev/null || echo "none 0")
INCLUDE_PM=0
if [ "$PM_SIG" != none ] && [ "$MODE" = full ]; then INCLUDE_PM=1
elif [ "$PM_SIG" != none ]; then
  read -r last_sig last_day <<<"$PM_LAST"; age=$(( ( $(date -d "$D" +%s) - ${last_day:-0} ) / 86400 ))
  { [ "$PM_SIG" != "$last_sig" ] || [ "$age" -ge "$PM_DB_EVERY_DAYS" ]; } && INCLUDE_PM=1
fi

SIDECAR_DBS=()
INTAR_DBS=()
SKIPPED_DBS=()
declare -A DB_SKIP_REASON=()

for f in "${DBS[@]}"; do
  if [ "$f" = ./data/pm.db ] && [ "$INCLUDE_PM" = 0 ]; then
    echo "pm.db: not in this archive (unchanged); use the base full or latest archive that has it" >> "$S/BACKUP_MANIFEST.txt"
    continue
  fi
  need=$(src_db_bytes "$f")
  # Keep the metadata stage small: defer anything that would not fit now, or that is >= 2 GiB
  # (master/snapshots/pm) so the uncompressed file tree is never held beside a large DB copy.
  # Stream larger DBs so uncompressed copies do not accumulate in the stage.
  if [ "$need" -ge "$STREAM_DB_MIN_BYTES" ] || ! can_fit "$need"; then
    SIDECAR_DBS+=("$f")
    log "defer sidecar $f (src+wal=$need bytes, free=$(avail_bytes))"
    continue
  fi
  dest="$S/$f"
  mkdir -p "$(dirname "$dest")"
  require_space "$need" "VACUUM INTO $f (in-tar)" || { SIDECAR_DBS+=("$f"); continue; }
  log "in-tar DB copy $f (src+wal=$need) free=$(avail_bytes)"
  watch_floor "vacuum $f"
  WATCH_PID=
  python3 "$HERE/backup_sqlite.py" "$f" "$dest" &
  WATCH_PID=$!
  vac_rc=0
  wait "$WATCH_PID" || vac_rc=$?
  WATCH_PID=
  kill_watcher
  if ! check_floor_abort; then
    rm -f "$dest"
    log "FATAL: floor hit during in-tar vacuum of $f"; exit 2
  fi
  if [ "$vac_rc" -ne 0 ]; then
    rm -f "$dest"
    log "FATAL: backup_sqlite.py failed for $f (rc=$vac_rc)"; exit 7
  fi
  INTAR_DBS+=("$f")
done

# 3) Git metadata (history itself is local-only; full bundle weekly).
mkdir -p "$S/_git"; git log --stat -n 400 > "$S/_git/log.txt" 2>/dev/null || true
git status --short > "$S/_git/status.txt" 2>/dev/null || true; git diff HEAD > "$S/_git/uncommitted.diff" 2>/dev/null || true
git rev-parse HEAD > "$S/_git/HEAD" 2>/dev/null || true
if [ "$GIT_BUNDLE" = 1 ] || { [ "$GIT_BUNDLE" = auto ] && [ "$MODE" = full ]; }; then
  # .git on disk is an upper bound on bundle size for the space check.
  git_need=$(du -sb "$APP/.git" 2>/dev/null | awk '{print $1}')
  git_need=${git_need:-0}
  if can_fit "$git_need"; then
    watch_floor "git bundle"
    git bundle create "$S/_git/repo.bundle" --all 2>/dev/null &
    WATCH_PID=$!
    bund_rc=0
    wait "$WATCH_PID" || bund_rc=$?
    WATCH_PID=
    kill_watcher
    if ! check_floor_abort; then rm -f "$S/_git/repo.bundle"; log "FATAL: floor hit during git bundle"; exit 2; fi
    if [ "$bund_rc" -ne 0 ]; then rm -f "$S/_git/repo.bundle"; log "warning: git bundle failed (rc=$bund_rc); continuing without it"; fi
  else
    log "SKIP git bundle: src .git is $git_need bytes; would drop under 12 GiB floor (free=$(avail_bytes))"
    echo "git_bundle: SKIPPED (insufficient space for ~$git_need bytes + 12 GiB floor; free=$(avail_bytes))" >> "$S/BACKUP_MANIFEST.txt"
  fi
fi
python3 -m pip freeze 2>/dev/null > "$S/_env_pip_freeze.txt" || true; python3 --version > "$S/_env_python_version.txt" 2>&1

# Planned sidecars (final sizes/checksums are written to the external manifest after copies).
{
  echo "sidecars_planned:"
  if [ ${#SIDECAR_DBS[@]} -eq 0 ]; then echo "  (none)"; else
    for f in "${SIDECAR_DBS[@]}"; do
      echo "  $f  (${TAG}-$(echo "$f" | sed 's#^\./##;s#/#-#g').zst)  src+wal=$(src_db_bytes "$f") bytes"
    done
  fi
} >> "$S/BACKUP_MANIFEST.txt"

# 4) Secret scan of what will be uploaded: the stage, plus live files that will be in the tar.
# Never scan excluded secret files (config.env, *.env, keys) — they are not in the archive.
# PEM matches require a real key block (not a header string in docs/source). See backup_secret_scan.py.
secret_hits=$W/secret_hits.txt
rm -f "$secret_hits"
set +e
python3 "$HERE/backup_secret_scan.py" "$S" --out "$secret_hits" --skip-db
scan_rc=$?
set -e
if [ "$scan_rc" -eq 5 ]; then log "FATAL: possible secrets in stage, see $secret_hits"; exit 5; fi
if [ "$scan_rc" -ne 0 ]; then log "FATAL: stage secret scan failed rc=$scan_rc"; exit 5; fi
set +e
python3 "$HERE/backup_secret_scan.py" "$APP" --out "$secret_hits" --skip-db
scan_rc=$?
set -e
if [ "$scan_rc" -eq 5 ]; then log "FATAL: possible secrets in live tree, see $secret_hits"; exit 5; fi
if [ "$scan_rc" -ne 0 ]; then log "FATAL: live secret scan failed rc=$scan_rc"; exit 5; fi

( cd "$S" && find . -type f ! -name '*.box-store-snap-*' -printf '%s\t%p\n' | sort -k2 ) >> "$S/BACKUP_MANIFEST.txt"
cp "$S/BACKUP_MANIFEST.txt" "$S/BACKUP_MANIFEST.stage.txt"

# The box storage layer may drop transient "<file>.box-store-snap-<hash>" copies next to large files
# being written (even inside the stage); they are never part of the backup.
# 5) Stream file tree + stage (metadata, small DBs, git) through zstd, split, checksum, verify.
#    Uncompressed 18G file tree is never extracted into the stage.
cd "$APP"
rm -f "$W/$TAG".tar.zst* "$W/$TAG".tar.xz*
USE_ZSTD=0
if "$ZPY" -c 'import zstandard' 2>/dev/null; then USE_ZSTD=1; EXT=tar.zst; DEC=("$ZPY" "$ZST_PY" -d)
else EXT=tar.xz; DEC=(xz -dc); fi

log "streaming main tar.$EXT (stage + live file tree); free=$(avail_bytes)"
watch_floor "main tar stream"
set +e
if [ "$USE_ZSTD" = 1 ]; then
  tar_ok tar -cf - --absolute-names --ignore-failed-read --warning=no-file-changed --exclude='*.box-store-snap-*' \
    --transform "s#^${S}#${NAME}#" \
    --transform "s#^${APP}#${NAME}#" \
    "${EXCL[@]}" "${NEWER[@]}" \
    "$S" \
    "$APP" \
    | "$ZPY" "$ZST_PY" -L "$ZLEVEL" \
    | python3 "$SPLIT_PY" "$W/$TAG.$EXT" "$SPLIT_BYTES"
  pipe_rc=${PIPESTATUS[*]}
else
  tar_ok tar -cf - --absolute-names --ignore-failed-read --warning=no-file-changed --exclude='*.box-store-snap-*' \
    --transform "s#^${S}#${NAME}#" \
    --transform "s#^${APP}#${NAME}#" \
    "${EXCL[@]}" "${NEWER[@]}" \
    "$S" \
    "$APP" \
    | xz -T0 -9 \
    | python3 "$SPLIT_PY" "$W/$TAG.$EXT" "$SPLIT_BYTES"
  pipe_rc=${PIPESTATUS[*]}
fi
stream_rc=0
# pipefail-style: any non-zero (except tar's 1) is failure
for rc in $pipe_rc; do
  if [ "$rc" -ne 0 ] && [ "$rc" -ne 1 ]; then stream_rc=$rc; fi
done
set -e
kill_watcher
if ! check_floor_abort; then
  log "FATAL: floor hit during main tar stream"; rm -f "$W/$TAG.$EXT"*; exit 2
fi
if [ "$stream_rc" -ne 0 ]; then
  log "FATAL: main tar stream failed (pipe rc: $pipe_rc)"; rm -f "$W/$TAG.$EXT"*; exit 6
fi

log "verifying main archive list (cat parts | decompress | tar -t); free=$(avail_bytes)"
watch_floor "main tar verify"
set +e
cat "$W/$TAG.$EXT.part-"* | "${DEC[@]}" | tar -tf - > /dev/null
ver_rc=$?
set -e
kill_watcher
if ! check_floor_abort; then log "FATAL: floor hit during main tar verify"; exit 2; fi
if [ "$ver_rc" -ne 0 ]; then log "FATAL: archive failed decompress/list test (rc=$ver_rc)"; rm -f "$W/$TAG.$EXT"*; exit 6; fi
MAIN_TAR_OK=1
MAIN_BYTES=$(python3 -c "import os,glob; print(sum(os.path.getsize(p) for p in glob.glob('$W/$TAG.$EXT.part-*')))")
log "main archive ok: $TAG.$EXT $MAIN_BYTES bytes in $(ls "$W/$TAG.$EXT.part-"* | wc -l) parts; removing stage"

# Stage (uncompressed small DBs + metadata) can go now, before any large DB sidecar.
rm -rf "$ST"
if [ "$(avail_bytes)" -lt "$FLOOR_BYTES" ]; then
  log "FATAL: free space under floor after stage delete (unexpected)"; exit 2
fi

# 6) Sidecar DBs, one at a time: VACUUM INTO temp, quick_check (in backup_sqlite.py), zstd+split, delete temp.
mkdir -p "$ST"
SIDECAR_OK=()
SIDECAR_SKIP=()
# Largest first so the hardest copy happens at maximum free space; anything that still
# cannot stay above the 12 GiB floor is skipped (do not shrink or delete the live DB).
if [ ${#SIDECAR_DBS[@]} -gt 0 ]; then
  IFS=$'\n' SIDECAR_DBS=($(for f in "${SIDECAR_DBS[@]}"; do echo "$(src_db_bytes "$f") $f"; done | sort -nr | awk '{ $1=""; sub(/^ /,""); print }'))
  unset IFS
fi
for f in "${SIDECAR_DBS[@]+"${SIDECAR_DBS[@]}"}"; do
  [ -n "$f" ] || continue
  need=$(src_db_bytes "$f")
  have=$(avail_bytes)
  side_tag=$TAG-$(echo "$f" | sed 's#^\./##;s#/#-#g')
  if [ "$have" -lt "$FLOOR_BYTES" ]; then
    log "FATAL: disk free $have dropped under floor $FLOOR_BYTES before sidecar $f"; exit 2
  fi
  log "sidecar streaming read-only snapshot $f (src+wal=$need bytes) free=$have"
  copy_hash="$ST/sidecar.copy"
  rm -f "$copy_hash" "$W/${side_tag}".zst* "$W/${side_tag}".xz*
  watch_floor "sidecar stream $f"
  set +e
  if [ "$USE_ZSTD" = 1 ]; then
    python3 "$HERE/backup_sqlite_hash.py" "$f" "$copy_hash" \
      | "$ZPY" "$ZST_PY" -L "$ZLEVEL" \
      | python3 "$SPLIT_PY" "$W/${side_tag}.zst" "$SPLIT_BYTES"
    pipe_rc=${PIPESTATUS[*]}
  else
    python3 "$HERE/backup_sqlite_hash.py" "$f" "$copy_hash" \
      | xz -T2 -3 \
      | python3 "$SPLIT_PY" "$W/${side_tag}.xz" "$SPLIT_BYTES"
    pipe_rc=${PIPESTATUS[*]}
  fi
  stream_rc=0
  for rc in $pipe_rc; do
    if [ "$rc" -ne 0 ]; then stream_rc=$rc; fi
  done
  set -e
  kill_watcher
  if ! check_floor_abort || [ "$stream_rc" -ne 0 ]; then
    log "FATAL: sidecar stream failed for $f (rc=$stream_rc)"
    rm -f "$W/${side_tag}".zst* "$W/${side_tag}".xz*
    exit 7
  fi
  read -r copy_bytes expected_sha < "$copy_hash"
  if [ "$USE_ZSTD" = 1 ]; then side_ext=zst; else side_ext=xz; fi
  # Verify decompress of the sidecar (no second unsplitted copy): first 8 bytes of zstd are a magic, just decode to /dev/null.
  watch_floor "sidecar verify $f"
  set +e
  cat "$W/${side_tag}.${side_ext}.part-"* | "${DEC[@]}" \
    | python3 "$HERE/backup_sqlite_hash.py" --verify "$copy_bytes" "$expected_sha"
  ver_rc=$?
  set -e
  kill_watcher
  if ! check_floor_abort || [ "$ver_rc" -ne 0 ]; then
    log "FATAL: sidecar $f failed decompress test (rc=$ver_rc)"; rm -f "$W/${side_tag}.${side_ext}"*; exit 6
  fi
  side_bytes=$(python3 -c "import os,glob; print(sum(os.path.getsize(p) for p in glob.glob('$W/${side_tag}.${side_ext}.part-*')))")
  log "sidecar ok: ${side_tag}.${side_ext} $side_bytes bytes (uncompressed copy $copy_bytes); free=$(avail_bytes)"
  SIDECAR_OK+=("$f|$side_tag.$side_ext|$copy_bytes|$side_bytes")
done
rm -rf "$ST"

# 7) Final external manifest (the in-tar manifest is preliminary; sidecars finish after it is sealed).
MAN=$W/$TAG.BACKUP_MANIFEST.txt
{
  echo "mode: $MODE"
  echo "date: $D"
  [ "$MODE" = incr ] && echo "base_full: $NAME-$FULL_DATE-full (files newer than $(date -d @"$FULL_EPOCH" '+%F %T %Z'))"
  echo "disk_floor_bytes: $FLOOR_BYTES"
  echo "main_archive: $TAG.$EXT  $MAIN_BYTES bytes"
  echo "in_tar_dbs:"
  if [ ${#INTAR_DBS[@]} -eq 0 ]; then echo "  (none)"; else
    for f in "${INTAR_DBS[@]}"; do echo "  $f"; done
  fi
  echo "sidecars:"
  if [ ${#SIDECAR_OK[@]} -eq 0 ]; then echo "  (none)"; else
    for row in "${SIDECAR_OK[@]}"; do
      IFS='|' read -r f name uncomp comp <<<"$row"
      echo "  $f  $name  uncompressed_copy=$uncomp  compressed_parts=$comp"
    done
  fi
  echo "skipped_dbs:"
  if [ ${#SIDECAR_SKIP[@]} -eq 0 ]; then echo "  (none)"; else
    for row in "${SIDECAR_SKIP[@]}"; do echo "  $row"; done
  fi
  echo "restore: extract $TAG.$EXT (cat parts | zst.py -d | tar -x), then for each sidecar S decompress to the path listed above (cat S.part-* | zst.py -d > master-betting/<path>). Then apply the newest incr the same way on top of the full. See docs/REBUILD.md."
} > "$MAN"

# Mandatory DBs must be present in the main tar or as a completed sidecar for a full to count as complete.
missing_mandatory=0
for p in data/snapshots.db data/master.db; do
  present=0
  for f in "${INTAR_DBS[@]+"${INTAR_DBS[@]}"}"; do [ "$f" = "./$p" ] || [ "$f" = "$p" ] && present=1; done
  for row in "${SIDECAR_OK[@]+"${SIDECAR_OK[@]}"}"; do
    f=${row%%|*}
    [ "$f" = "./$p" ] || [ "$f" = "$p" ] && present=1
  done
  if [ "$present" != 1 ]; then
    log "mandatory $p was not included (skipped or failed)"
    missing_mandatory=1
  fi
done

# last_full is only advanced when a FULL actually completed with both mandatory DBs.
if [ "$MODE" = full ] && [ "$missing_mandatory" = 0 ]; then
  echo "$RUN_START $D" > "$STATE/last_full"
  log "updated last_full -> $D"
else
  log "last_full unchanged ($(cat "$STATE/last_full" 2>/dev/null || echo none)); mode=$MODE missing_mandatory=$missing_mandatory"
fi
# Only record pm.db inclusion if it actually landed in this archive.
PM_LANDED=0
for f in "${INTAR_DBS[@]+"${INTAR_DBS[@]}"}"; do [ "$f" = ./data/pm.db ] && PM_LANDED=1; done
for row in "${SIDECAR_OK[@]+"${SIDECAR_OK[@]}"}"; do f=${row%%|*}; [ "$f" = ./data/pm.db ] && PM_LANDED=1; done
[ "$PM_LANDED" = 1 ] && echo "$PM_SIG $(date -d "$D" +%s)" > "$STATE/pm_db"

cp "$APP/docs/REBUILD.md" "$W/REBUILD.md" 2>/dev/null || true
log "done: $TAG.$EXT $MAIN_BYTES bytes in $(ls "$W/$TAG.$EXT.part-"* | wc -l) parts (mode=$MODE pm.db included=$PM_LANDED sidecars=${#SIDECAR_OK[@]} skipped=${#SIDECAR_SKIP[@]})"
log "next: upload parts + sha256 + sidecar parts + $MAN; update Drive Doc from $W/REBUILD.md; prune Drive to 14 nights"
COMPLETED=1
if [ "$missing_mandatory" = 1 ]; then
  log "INCOMPLETE full: mandatory DB missing; artifacts that fit were written. exit 4"
  exit 4
fi
exit 0
