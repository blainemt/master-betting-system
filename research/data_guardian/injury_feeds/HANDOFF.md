# Handoff: NCAAB & MLB Injury Feeds into `snapshots.db`

## Summary
- **Problem:** `data/snapshots.db` table `injury_snapshot` currently has 0 rows for `ncaab` and 0 rows for `mlb` because `recorder/sources.py` only iterates over `SPORTS = {'nba', 'nfl', 'nhl'}`, and ESPN's `mens-college-basketball/injuries` endpoint returns `{"injuries": []}`.
- **Priority 1 (NCAAB):** Action Network (`https://www.actionnetwork.com/ncaab/injury-report`, structured `__NEXT_DATA__` JSON) provides live NCAAB injuries with full player/team names and UTC `updated_at` report timestamps. Already captured for the Dec 31 slate into `data/_guardian_backfill/2026-12-30/ncaab_injuries/` (167 active rows across 95 teams; 20/94 Dec 31 playing teams, 14/47 games).
- **Priority 2 (MLB):** MLB StatsAPI (`https://statsapi.mlb.com/api/v1/transactions?startDate=...&endDate=...&sportId=1`) provides dated IL placements, transfers, leaves, suspensions, and activations. Strictly as-of 2025–2026 history (`as_of_date = max(tx_date, effective_date)`, no retroactive lookahead) is backfilled into `data/_guardian_backfill/2026-12-30/mlb_injuries/` (3,955 rows, 1,054 players, `2025-02-11` to `2026-11-02`).

## Files Authored (Committed via `git commit --only`)
- `research/data_guardian/injury_feeds/proposed_injury_pipeline.patch` — minimal patch to `recorder/sources.py` and `recorder/run.py` adding `ncaab_injuries()` and `mlb_injuries()` on a 2-hour periodic injury sweep (`injury:YYYY-MM-DD:H{00..22}`, plus `--force-now`). Leaves `SPORTS = {'nba', 'nfl', 'nhl'}` untouched so Kalshi/scoreboard/direct-book loops are unaffected.
- `research/data_guardian/injury_feeds/capture_ncaab_injuries.py` — standalone forward NCAAB capture + ESPN slate coverage verifier.
- `research/data_guardian/injury_feeds/capture_mlb_injuries.py` — standalone MLB as-of backfill (`--mode backfill`) and in-season forward capture (`--mode forward`).
- `research/data_guardian/injury_feeds/HANDOFF.md` — this handoff.

## Backfill Artifacts (Untracked under `data/_guardian_backfill/2026-12-30/`)
- `data/_guardian_backfill/2026-12-30/ncaab_injuries/`:
  - `ncaab_injuries_2026-12-31.jsonl`, `ncaab_injuries_2026-12-31.csv`, `coverage_2026-12-31.json`, `raw_actionnetwork_ncaab_*.json`, `manifest.json`
- `data/_guardian_backfill/2026-12-30/mlb_injuries/`:
  - `mlb_injuries_2025_2026_backfill.jsonl`, `mlb_injuries_2025_2026_backfill.csv`, `mlb_injuries_2025_2026_backfill_asof_events.jsonl`, `manifest.json`

## Exact Apply, Restart & Verify Steps (for Bugs / Issues)

### 1. Apply the patch (Bugs)
```bash
cd /workspace/master-betting
git apply --check research/data_guardian/injury_feeds/proposed_injury_pipeline.patch
git apply research/data_guardian/injury_feeds/proposed_injury_pipeline.patch
python3 -m pytest -q tests/test_recorder.py
git commit --only recorder/sources.py recorder/run.py -m "recorder: add NCAAB (Action Network) and MLB (StatsAPI) injury_snapshot feeds"
```

### 2. Restart the live recorder daemon (Issues)
The live writer is `python3 -m recorder.run --loop` (currently PID 1736775). Restart it cleanly via its normal supervisor/launch procedure so the new code loads:
```bash
# Replace with normal recorder restart procedure (SIGTERM old PID, relaunch python3 -m recorder.run --loop)
```
On its very first 60-second cycle after restart, `recorder/run.py` will execute the current 2-hour `injury:YYYY-MM-DD:HXX` slot for both `ncaab` and `mlb` immediately (no need to wait for 8:00 AM PT).

### 3. Verify in `data/snapshots.db` (read-only)
```bash
python3 - <<'PY'
import sqlite3
conn = sqlite3.connect("file:data/snapshots.db?mode=ro", uri=True, timeout=10)
for r in conn.execute(
    "SELECT league, source, COUNT(*), MAX(fetched_at) "
    "FROM injury_snapshot GROUP BY league, source ORDER BY league, source"
):
    print(r)
for r in conn.execute(
    "SELECT league, source, slot, status, rows_added, error "
    "FROM snapshot_run WHERE league IN ('ncaab','mlb') ORDER BY id DESC LIMIT 10"
):
    print(r)
conn.close()
PY
```
Expected result:
- `('ncaab', 'Action Network injuries', ~167, '<recent UTC>')` in `injury_snapshot`, and `status='ok'` in `snapshot_run`.
- `('mlb', 'MLB StatsAPI transactions', ..., '<recent UTC>')` with `status='ok'` in `snapshot_run` (0 rows during offseason is normal; populates automatically once spring training IL moves start in Feb 2027).

### 4. Optional: Ingest 2025–2026 MLB Backfill
If downstream telemetry/model jobs need the 3,955 historical 2025–2026 MLB IL rows inside `snapshots.db` (rather than reading `data/_guardian_backfill/2026-12-30/mlb_injuries/mlb_injuries_2025_2026_backfill.jsonl` directly), Issues can append them via `recorder.storage.insert(c, 'injury_snapshot', ...)` using the existing `payload_hash` deduplication. Note: `report_time` carries the strict as-of date (`max(tx_date, effective_date)`).
