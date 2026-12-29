# CLA-241 prototype: NHL-03 arena shots-on-goal factor (shadow feed and post-mortem)

Built 2026-12-27 (PT). Shadow and post-mortem only: nothing here places, sizes, vetoes or re-prices a leg. Files in, JSONL out; no SQLite, no parquet, no network, no production import. Implements the specification in `../cla-151_walk_forward_validation_arena_official_scorer_sog_bias.md` (CLA-151, section 11), with the three corrections listed in section 4 of the CLA-241 report.

## What ran and what did not

- **Ran:** the four stage programs (`stage1_games.jq` to `stage4_postmortem.jq`) on the real files and on the fixtures in `tests/`, and the six analysis programs (`an_*.jq`). Every number in the report comes from them. The runner refuses `jq -f`, so each program was run by pasting its one-line body inline; the `.jq` files are those bodies. They contain no apostrophes and no comment lines.
- **Did not run:** `arena_sog_shadow.py` and `test_arena_sog_shadow.py`. Every `python3` form was refused in this session. The port mirrors the jq stages and its tests assert equality with the jq outputs in `tests/expected_*.jsonl`. Run the tests before any other use:

```
cd research/claude_architect/reports/CLA-241_scripts
python3 -m unittest test_arena_sog_shadow -v
```

## Pipeline

| Stage | Program | Input | Output |
|---|---|---|---|
| 1 | `stage1_games.jq` (`jq -c -n`) | the three goalie game logs + `data/raw/nhl_box/*.json` | `g241.jsonl`: one line per regular-season game |
| 2 | `stage2_state.jq` (`jq -s -c`) | `g241.jsonl` + `neutral_sites.json` + a one-line file `{"cutoff": "YYYY-MM-DD"}` | `state241_<cutoff>.jsonl`: 1 `league` row + 1 `rink` row per team; only games dated before the cutoff |
| 3 | `stage3_shadow.jq` (`jq -s -c`) | state + `neutral_sites.json` + `data/predictions/nhl_<slate>.json` + schedule files | `shadow_nhl03_<slate>.jsonl`, schema `cla241.nhl03.v1` |
| 4 | `stage4_postmortem.jq` (`jq -s -c`) | state + shadow feed + box files of the settled games | `postmortem_nhl03_<slate>.jsonl`, schema `cla241.nhl03.pm.v1` |

Commands as run (repo root; `S` = this folder; `<stageN>` = the body of the matching `.jq` file in single quotes):

```
cat research/nhl/goalie_features_cache/goalie_games_20242025.json research/nhl/goalie_features_cache/goalie_games_20252026.json research/nhl/goalie_features_cache/goalie_games_20262027.json data/raw/nhl_box/*.json | jq -c -n '<stage1>' > S/g241.jsonl
cat S/g241.jsonl S/neutral_sites.json S/tests/cutoff_20261227.json | jq -s -c '<stage2>' > S/state241_20261227.jsonl
cat S/state241_20261227.jsonl S/neutral_sites.json data/predictions/nhl_2026-12-27.json data/raw/nhl_v2/schedule/2026-12-2*.json | jq -s -c '<stage3>' > S/shadow_nhl03_20261227.jsonl
cat S/state241_20261226.jsonl S/shadow_nhl03_20261226.jsonl data/raw/nhl_box/202602060[1-9].json data/raw/nhl_box/202602061[01].json | jq -s -c '<stage4>' > S/postmortem_nhl03_20261226.jsonl
```

Python equivalents (unexecuted):

```
python3 arena_sog_shadow.py games --goalie-logs <three json files> --boxes data/raw/nhl_box/*.json > g.jsonl
python3 arena_sog_shadow.py state --games g.jsonl --neutral neutral_sites.json --cutoff 2026-12-27 > state.jsonl
python3 arena_sog_shadow.py shadow --state state.jsonl --neutral neutral_sites.json --pred data/predictions/nhl_2026-12-27.json --schedule data/raw/nhl_v2/schedule/2026-12-2*.json > shadow.jsonl
python3 arena_sog_shadow.py postmortem --state state.jsonl --shadow shadow.jsonl --boxes <box files> > pm.jsonl
```

Check the port's own `--help` for the exact argument names before relying on the lines above.

## Files

| File | Rows | Content |
|---|---:|---|
| `g241.jsonl` | 3,235 | `g`, `s` (season start year), `d`, `H`, `A`, `sh`/`sa` (home/away shots on goal), `src` (`goalie_log` 3,224, `box` 11). Identical to `../CLA-151_scripts/g3.jsonl` on its 3,224 games |
| `neutral_sites.json` | 6 ids | Neutral-site games of 2026-27, including the Dec 31 outdoor game the schedule flags |
| `state241_20261223.jsonl` | 33 | State at cutoff Dec 23 (parity with CLA-151's Dec 22 table) |
| `state241_20261226.jsonl`, `state241_20261227.jsonl` | 33 each | State for the Dec 26 and Dec 27 slates |
| `shadow_nhl03_20261227.jsonl` | 323 | Tonight's feed, 41 top-level keys |
| `shadow_nhl03_20261226.jsonl` | 491 | Dec 26 feed |
| `shadow_nhl03_20261228_prelim.jsonl` | 309 | Dec 28 feed built on the Dec 27 state; the 46 rows of EDM at WSH carry `ARENA_STALE_STATE` because EDM also plays Dec 27. Regenerate after the Dec 27 games |
| `arena_sog_shadow.py`, `test_arena_sog_shadow.py` | 854, 623 lines | Python port and 38 unittest methods; unexecuted. Known places it may differ from jq: last-digit float parity at a band edge, tilt at zero for a distribution that does not sum to exactly 1, and three error cases where Python is lenient (empty game set raises `ValueError`, a box without skater lists is empty, a missing `bucket_cut` falls back to 0.008) |
| `postmortem_nhl03_20261226.jsonl` | 491 | Dec 26 graded (395 `GRADED`, 96 `DNP`) |
| `res_parity_49slates.json` | | Output of `an_parity_49slates.jq` on `../CLA-151_scripts/sk.jsonl` (report 8.2, 9.1, 9.2) |
| `res_flag_walkforward.json` | | Output of `an_flag_walkforward.jq` on `sk.jsonl` + the Dec 26 post-mortem (report 9.2) |
| `res_flag_robustness.json` | | Output of `an_flag_robustness.jq` on `sk.jsonl` (report 9.3) |
| `res_host_vs_own_rink.json` | | Output of `an_host_vs_own_rink.jq` on `sk.jsonl` (report 9.4) |
| `res_fwd_dec26.json` | | Output of `an_fwd_summary.jq` on the Dec 26 post-mortem (report 9.5, 9.6) |
| `forecast_gen_times.jsonl` | 52 | `date` and `generated` stamp of each `data/predictions/nhl_<date>.json` (`cat … \| jq -c '{date, generated}'`) |
| `game_start_times.jsonl` | 600 | `id` and `st` (start time) from `research/nhl/cos050_cos051_2026-12-22/phys/box/*.json` |
| `res_pregame_only.json` | | Output of `an_pregame_only.jq` on the two files above + `sk.jsonl` (`cat … \| jq -s -c`): the tilt and flag results on skater-games whose forecast stamp precedes puck drop (report 9.7) |
| `tests/fixture_*` | | Synthetic league (AAA high rink, BBB low rink, CCC flat, DDD thin), a slate of ten players, a schedule with a neutral game, a postponed game and an unlogged earlier game, two boxes, a goalie log |
| `tests/expected_*.jsonl` | 3, 5, 5, 9, 9, 9 | jq outputs on the fixtures: games, state, state with a late cutoff, shadow, shadow under the leak guard, post-mortem. Shadow goldens have `generated_at_utc` removed |
| `tests/cutoff_2026122{3,6,7}.json` | | One-line cutoff files |

## Checks that ran

- Stage 1 against `../CLA-151_scripts/g3.jsonl`: 0 mismatches in `d`, `H`, `A`, `sh`, `sa` over 3,224 games.
- Stage 2 at cutoff Dec 23 against `../CLA-151_scripts/arena_table_asof_2026-12-22.json`: maximum absolute difference 0 in `e82` and `e200`; `nh` and `nr` equal for all 32 rinks.
- Tilt on the 49 scored slates: floors 1,039 legs, hit 93.26%, paired Brier change +0.000093 ± 0.000043 (own form, K = 82), as in CLA-151 table 7.2. Ceiling and all-rung leg counts are four lower than CLA-151 because rungs at or beyond the length of the distribution are not emitted.
- Leak guard (fixture, cutoff one day after the slate): 8 rows `LEAK_GUARD` and 1 `NO_SCHEDULE`; every arena term 0, bucket `na`, no shadow flag.

## Analysis methods

- **Clustered mean and SE** (`cs`): mean of a per-leg quantity; SE `sqrt(G/(G-1) * sum_d (sum_{i in d} (x_i - mean))^2) / n` over `G` slate dates.
- **High-minus-low gap** (`gap`): difference of bucket hit rates; cluster score per date (or per home rink) `sum_high (h - m_high)/n_high - sum_low (h - m_low)/n_low`; SE `sqrt(G/(G-1) * sum scores^2)`.
- **Expanding haircut**: for slate `d` with at least 300 flagged and 300 unflagged 90–95% ceiling legs on earlier dates, `delta = mean(hit - p | flagged, earlier) - mean(hit - p | unflagged, earlier)`; flagged legs on `d` get `clip(p + delta, 0.01, 0.99)`; paired Brier difference through `cs`.
- **Host versus own rink** (`ols2`): OLS of the outcome on the home team's and the visiting team's K = 82 factors with an intercept; date-clustered sandwich errors. Ceiling outcome: hit minus production probability. Shot outcome: actual minus expected SOG on `factor * expected SOG`, so the coefficient is an elasticity.

## Traps met

- A bucket cut of ±0.008 means different things at K = 82 and K = 200 (5,855 against 3,182 skater-games in the outer buckets on the 49 slates). The feed's `arena_bucket` uses the K = 82 own form because every CLA-151 bucket result did.
- The production distribution sums to slightly under 1. The tilt preserves that total so that a zero arena term returns the production probability exactly.
- The forecast lists season roster candidates; 96 of 491 on Dec 26 did not dress. Stage 4 marks them `DNP` (ice time 0 or absent from the box).
- The goalie log ends at the last cache refresh (Dec 22 here); later games come from box team totals, a slightly different shot definition. `src` records which.
- A schedule file covers one week from its own date. Pass the files of the preceding days too, or `team_games_missing` cannot see unlogged games.
- Runner: a `ls … | grep -E "py$"` pipe and several `echo … > file` commands joined with `&&` were refused; write small files with the file tool and keep `$` anchors out of grep patterns.
