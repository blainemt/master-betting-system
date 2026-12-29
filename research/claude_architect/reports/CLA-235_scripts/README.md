# CLA-235 prototype: self-created share of all shot attempts (catalog NBA-08)

Run from the repo root. Read-only on `data/` and on other reports' extracts; writes only into this folder. No SQLite, parquet or network source was opened. Built 2026-12-27.

## What ran and what did not

- `python3 -c "print(1)"` was refused at the start of the session. Every number in the report came from **inline single-line `jq` programs**. Those programs are saved here as `.jq` files (bodies as run).
- `jq -f` is also refused in this runner, so the saved `.jq` files were executed by pasting their text inline, not by file. In a normal shell run a stage as `jq -s -c "$(cat defs_features.jq defs_ladder.jq defs_names.jq stage6_shadow_feed.jq)" <inputs>`.
- `self_created_share.py` and `test_self_created_share.py` are a port of the jq stages and **have never been executed**. Run `python3 -m unittest test_self_created_share -v` in this folder first. The tests compare the port with the jq outputs under `tests/`.
- The Dec 27 feed was written at 14:30:49 UTC with a `feats` that did not yet carry `m5` and `min5`. Neither field is written to the feed, so the file equals what the saved program produces.

## Stages

| Stage | Program | Input | Output | Rows |
|---|---|---|---|---:|
| 1 | `stage1_shots_box.jq` (`jq -c`, one summary per input) | `cat data/raw/nba_v2/summary/*.json` | `games235.jsonl` | 344 |
| 2 | `stage2_player_game.jq` (`jq -c`) | `games235.jsonl` | `pg235.jsonl` | 7,578 |
| 3 | `stage3_league_table.jq` (`jq -s -c`) | `games235.jsonl` | `u235.json` | 49 dates + final |
| 4 | `defs_features.jq` + `stage4_features_replay.jq` (`jq -s -c`) | `u235.json pg235.jsonl` | `feat235.jsonl` | 2,862 |
| 5 | `defs_ladder.jq` + `stage5_ladder_replay.jq` (`jq -s -c`) | `feat235.jsonl ladder_weights.json` + `CLA-145_scripts/oof_floor.jsonl oof_ceil.jsonl` | `wf235.jsonl` | 61,831 |
| 6 | all three defs + `stage6_shadow_feed.jq` (`jq -s -c`) | `pg235.jsonl u235.json ladder_weights.json data/predictions/nba_<slate>.json data/raw/nba_v2/scoreboard/<slate and 7 days before>.json` | `shadow_nba08_<slate>.jsonl` | 424 |
| 7 | all three defs + `stage7_forward_day.jq` (`jq -s -c`) | `pg235.jsonl u235.json ladder_weights.json fwd_dec26_raw.jsonl` | `fwd_dec26.jsonl` | 118 |
| 8 | `defs_ladder.jq` + `r4`/`r2` + `stage8_leg_view.jq` (`jq -s -c`) | feed rows + `ladder_weights.json` | `tests/expected_leg_views.jsonl` | 9 |

`ladder_weights.json` holds the CLA-145 fold weights (`folds`, keyed `floor|1` .. `ceil|4`) and the final fold (`final`, fit on dates through 2026-12-15). Arms: `w0` base (8 weights), `w2` base + twin (9 weights).

`fwd_dec26_raw.jsonl` (1,443 ticket-legs):

```
grep -h "leg_grades" data/real_kalshi_combos.jsonl | grep "26DEC26" | jq -c 'select(.row_type == "leg_grades") | .graded_at as $g | (.ticker // .ref_id) as $tk | (.legs // [])[] | select((.market_ticker // "") | test("^KXNBA(PTS|3PT)(PROT)?-26DEC26")) | select(.outcome == "hit" or .outcome == "miss") | {tkr: .market_ticker, side: (.side | ascii_downcase), ask: .side_ask, pcal: .p_cal, mp: .model_p, y: (if .outcome == "hit" then 1 else 0 end), act: (.expiration_value | tonumber? // null), tk: $tk, gr: $g}'
```

To run another slate change the `$slate` constant in stage 6, the predictions file and the scoreboard glob.

## Scoring outputs

| File | Program | Content |
|---|---|---|
| `wf235_scores.json` | `score_wf.jq` on `wf235.jsonl` | parity, 90%+ calibration by region, rung set, bucket, fold, tier; drift groups on stacked rungs; breakout counts |
| `drift_checks.json` | `score_drift.jq` on `feat235.jsonl wf235.jsonl` | role drift on one rung per player-game: groups, folds, form strata, regressions |
| `drift_real_legs.json` | `score_small_passes.md` | role drift on real Kalshi legs against the ask |
| `tier_one_row.json` | `score_small_passes.md` | creation tiers on one rung per player-game |
| `dabble_points_check.json` | `score_small_passes.md` | graded Dabble NBA points legs |
| forward-day tables | `score_forward_and_real_legs.jq` on `fwd_dec26.jsonl`, pooled table in `score_small_passes.md` | Dec 26 legs by market, side, tier; ladder against the ask |

## Parity checks against CLA-145 (all run)

- Shot arrays identical in 344 of 344 games (60,595 shot rows, 332 of them heaves or rows with no shooter).
- `pg235` vs `pg145`: 7,578 rows, 0 rows with any difference over 27 fields. Play-by-play attempts equal box FGA on 7,548 rows, within one on 7,577.
- `u235.dates` equals `u145` on all 49 dates.
- `feat235` vs `feat145`: 2,862 of 2,862 rows matched, largest absolute difference 0 over 28 fields.
- `wf235` vs the CLA-145 out-of-fold files: 12,000 of 12,000 rows at rungs 5 to 40, largest absolute difference 0 for both arms.

## Tests (`tests/`)

| File | Made by | Use |
|---|---|---|
| `fixture_summary_game.json` | hand | synthetic two-period game in ESPN summary layout |
| `expected_stage1_fixture.json`, `expected_stage2_fixture.jsonl` | stages 1 and 2 on the fixture | extraction golden values (also derived by hand in the report) |
| `fixture_pg.jsonl` | filter of `pg235.jsonl` | history rows for seven real players (113 rows) |
| `fixture_u.json` | trim of `u235.json` | league table for 2026-12-16 and the final table |
| `expected_features.jsonl` | defs + a loop over four players and two slates | full-precision features, tier, nine rungs, next-game miss tag |
| `fixture_slate.json` | feed rows + predictions file | normalised slate inputs for eight players |
| `expected_shadow_rows.jsonl` | filter of the real feed | eight rows covering five statuses |
| `expected_leg_views.jsonl` | stage 8 | nine made-up legs with their expected leg views |

## Traps met

- The summary folder has no games for Nov 18 to 30 and almost none after Dec 21, so every Dec 27 row is `STALE_HISTORY` (2 to 67 days since the player's last game on disk).
- A history-only ladder cannot see the injury report: 25 of 155 floor rungs rated 0.90+ on Dec 27 belong to players listed Out. The leg view adds `PLAYER_LISTED_OUT`; the production probability rules.
- Stacking several rungs per player-game inflated a flag contrast from z = 0.6 to z = 3. Score any player-level flag on one rung per player-game.
- One Bash command above roughly 20,000 characters is refused by the runner; a 14,000-character single-line program runs.
- `leg_grades` rows carry no placement time, so Dec 26 legs could not be checked against tip-off.
