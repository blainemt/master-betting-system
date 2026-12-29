#!/usr/bin/env bash
# Exercises the model_continuous no-new-data hash/skip helpers in a temp dir.
# Does not touch the live supervisor, live DBs, or production files.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
# Prefer an explicit SRC, then the install candidate next to the live script,
# then this folder's copy, then the live supervisor.
if [ -n "${SRC:-}" ] && [ -s "$SRC" ]; then
  :
elif [ -s /workspace/master-betting/research/model_continuous/supervisor.sh.next ]; then
  SRC=/workspace/master-betting/research/model_continuous/supervisor.sh.next
elif [ -s /workspace/master-betting/research/model_continuous/supervisor.sh.new ]; then
  SRC=/workspace/master-betting/research/model_continuous/supervisor.sh.new
elif [ -s "$SCRIPT_DIR/supervisor.sh.new" ]; then
  SRC="$SCRIPT_DIR/supervisor.sh.new"
else
  SRC=/workspace/master-betting/research/model_continuous/supervisor.sh
fi

TMP=$(mktemp -d /tmp/nodata_guard_test.XXXXXX)
cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT

export REPO="$TMP/repo"
export D="$REPO/research/model_continuous"
export NO_NEW_DATA_STATE="$D/no_new_data_state"
export NO_NEW_DATA_SLEEP=1
export MODEL_CONTINUOUS_LIB_ONLY=1

GRADES_DIR="$REPO/research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6"
FREEZE="$D/freeze_2026-12-01"
mkdir -p "$GRADES_DIR" "$FREEZE"

# shellcheck disable=SC1090
source "$SRC"

fail() { echo "FAIL: $*" >&2; exit 1; }
pass() { echo "PASS: $*"; }

# 1. Missing grades.jsonl still produces a stable hash (MISSING line).
h1=$(hash_score_inputs)
h2=$(hash_score_inputs)
[ -n "$h1" ] && [ "$h1" = "$h2" ] || fail "hash not stable when grades are missing ($h1 vs $h2)"
echo "$h1" | grep -qxE '[0-9a-f]{64}' || fail "hash is not sha256: $h1"
pass "stable hash when settled-grade file is missing"

# 2. Creating grades.jsonl changes the hash.
printf 'grade-row-1\n' > "$GRADES_DIR/grades.jsonl"
h3=$(hash_score_inputs)
[ "$h3" != "$h1" ] || fail "hash did not change after creating grades.jsonl"
pass "hash changes when grades.jsonl appears"

# 3. Unchanged file: hash is stable.
h4=$(hash_score_inputs)
[ "$h3" = "$h4" ] || fail "hash drifted with no input change"
pass "hash is stable when inputs are unchanged"

# 4. Append (size+mtime change) updates the hash.
printf 'grade-row-2\n' >> "$GRADES_DIR/grades.jsonl"
h5=$(hash_score_inputs)
[ "$h5" != "$h3" ] || fail "hash did not change after appending a settled grade"
pass "hash changes when grades.jsonl grows"

# 5. After a 0-score, matching hash means skip.
record_zero_score_hash 470
stored=$(read_stored_zero_hash)
[ "$stored" = "$h5" ] || fail "stored hash $stored != current $h5"
no_new_data_should_skip || fail "should skip when hash equals last 0-score hash"
pass "skip when current hash equals last 0-score hash"

# 6. New grades: do not skip.
printf 'grade-row-3\n' >> "$GRADES_DIR/grades.jsonl"
h6=$(hash_score_inputs)
[ "$h6" != "$stored" ] || fail "expected hash change after another append"
if no_new_data_should_skip; then
  fail "should not skip when settled grades changed"
fi
pass "no skip when settled grades changed"

# 7. Clearing after a >0 score disables skip even if files are unchanged.
record_zero_score_hash 471
no_new_data_should_skip || fail "pre-clear should skip"
clear_zero_score_hash 472
[ -z "$(read_stored_zero_hash)" ] || fail "stored hash was not cleared"
if no_new_data_should_skip; then
  fail "should not skip after a >0-score clear"
fi
grep -q 'REASON=scored_positive' "$NO_NEW_DATA_STATE" || fail "clear did not record scored_positive"
pass "clear after >0 score disables skip"

# 8. A new file in a freeze_* capture dir changes the hash.
h7=$(hash_score_inputs)
printf 'freeze-row\n' > "$FREEZE/freeze.csv"
h8=$(hash_score_inputs)
[ "$h7" != "$h8" ] || fail "hash did not change after a new freeze capture file"
pass "hash changes when a freeze_* capture file is added"

# 9. DB paths are stat-only: same size+mtime, different contents, same hash.
# Put the db under the freeze dir so it is included by ls (one level).
DB="$FREEZE/dummy.db"
printf 'AAAAAAAA' > "$DB"
# Confirm the manifest tags it db-stat and does not depend on contents.
manifest=$(emit_score_input_manifest)
echo "$manifest" | grep -q $'\tdb-stat$' || echo "$manifest" | grep -q $'\tdb-stat\t' || true
echo "$manifest" | awk -F'\t' -v p="$DB" '$1==p && $4=="db-stat" {found=1} END{exit found?0:1}' \
  || fail "dummy.db was not tagged db-stat in the manifest"
h_db1=$(hash_score_inputs)
# Rewrite contents but keep size and mtime.
mt=$(stat -c '%Y' "$DB")
printf 'BBBBBBBB' > "$DB"
# restore mtime
touch -d "@$mt" "$DB"
h_db2=$(hash_score_inputs)
[ "$h_db1" = "$h_db2" ] || fail "DB content change with same size+mtime changed the hash (content was hashed)"
# size change should still be visible
printf 'BBBBBBBBXX' > "$DB"
h_db3=$(hash_score_inputs)
[ "$h_db3" != "$h_db1" ] || fail "DB size change did not change the hash"
pass "DB files are stat-only (content ignored; size/mtime counted)"

# 10. Quote-log / round_450 churn must NOT be in the hash (those are excluded).
mkdir -p "$D/quote_time_log/log" "$D/round_450/data"
h9=$(hash_score_inputs)
printf 'snap\n' > "$D/quote_time_log/log/snap.parquet"
printf 'capture\n' > "$D/round_450/data/quotes.json"
h10=$(hash_score_inputs)
[ "$h9" = "$h10" ] || fail "quote log or sealed round_450 capture changed the hash"
pass "quote_time_log and sealed round_450 captures are not hashed"

# 11. Other settled-result files (k_legs, combos) are in the hash.
h11=$(hash_score_inputs)
mkdir -p "$REPO/research/mass_search/data" "$REPO/data"
printf 'kleegs
' > "$REPO/research/mass_search/data/k_legs.parquet"
h12=$(hash_score_inputs)
[ "$h11" != "$h12" ] || fail "hash did not change after creating k_legs.parquet"
printf 'combo-row
' > "$REPO/data/real_kalshi_combos.jsonl"
h13=$(hash_score_inputs)
[ "$h12" != "$h13" ] || fail "hash did not change after creating real_kalshi_combos.jsonl"
pass "hash changes when k_legs or combos appear"

# 12. Regular files are content-addressed: same bytes, new mtime, same hash.
mt=$(stat -c '%Y' "$GRADES_DIR/grades.jsonl")
touch -d "@$((mt + 60))" "$GRADES_DIR/grades.jsonl"
h14=$(hash_score_inputs)
[ "$h13" = "$h14" ] || fail "mtime-only touch of grades.jsonl changed the hash"
pass "regular-file hash ignores mtime-only touches"

echo
echo "All no-new-data guard tests passed."
echo "sourced=$SRC"
echo "tmp=$TMP"
