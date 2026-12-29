# CLA-256 scripts: pitch-type chase vs opponent O-swing % (MLB-02) shadow prototype

Report: `../cla-256_implementation_prototype_pitch_type_chase_vs_opponent_o_swin.md`.

## What ran and what did not

- **Ran (jq, 2026-12-27):** stages A, T, B, C1, C2a, D, E and every analysis pass below.
- **Did not run:** `mlb02_chase.py` and `test_mlb02_chase.py` (every `python3` form was refused), and `stage_c2b_decorate.jq` (the runner refused a command containing its `status` / `tag` / tilt field block; cause not identified, not worked around).
- `jq -f` is refused here, so each `.jq` file is a one-line program body that was pasted inline between single quotes. None contains an apostrophe.
- `stage_c2_shadow.jq` is the earlier single-step form of C2a + C2b. It was refused by the runner and is superseded by the two files; keep it only as the reference for the full row.

## How each stage was run

| Stage | Command shape |
|---|---|
| A | `jq -c '<stage_a_classify.jq>' ../CLA-070_scripts/sc_slim.jsonl > stage_a_events.jsonl` |
| T | `jq -s -c '<stage_t_targets.jq>' stage_a_events.jsonl > targets_20250704.jsonl` |
| B | `jq -s -c '<stage_b_state.jq>' stage_a_events.jsonl > state_20250705.json` (the as-of date is the literal at the start of the main expression) |
| C1 | `cat state.json targets.jsonl \| jq -s -c '<stage_c1_batters.jq>' > stage_c1_*.jsonl` (state must be the first object) |
| C2a | `jq -s -c '<stage_c2a_aggregate.jq>' stage_c1_*.jsonl > stage_c2a_*.jsonl` |
| C2b | `jq -c '<stage_c2b_decorate.jq>' stage_c2a_*.jsonl` (not run) |
| D | `jq -s -c '<stage_d_leg_tags.jq>' k_legs_2026.jsonl > shadow_legs_twin_2026.jsonl` |
| E | `cat targets_20250704.jsonl stage_a_events.jsonl \| jq -s -c '<stage_e_postmortem.jq>' > postmortem_demo_20250704.jsonl` |

Demo targets: `jq -c '.dt = "2025-07-05" | .lineup_src = "demo_rematch"' targets_20250704.jsonl`.
Kalshi legs: see `README_parquet_decode.md` (od + jq decode of the CLA-166 snappy parquet; 28,034 rows).

## Analysis passes (inputs → outputs)

- **Within-day chronological test** (`games_20250704.jsonl` + targets + events → `wf_day_rows.jsonl`): for each target, state = events of games whose start is at least 12,600 s earlier, plus the target game's innings 1–3; scored rows = the starter's out-of-zone opportunities in innings 4+; columns `f0` flat, `f1` cell, `f2` + pitcher delta, `f3` + batter delta. Scores use a leave-one-game-out jackknife.
- **Leg tables** (`shadow_legs_twin_2026.jsonl`): floors `ask >= 0.9`, ceilings `1 - bid >= 0.9`, right tail `rung >= 8`; date-clustered SE of mean(hit − mid) = sqrt(sum over dates of (sum of residual deviations)^2) / n.
- **Monthly walk-forward tilt** (`k_legs_2026.jsonl` → `res_wf_tilt_2026.json`): test months 05–09; offset-logit Newton fit (8 steps) of intercept + slope on standardised `ch_sum` over all earlier legs; comparison arm is intercept only.
- **Post-mortem summary** (`postmortem_demo_20250704.jsonl`): correlations of `z_chase` with K and BB per batter faced.

## Traps found

- A C2 grouping key of game + pitcher merges a refused row with a scored row when the same matchup appears on two slate dates; the key must include the slate date (fixed in `stage_c2a_aggregate.jq`).
- As-of thirds of the twin `ch_sum` are unbalanced in 2026 (43% / 31% / 26% of starts) because the level drifts upward inside the season.
- The fixture golden `tests/golden_stage_c2a.jsonl` was produced with the earlier grouping key; fixture game ids are distinct, so the rows are the same.
