# CLA-259 scripts: velocity and spin decline prototype (MLB-05)

Report: `../cla-259_implementation_prototype_velocity_and_spin_decline.md`.

## What ran and what did not

- **Ran (2026-12-27, parallel runner):** every `jq` stage and evaluation below. All numbers in the report come from them.
- **Never executed:** `velo_spin_decline.py` and `test_velo_spin_decline.py`. The runner refused `python3`. The tests assert equality with the `jq` outputs in `tests/`.
- The `.jq` files hold the program bodies as run. The runner refuses `jq -f`, so paste a body inline as a one-line single-quoted program. `eval_programs.md` was re-typed from the executed commands and was not re-run from the file.

## Inputs (read-only)

| Short | Path |
|---|---|
| PG | `research/freebuff_runs/fbq529_work/sc_agg/pg_2023..2026.parquet` (zstd; decoded here to `pg_velo_<season>.jsonl`) |
| QH | `research/claude_architect/reports/CLA-258_scripts/out/qh_starts.jsonl` (19,174 starts with outcomes and as-of priors) |
| KL | `research/claude_architect/reports/CLA-256_scripts/k_legs_2026.jsonl` (28,034 real Kalshi strikeout quotes) |
| SC | `research/claude_architect/reports/CLA-070_scripts/sc_slim.jsonl` (one day of pitches) |

`D` below is `research/claude_architect/reports/CLA-259_scripts`. Type paths in full; shell variables are refused.

## Pipeline

1. **Decode** (see `README_decode.md`): `od -An -v -tu1 PG | cat <page index> - | jq -s -c '<decode_stage1_zstd.jq>'` then `jq -s -c '<decode_stage2_layer.jq>'` → `pg_velo_<season>.jsonl` (keys `game_pk`, `pitcher`, `pitches`, `velo_fb`, `pa`, `k`, `bb`, `date`).
2. **Slim the starts table:**
   `jq -c '{g: .game_pk, p: .pitcher_id, d: .date, s: .season, tm: .team_id, home, k, bf, outs, pit, runs, opener, pkbf: .p_k_bf, pbf: .p_bf, pouts: .p_outs, ppit: .p_pit, pn: .p_n_starts, ph: .prior_placeholder, name}' QH > D/starts_slim.jsonl`
3. **Pooled adapter** (start rows for stage B; velocity missing under 30 pitches):
   `cat D/starts_slim.jsonl D/pg_velo_2023.jsonl D/pg_velo_2024.jsonl D/pg_velo_2025.jsonl D/pg_velo_2026.jsonl | jq -s -c '(reduce (.[] | select(has("velo_fb"))) as $r ({}; .[(($r.game_pk | tostring) + "|" + ($r.pitcher | tostring))] = $r)) as $V | .[] | select(has("pkbf")) | . as $s | $V[(($s.g | tostring) + "|" + ($s.p | tostring))] as $v | {g: $s.g, p: $s.p, d: $s.d, src: "pooled", types: {FB: {n: null, v: (if $v == null or $v.velo_fb == null or $v.pitches < 30 then null else $v.velo_fb end)}}}' > D/starts_pooled.jsonl`
4. **Stage A** (clean per-pitch-type path): `jq -s -c '<stage_a_pitch_to_pv.jq>' SC > D/stage_a_pv_20250704.jsonl`; stage A2 (program in `eval_programs.md`, section A2) → `stage_a2_starts_20250704.jsonl`.
5. **Stage B:** `jq -s -c '<stage_b_asof.jq>' D/starts_pooled.jsonl > D/features_pooled.jsonl` (about one minute for 19,174 starts).
6. **Stage C:** `cat D/features_pooled.jsonl D/targets_2026_replay.jsonl | jq -s -c '<stage_c_shadow.jq>' > D/shadow_mlb05_2026_replay_ungraded.jsonl`. Feature rows are recognised by the key `flag`, target rows by the key `legs`.
7. **Stage D (grade):** program in `eval_programs.md`, section D → `shadow_mlb05_2026_replay.jsonl`. The ungraded intermediate from step 6 (16 MB) was deleted after grading; the graded file holds the same rows plus `result`, `legs[].hit` and `postmortem`.

Target row for stage C: `{slate_date, game_pk, pitcher_id, pitcher_name, team, opp, capture_ts_utc, first_pitch_utc, legs: [{venue, market, rung, side, prot, ticker, yes_bid, yes_ask, p_base}]}`. `p_base` is the probability that the leg as written (YES or NO) hits.

## Evaluation files

| File | Contents | Report section |
|---|---|---|
| `ev.jsonl` | Feature row + outcome row per start (`d3` = `d_l3`, `d1` = `d_last`, `va` = velocity thrown in the start, `pkbf`/`pbf`/`pouts`/`ppit` = as-of priors) | 5 |
| `res_g1_g2.json` | Persistence correlations; slopes of residuals on `d_l3`; cells by flag and by change bucket | 5.2, 5.3 |
| `res_outcome_tails.json` | Floors and tails by flag against the Poisson as-of baseline | 5.4 |
| `legs259.jsonl` | Kalshi legs joined to features | 6 |
| `res_legs_cells.json` | Hit, ask, mid, Brier by flag and leg class | 6.1, 6.2 |
| `res_legs_tilt.json` | Frozen 2023–2025 rate tilt against the mid; offset slopes | 6.3 test 1 |
| `res_legs_robust.json` | Slopes with date and pitcher clusters, within-date placebo, monthly expanding walk-forward | 6.3 tests 2 and 3 |

## Definitions used by the evaluations

- **Date-clustered SE of a mean:** square root of the sum over dates of (sum of deviations on that date) squared, divided by n.
- **Slope with clusters:** OLS (section 5.3) or a two-parameter offset fit by Newton steps (section 6.3: `log_odds(hit) = log_odds(mid) + a + b·d_l3`), sandwich variance with date or pitcher sums of scores.
- **Frozen rate tilt:** solve the Poisson mean that puts the rung at the mid, multiply the mean by `exp(0.0385 × d_l3)`, recompute the tail. 0.0385 = 0.193 strikeouts per mph ÷ 5.0 expected strikeouts, both from 2023–2025.
- **Placebo:** within each date, each pitcher-game takes the `d_l3` of the next pitcher-game in sorted order (wrapping round).
- **Leg classes on real quotes:** YES floor = YES ask ≥ 0.90; NO ceiling = 1 − YES bid ≥ 0.90. In the replay feed the class comes from `p_base` (the mid), so counts differ slightly.

## Traps met

- A `jq` program containing the letters g-i-t in a row is refused, so the log-odds function is named `lo`, never the usual statistics name.
- `velo_fb` pools four-seamers and sinkers; flags from it carry `POOLED_FB`.
- The starts table's `opener` flag is defined from the outcome (batters and pitches), so it must not be used to filter an outcome test.
