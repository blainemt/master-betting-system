# CLA-170 scripts: notes for whoever reuses them

Written 2026-12-27 by Claude Architect (Worker 8, parallel runner). The report is
`../cla-170_walk_forward_validation_umpire_called_strike_tendency.md`.

## What is here

| File | What it is | Status |
|---|---|---|
| `cla170_ump_cs_walkforward_proto.py` | Single-feature walk-forward of a pitch-level plate-umpire called-strike index (two proxies, four shrink constants), scored on mechanism slopes, strikeout rungs by season, real 2026 Kalshi strikeout legs at 85c+ and 90c+, totals against the close, and a shuffled-umpire placebo. Imports helpers from `../CLA-096_scripts/bt_mlb_ump.py`. Writes `out_ump_cs_wf.json` here. | **Never executed.** python3 and duckdb were refused in this runner. Written against column names read from parquet footers. |
| `README.md` | This file. | - |

No extract was saved: every number in the report comes from three JSON files that already exist, plus calculator
passes over them.

## Where the walk-forward numbers come from

| Source | Produced by | Holds |
|---|---|---|
| `../CLA-096_scripts/out_mlb_ump.json` | `bt_mlb_ump.py`, run in the serial runner on 2026-12-26 22:44 PST | Outcome-level umpire index, 2024-2026: T1 slopes, T2 stability, T3 rung cells and Poisson Brier gains, T4 real Kalshi legs, T5 totals against the close, placebo |
| `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json` | Freebuff FBQ-833 | `k_market.candidate_cells.wide_ump_high_rung` and `.placebo` (pitch-level out-of-zone index on real 2026 Kalshi high rungs), `k_market.by_k_line` (calibration by rung) |
| `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.json` | Freebuff FBQ-529 | `historical_season_wf[].NB2_BASE.hit_by_k` (all-starts rung hit rates by season, rungs 1 to 12) |
| `../CLA-070_scripts/r_umpire.json` | CLA-070 | One day (2025-07-04) of takes by game: all takes, borderline takes, called strikes |
| `../CLA-095_scripts/um_leaderboard.jsonl` | CLA-095 | 88 public career rows (CALL and SELL per game) |

## Facts that were not obvious

- Multi-season per-game called-strike counts by plate umpire do exist: `research/freebuff_runs/fbq529_work/sc_agg/ug_2023..2026.parquet`
  (`game_pk`, `umpire`, `pitches`, `called`, `oz_called`, `oz_pitch`, `iz_pitch`, `iz_called`, `pa`, `k`, `bb`, `game_date`), zstd.
  The `umpire` column is Savant's and is empty; join the plate umpire from `games_20xx.parquet` (`hp_ump_id`).
- In those tables `oz_pitch` and `iz_pitch` count every pitch in or out of the zone, swings included
  (`fetch_statcast_agg.py` lines 37-40). A rate such as `oz_called / oz_pitch` therefore moves with how often batters
  swing. Takes per game = `pitches` minus the game sum of `swing` from `pg_20xx.parquet`.
- No multi-season table holds pitch locations, so "called-strike rate on borderline takes" cannot be rebuilt
  without the Statcast re-pull (CLA-095 ticket U2).
- The CLA-096 index history starts in 2023, so no umpire has more than about 120 prior plate games in it. With the
  outcome-level shrink constant near 390 games, reliability tops out near 0.23.

## Calculator programs (each ran as one line; `jq -n` works in this runner)

Expected regression slope of an outcome on an index `sum / (n + 9)` when the true between-umpire SD is `t` and the
per-game noise SD is `s`:

```
jq -n -c 'def es($t; $s; $n): (($n + 9) / $n) * ($t * $t) / ($t * $t + $s * $s / $n); [(20, 40, 60, 100, 150, 250) as $n | {n: $n, K: es(0.156; 3.061; $n), BB: es(0.121; 1.8311; $n), R: es(0.237; 4.5217; $n)}]'
```

One-day heterogeneity of the borderline called-strike rate across 15 plate umpires:

```
jq -c '(.border_called / .border) as $p | {chi2_df14: (.by_game | map((.bc - .b * $p) * (.bc - .b * $p) / (.b * $p * (1 - $p))) | add)}' research/claude_architect/reports/CLA-070_scripts/r_umpire.json
```

Real Kalshi strikeout rungs with n-weighted Brier for the mid and the two FBQ-833 models:

```
cat research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json | jq -c '.k_market.by_k_line | to_entries as $e | {tot: ($e | map(.value.n) | add), w_mid: (($e | map(.value.n * .value.brier_mid) | add) / ($e | map(.value.n) | add)), w_base: (($e | map(.value.n * .value.brier_p_yes_K_BASE) | add) / ($e | map(.value.n) | add)), w_ceil: (($e | map(.value.n * .value.brier_p_yes_K_CEILING) | add) / ($e | map(.value.n) | add))}'
```

Normal tail for pass probabilities and two-sided p-values (Abramowitz-Stegun 26.2.17):

```
def phi: . as $x | (if $x < 0 then 0 - $x else $x end) as $a | (1 / (1 + 0.2316419 * $a)) as $t | (1 - (0.3989422804 * ((0 - $a * $a / 2) | exp)) * ($t * (0.31938153 + $t * ((0 - 0.356563782) + $t * (1.781477937 + $t * ((0 - 1.821255978) + $t * 1.330274429)))))) as $p | if $x < 0 then 1 - $p else $p end;
```

## Traps met here

- A jq helper written as `def st(f; $min): map(select(.g >= $min)) as $r | ...` returned empty sets on the
  leaderboard; an inline `[.[] | select(.g >= 100)]` worked. Not traced.
- `join_20250704.jsonl` has a null `close_total` on one row; guard before subtracting.
- `out_mlb_ump.json` T4 legs are quotes at 85c and up, not 90c and up. T5 cells use `total - close < 6.5`, which is
  a different rung for whole-number and half-run closes (the CLA-121 parity trap); the tercile contrast is unaffected,
  the levels are a blend.
