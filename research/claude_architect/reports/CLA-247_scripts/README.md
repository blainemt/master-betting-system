# CLA-247 prototype: NHL-09 offensive-zone start index (shadow feed, leg annotation, post-mortem)

Built 2026-12-27 (PT). Shadow, annotation and post-mortem only: nothing here places, sizes, vetoes or re-prices a leg. Files in, JSONL out; no SQLite, no parquet, no network, no production import. Implements the specification in `../cla-157_walk_forward_validation_offensive_zone_start.md` (section 10) with the seven corrections listed in section 11 of `../cla-247_implementation_prototype_offensive_zone_start.md`.

## What ran and what did not

- **Ran:** the five stage programs (`stage1_faceoffs.jq` … `stage5_leg_annotate.jq`) on the real files, stages 1–5 on the fixtures in `tests/`, and the analysis programs in `analysis_programs.md`. Every number in the report comes from them. The runner refuses `jq -f`, so each program was run by pasting its one-line body inline; the `.jq` files are those bodies. They contain no apostrophes and no comment lines.
- **Did not run:** `ozs_shadow.py` and `test_ozs_shadow.py`. Every `python3` form was refused in this session. The port mirrors the jq stages and its tests assert equality with the jq outputs in `tests/expected_*.jsonl`. Run the tests before any other use:

```
cd research/claude_architect/reports/CLA-247_scripts
python3 -m unittest test_ozs_shadow -v
```

## Pipeline

| Stage | Program | Invocation | Input | Output |
|---|---|---|---|---|
| 0 | below | `jq -R -c` | MoneyPuck 2025 skater CSV | `prior_2025.jsonl` |
| 1 | `stage1_faceoffs.jq` | `cat pbp/*.json \| jq -c` | league play-by-play files | one `cla247.nhl09.game.v1` row per game |
| 2 | `stage2_state.jq` | `cat … \| jq -s -c` | stage 1 rows + prior rows + `{"cutoff": "YYYY-MM-DD"}` | `cla247.nhl09.state.v1`: league row, skater rows, team rows |
| 3 | `stage3_shadow.jq` | `cat … \| jq -s -c` | state + forecast file + schedule files (+ optional `{"asof_utc": "…"}` for a fixed stamp) | `cla247.nhl09.v1`, one row per forecast skater |
| 4 | `stage4_postmortem.jq` | `cat … \| jq -s -c` | shadow rows + box files (+ optional stage 1 rows of the slate's games) | `cla247.nhl09.pm.v1` |
| 5 | `stage5_leg_annotate.jq` | `cat shadow legs \| jq -c -n` (shadow rows first) | shadow rows + leg rows | `cla247.nhl09.leg.v1` |

Commands as run (repo root; `S` = this folder; `<stageN>` = the body of the matching `.jq` file in single quotes):

```
jq -R -c 'split(",") | select(.[5] == "5on5") | {src: "prior", p: (.[0]|tonumber), se: (.[1]|tonumber), pos: .[4], gp: (.[6]|tonumber), oz: (.[69]|tonumber), dz: (.[70]|tonumber), nz: (.[71]|tonumber)}' research/freebuff_runs/ext007_work/cache/moneypuck_skaters_2025.csv > S/prior_2025.jsonl
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '<stage1>' > S/fo247.jsonl
cat S/fo247.jsonl S/prior_2025.jsonl S/tests/cutoff_20261227.json | jq -s -c '<stage2>' > S/state247_20261227.jsonl
cat S/state247_20261227.jsonl data/predictions/nhl_2026-12-27.json data/raw/nhl_v2/schedule/2026-12-2[4567].json | jq -s -c '<stage3>' > S/shadow_nhl09_20261227.jsonl
cat S/shadow_nhl09_20261226.jsonl data/raw/nhl_box/202602060[1-9].json data/raw/nhl_box/202602061[01].json | jq -s -c '<stage4>' > S/postmortem_nhl09_20261226.jsonl
grep -h "KXNHLPTS-26DEC26" research/forward_tracker/log.jsonl | cat S/shadow_nhl09_20261226.jsonl - | jq -c -n '<stage5>' > S/legs_annot_nhl09_20261226.jsonl
```

The Dec 26 feed used `tests/cutoff_20261226.json` and schedule files `2026-12-2[456].json`. Pass the schedule files of the preceding days as well as the slate's: a schedule file covers one week from its own date, and `team_games_missing` can only see games that some file lists.

Python equivalents (unexecuted; check `--help` for exact argument names):

```
python3 ozs_shadow.py games <pbp files> > games.jsonl
python3 ozs_shadow.py state --games games.jsonl --prior prior_2025.jsonl --cutoff 2026-12-27 > state.jsonl
python3 ozs_shadow.py shadow --state state.jsonl --pred data/predictions/nhl_2026-12-27.json --schedule <schedule files> > shadow.jsonl
python3 ozs_shadow.py postmortem --shadow shadow.jsonl --boxes <box files> > pm.jsonl
```

## Files

See Appendix A of the report for the full table. In short: `fo247.jsonl` (600 games), `prior_2025.jsonl` (940), `state247_<cutoff>.jsonl` (1 + 1,019 + 32 rows), `shadow_nhl09_<slate>.jsonl` (45 keys per row), `postmortem_nhl09_20261226.jsonl` (29 keys), `legs_annot_nhl09_20261226.jsonl`, `placed_*_20261226.jsonl`, `idx247.jsonl` (as-of index replay for all 21,600 skater-games), `kl247_*.jsonl` (Kalshi legs with the index), `res_*.json` (analysis outputs), `tests/` (fixtures, goldens, cutoff files).

## Checks that ran

- Stage 1 against `../CLA-157_scripts/zs_games.jsonl`: 0 mismatches in seven per-skater counts over 20,988 skater-games and in team faceoff counts over 600 games. Stage 1 emits 612 more rows (dressed, never named), all zeros.
- Index replay against `../CLA-157_scripts/zs_idx.jsonl` (`i30`): r 0.9983, mean absolute difference 0.0041, tercile agreement 97.2% on 17,629 skater-games. The difference is the league-wide position mean (CLA-157 used the slate's skaters).
- Leak guard (fixture, cutoff after the slate): every row `LEAK_GUARD`, index null, counts zero, flags false.
- Dec 26 leg join: 299 of 299 tracker legs after accent folding (294 without).

## Analysis methods

- **Clustered mean and SE:** mean of a per-leg quantity `x`; `se = sqrt(G/(G-1) * sum_d (sum_{i in d} (x_i - mean))^2) / n` over `G` clusters (dates; games for the single Dec 26 slate).
- **Contrast of two groups:** difference of group means; cluster score `sum_a (x - m_a)/n_a - sum_b (x - m_b)/n_b`; `se = sqrt(G/(G-1) * sum scores^2)`.
- **Walk-forward haircut:** for date `d` with at least 30 flagged legs on earlier dates, `delta = mean(result - ask)` over those legs; flagged legs on `d` get `clip(ask + delta, 0.01, 0.99)`; paired Brier difference with date clusters.
- **Leg classes on production probabilities** (one leg per player-game): shots floor = highest rung with p ≥ 0.90; NO ceiling = lowest rung with p ≤ 0.10; points floor = points 1+ with p ≥ 0.55.
- **Real-leg scope:** NO side, ask ≥ 90c, ask minus bid under 5c, last tracker row logged before the start time; graded from box-score points; skaters with no ice time excluded.

## Traps met

- The faceoff `zoneCode` is from the winner's side; flip it for the other team, then again for an away skater.
- An object value in jq cannot hold a bare binary operator after a parenthesis (`key: (a) / 1000` fails to compile); wrap the whole value.
- Forecast name keys are ASCII; tracker and ledger names carry accents. Fold before joining.
- The forecast lists roster candidates (96 of 491 on Dec 26 did not dress). Stage 4 marks them `DNP`.
- The ledger's NHL legs use `market: "points"` and `line: 1.5`; the tracker uses `market: "player_points"` and `threshold: 2`. Stage 5 expects the tracker form; convert ledger legs first (`threshold = line + 0.5`).
- Stage 5 joins on name and team, then falls back to the name alone when it is unique in the feed. The `join` field says which path was used; `name_only` can cross a team mismatch. A row with neither `leg` nor `ticker` (a Dabble row) gets the id `:<side>`, so pass a `leg` id of your own.
- A production distribution shorter than the rung range would give a tail of 0 and a NO hook at p = 1. The v3 files carry 10 shots and 6 points cells, so rungs 1–6 and 1–3 are in range.
- Runner: `jq --version` chained after other commands, and `python3 -c`, were refused; `jq -n -c '{…}' > file` chained with `&&` worked for one-line fixture files.
