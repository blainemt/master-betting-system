# No-new-data guard (model_continuous supervisor)

Added December 3, 2026 after coaching review: rounds 454–469 (then 470) scored 0 new real-Kalshi comparisons because the supervisor kept launching Codex rounds on unchanged settled inputs.

## Behavior

Before each launch, `research/model_continuous/supervisor.sh` builds a sha256 manifest of the scoreable settled-grade and results files listed below. It compares that hash to the value stored in `research/model_continuous/no_new_data_state` after the last round that scored 0 new comparisons.

- If the hash is unchanged and the last stored score was 0: log `NO_NEW_DATA skip` and sleep 3 hours instead of launching.
- If the hash changed, or the last stored round scored a positive "newly scored" count (the skip hash is cleared): launch as before.
- Parse failure is fail-open: if a REPORT has no parseable scored count, the supervisor logs that and does not store a 0-score hash, so the next iteration launches.
- `no_new_data_state` is a runtime file and is not committed.

After a finished 0-score round the supervisor still also sleeps 1800s, then the 3-hour guard applies on the next loop if inputs have not changed.

## Paths hashed

Regular files contribute `size + sha256` (content-addressed; a rewrite of identical bytes is not new data). `freeze_*` directory entries and any `*.db` / `*.sqlite*` files contribute `size + mtime` only; database contents are never hashed.

- `research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/grades.jsonl` — CURRENT 6 settled grades, the fingerprint rounds 440/468/470 actually checked
- `data/real_kalshi_combos.jsonl` — ticket and settlement log
- `research/mass_search/data/k_legs.parquet`
- `research/mass_search/data/g_lines.parquet`
- `research/mass_search/data/inputs_fingerprint.txt`
- `research/forward_tracker/results.jsonl` — settled tracker results, not the live quote log
- `research/strategy_lab/real_legs_graded.json`
- `research/strategy_lab/chalk_capture/data/settled.jsonl`
- `research/strategy_lab/exp131_nhl_points_yes_forward_data/graded.jsonl`
- one-level listings of `research/model_continuous/freeze_*` capture directories

## Paths intentionally not hashed

These change without creating a newly scoreable comparison, or would unseal a closed look:

- `.../nba_gamelines/round_6/forecasts.jsonl` — round 468: forecast fingerprint can change with 0 new grades
- `research/model_continuous/quote_time_log/log/*` and `research/forward_tracker/log.jsonl` — live captures update throughout the day
- `research/model_continuous/round_450/data`, `research/ncaab/capture`, `research/cbb_track_*/shadow`, and `data/cbb` — round 450 stays sealed until about December 14, 2026 (at least 14 Pacific dates). The earlier "score after December 3 finals" ask was retracted December 3 by Blaine's coaching relay.

Tests: `research/codex_manager/nodata_guard/test_guard.sh`.
