#!/usr/bin/env bash
# Start Datasette on the clean betting database.
# Order: $CLEAN_DB_PATH, the live box copy, a file next to this script, a db_snapshots LFS snapshot
# named like research__clean_db__betting_clean.db.zst, a GitHub release tagged clean-db.
# With none of those it builds a reduced DB from the ledgers and smaller snapshots in the repo
# (REBUILD=1 forces that again, UNPACK_ALL=1 also unpacks the multi-GB snapshots).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
WORK="${CLEAN_DB_WORK:-/tmp/clean_db_viewer}"
PORT="${PORT:-8001}"
SNAP="$ROOT/db_snapshots"
mkdir -p "$WORK/overlay"
DB=""
is_real() { [ -s "$1" ] && ! head -c 40 "$1" | grep -aq 'git-lfs.github.com'; }
unpack() {
  if is_real "$1.zst"; then zstd -d -q -f "$1.zst" -o "$2"
  elif is_real "$1.zst.part-00"; then cat "$1".zst.part-* | zstd -d -q -c > "$2.part" && mv "$2.part" "$2"
  else return 1; fi
}
for c in "${CLEAN_DB_PATH:-}" /var/tmp/clean_db/betting_clean.db "$HERE/betting_clean.db" "$SNAP/betting_clean.db"; do
  if [ -n "$c" ] && is_real "$c"; then DB="$c"; break; fi
done
if [ -z "$DB" ] && [ -d "$SNAP" ]; then
  for p in "$SNAP"/*betting_clean*.zst*; do
    [ -e "$p" ] || continue
    if [ -s "$WORK/betting_clean.db" ] || unpack "${p%%.zst*}" "$WORK/betting_clean.db"; then DB="$WORK/betting_clean.db"; break; fi
  done
fi
if [ -z "$DB" ] && command -v gh >/dev/null; then
  mkdir -p "$WORK/dl"
  if (cd "$ROOT" && gh release download clean-db -p 'betting_clean.db.zst' -D "$WORK/dl" --clobber >/dev/null 2>&1); then
    unpack "$WORK/dl/betting_clean.db" "$WORK/betting_clean.db" && DB="$WORK/betting_clean.db"
  fi
fi
if [ -z "$DB" ]; then
  DB="$WORK/built/betting_clean.db"
  if [ ! -s "$DB" ] || [ "${REBUILD:-0}" = 1 ]; then
    # Unpack the smaller source snapshots when present. UNPACK_ALL=1 adds the multi-GB ones.
    LIST="data/game_lines.db research/offfeed_edges/data/offfeed.db data/odds_hist.db data/odds_api_historical/checkpoint.sqlite"
    if [ "${UNPACK_ALL:-0}" = 1 ]; then LIST="$LIST data/master.db data/snapshots.db data/pm.db"; fi
    for rel in $LIST; do
      if [ -e "$ROOT/$rel" ] || [ -e "$WORK/overlay/$rel" ]; then continue; fi
      mkdir -p "$WORK/overlay/$(dirname "$rel")"
      unpack "$SNAP/$(echo "$rel" | sed 's#/#__#g')" "$WORK/overlay/$rel" || true
    done
    python3 "$HERE/build_clean_db.py" --root "$ROOT" --overlay "$WORK/overlay" --out "$DB"
  fi
fi
DS="$(command -v datasette || echo /var/tmp/clean_db/venv-ds/bin/datasette)"
HOST=127.0.0.1
if [ "${CODESPACES:-}" = true ]; then HOST=0.0.0.0; fi   # Codespaces ports are private by default
echo "Serving $DB on port $PORT"
exec "$DS" serve -i "$DB" -m "$HERE/datasette_metadata.yml" -h "$HOST" -p "$PORT" \
  --setting sql_time_limit_ms 5000 --setting max_returned_rows 2000 --setting facet_time_limit_ms 1000
