# CLA-168 reproduction notes

Every pass is a single-line `jq` program run from the repo root on 2026-12-27. `python3` and `duckdb` were refused by the runner, so the per-start parquet files (`research/freebuff_runs/fbq529_work/box_starters_2023..2026.parquet`, zstd) were not read. `R` below stands for `research/claude_architect/reports`; type the path in full if the runner rejects shell variables.

Inputs (read-only):

- `research/mlb_specialist/backtests/k_outs_results_raw_v2.json`, `k_outs_results_raw_v3.json`: walk-forward outs ladders, test seasons 2024–2026. v3 = v2 + bullpen workload + team hook tendency (`research/mlb_specialist/features/starter_features_v3.py`).
- `research/mlb_specialist/backtests/kalshi_edge2_raw_v2.json`, `kalshi_edge2_raw_v3.json`: the same models against 2026 Kalshi pitcher-outs markets.
- `R/CLA-070_scripts/wf_buckets.jsonl`: the calibration buckets of those runs, flattened (`v`, `stat`, `yr`, `k`, `side`, `band`, `n`, `pred`, `hit`). Buckets are folded onto the favoured side.
- `R/CLA-070_scripts/r_tto_hook_velo.json`: 30 starter exits on 2025-07-04 (`bf`, `pitches`, `tto`, `inn`, `runs`).
- `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json`: `k_market.by_k_line` (28,604 quoted Kalshi strikeout legs by rung).

## Outputs in this folder

| File | Rows | Built by |
|---|---|---|
| `rung_scores_v2_v3.jsonl` | 3 (one per season) | P1 |
| `lock_class_v2_v3.jsonl` | 32 | P2 |
| `lock_rung_year_v2_v3.jsonl` | 72 | P3 |
| `theta_shift_2026.json` | 1 | P6 |
| `cla168_quick_hook_wf.py` | — | written by hand, **never executed** |

## P1. Brier and log loss per rung and season, v2 against v3

```sh
jq -s -c '.[0] as $a | .[1] as $b | ["2024","2025","2026"] | map(. as $y | {y: $y, n: $a.outs[$y].n_starts, train: $a.outs[$y].train, ll_v2: $a.outs[$y].overall.model_raw.logloss, ll_v3: $b.outs[$y].overall.model_raw.logloss, brier_v2: $a.outs[$y].overall.model_raw.brier, brier_v3: $b.outs[$y].overall.model_raw.brier, rungs: [$a.outs[$y].per_threshold[] | . as $t | ($b.outs[$y].per_threshold[] | select(.k == $t.k)) as $u | {k: $t.k, base_rate: $t.base_rate, brier_v2: $t.model_raw_brier, brier_v3: $u.model_raw_brier, ll_v2: $t.model_raw_ll, ll_v3: $u.model_raw_ll}]}) | .[]' research/mlb_specialist/backtests/k_outs_results_raw_v2.json research/mlb_specialist/backtests/k_outs_results_raw_v3.json > $R/CLA-168_scripts/rung_scores_v2_v3.jsonl
```

Check: starts 4944, 4954, 4938; log loss 0.4458 → 0.4445, 0.4378 → 0.4369, 0.4318 → 0.4308.

## P2. Legs rated 90%+ by class, version and season

Classes: A = rungs 10–12, B = 13–15, C = 16–18, D = 19–21.

```sh
jq -s -c 'def r4: (. * 10000 | round) / 10000; def cls: if .k <= 12 then "A_floor10_12" elif .k <= 15 then "B_floor13_15" elif .k <= 18 then "C_mid16_18" else "D_ceil19_21" end; map(select(.stat == "outs" and (.v == "v2" or .v == "v3") and (.band == "90-95" or .band == "95-100"))) | map(. + {c: cls}) | (group_by([.c, .v, .yr]) + group_by([.c, .v])) | map({c: .[0].c, v: .[0].v, yr: (if (map(.yr)|unique|length) == 1 then .[0].yr else "all" end), n: (map(.n)|add), pred: ((map(.n * .pred)|add) / (map(.n)|add) | r4), hit: ((map(.n * .hit)|add) / (map(.n)|add) | r4)} | .gap_pp = ((.hit - .pred) * 10000 | round) / 100 | .se_pp = ((.hit * (1 - .hit) / .n | sqrt) * 10000 | round) / 100) | sort_by(.c, .v, .yr) | .[]' $R/CLA-070_scripts/wf_buckets.jsonl > $R/CLA-168_scripts/lock_class_v2_v3.jsonl
```

Check: class A pooled n 31,223 (v2) and 31,492 (v3); class D pooled 16,622 and 17,180; all classes sum to 55,493 and 56,491.

`se_pp` is binomial. One start can sit at three rungs of a class, so the true error is up to 1.7 times larger.

## P3. Legs rated 90%+ by rung, version and season

```sh
jq -s -c 'def r4: (. * 10000 | round) / 10000; map(select(.stat == "outs" and (.v == "v2" or .v == "v3") and (.band == "90-95" or .band == "95-100"))) | group_by([.k, .v, .yr]) | map({k: .[0].k, v: .[0].v, yr: .[0].yr, n: (map(.n)|add), pred: ((map(.n * .pred)|add) / (map(.n)|add) | r4), hit: ((map(.n * .hit)|add) / (map(.n)|add) | r4)} | .gap_pp = ((.hit - .pred) * 10000 | round) / 100) | .[]' $R/CLA-070_scripts/wf_buckets.jsonl > $R/CLA-168_scripts/lock_rung_year_v2_v3.jsonl
```

## P4. Calibration across all bands (report 4.5)

```sh
jq -s -c 'def r4: (. * 10000 | round) / 10000; map(select(.stat == "outs" and (.v == "v2" or .v == "v3"))) | group_by([.v, .band]) | map({v: .[0].v, band: .[0].band, n: (map(.n)|add), pred: ((map(.n * .pred)|add) / (map(.n)|add) | r4), hit: ((map(.n * .hit)|add) / (map(.n)|add) | r4)} | .gap = ((.hit - .pred) * 10000 | round) / 100) | group_by(.v) | map({v: .[0].v, tot: (map(.n)|add), ece: ((map(.n * ((.hit - .pred) | if . < 0 then 0 - . else . end)) | add) / (map(.n)|add) * 10000 | round / 100), rows: map([.band, .n, .pred, .hit, .gap])}) | .[]' $R/CLA-070_scripts/wf_buckets.jsonl
```

Check: 178,032 legs per version; weighted absolute error 0.21 (v2) and 0.23 (v3).

## P5. Kalshi outs markets (report 4.6)

```sh
jq -c '{label, cov:.coverage, r:(.results|to_entries|map({k:.key, n:.value.n, cl:.value.clusters, base:.value.base_rate, hrs:.value.hrs_before_median, all:.value.score_all, bmm:.value.blend_minus_mid_brier, nb:.value.n_blend_test, trades:(.value.trades|to_entries|map([.key, .value.n, .value.pl, .value.se, .value.avg_cost, .value.pred_ev]))}))}' research/mlb_specialist/backtests/kalshi_edge2_raw_v2.json research/mlb_specialist/backtests/kalshi_edge2_raw_v3.json
```

Dollars per $100 staked = 100 × `pl` / `avg_cost`; the standard error scales the same way.

## P6. Exit rates by outs and the rung shift for a manager effect (report 5.1, 5.2)

Exit odds at 15, 16 and 17 outs (and, second block, 12 to 17) are multiplied by exp(theta); every other exit rate is left alone.

```sh
jq -c 'def shift($S; $th; $lo; $hi): reduce range(10; 21) as $k ({s: {"10": $S["10"]}}; ($S[($k|tostring)]) as $a | ($S[($k + 1|tostring)]) as $b | (1 - $b / $a) as $h | (if $k >= $lo and $k <= $hi then (($h / (1 - $h)) * ($th | exp)) as $o | $o / (1 + $o) else $h end) as $h2 | .s[($k + 1|tostring)] = (.s[($k|tostring)] * (1 - $h2))) | .s; .outs["2026"].per_threshold | map({key: (.k|tostring), value: .base_rate}) | from_entries as $S | {haz: ([range(10; 21)] | map({key: (.|tostring), value: ((1 - $S[(. + 1|tostring)] / $S[(.|tostring)]) * 10000 | round / 10000)}) | from_entries), w15_17: ([0.1, 0.15, 0.25, 0.5, -0.15, -0.25] | map(. as $th | shift($S; $th; 15; 17) as $n | {theta: $th, d: (["13","15","16","17","18","19","20","21"] | map({key: ., value: (($n[.] - $S[.]) * 10000 | round / 100)}) | from_entries)})), w12_17: ([0.15, 0.25, -0.15, -0.25] | map(. as $th | shift($S; $th; 12; 17) as $n | {theta: $th, d: (["13","15","16","17","18","19","20","21"] | map({key: ., value: (($n[.] - $S[.]) * 10000 | round / 100)}) | from_entries)}))}' research/mlb_specialist/backtests/k_outs_results_raw_v2.json > $R/CLA-168_scripts/theta_shift_2026.json
```

## P7. One-day classification under the section 6 thresholds (report 3)

```sh
jq -c '.exits | {n: length, opener: (map(select(.bf <= 9 and .pitches <= 35))|length), elig18: (map(select(.bf >= 18))|length), tto3: (map(select(.bf >= 19))|length), exit18_21: (map(select(.bf >= 18 and .bf <= 21))|length), qh3_disc: (map(select(.bf >= 18 and .bf <= 21 and .runs <= 2))|length), ko3: (map(select(.bf >= 18 and .bf <= 21 and .runs >= 3))|length), spec_quick: (map(select(.pitches < 85 and .runs <= 2))|length), long: (map(select(.bf >= 27))|length)}' $R/CLA-070_scripts/r_tto_hook_velo.json
```

Result: 30 starts, 0 openers, 29 eligible, 26 reached batter 19, 9 exits at batters 18–21 (4 with at most 2 runs, 5 with 3 or more), 3 specialist-style quick removals. The four low-run exits all had 95 or fewer pitches (82–89), so they are the four quick hooks. The report's "12 long-leash starts" uses 25 or more batters and was counted from the printed exit list; this program's `long` uses 27 or more (4 starts) and its opener test uses 35 pitches where the script uses 40 (no start is near either cut).

## P8. Real Kalshi strikeout legs by rung (report 4.8)

```sh
jq -c 'def r4: (. * 10000 | round) / 10000; .k_market.by_k_line | to_entries | map([(.key|tonumber), .value.n, .value.et_dates, (.value.hit_rate|r4), (.value.mean_mid|r4), (.value.mean_ask|r4), (.value.hit_minus_mid|r4), (.value.brier_mid|r4), (.value.brier_p_yes_K_BASE|r4), (.value.brier_p_yes_K_CEILING|r4), (.value.brier_p_yes_K_INTERACT|r4)]) | sort | .[]' research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json
```

NO-side figures: NO hit = 1 − YES hit; NO ask = 1 − (2 × mid − ask).

## The prototype script

`cla168_quick_hook_wf.py` builds the conditional index from the starter box files and runs a four-arm walk-forward (base, unconditional team features, conditional index, both). It was written in a session that could not run Python. Before trusting any number from it:

1. Confirm the row count after the join is near 19,174 and that `desc.by_season` shows an opener share near zero to a few percent, an eligible share near 85–97% and a quick-hook share somewhere near 10–20% of eligible starts.
2. Confirm that features for a date do not change when later dates are removed from the input (leak check).
3. Read `desc.team_season_yoy_corr` before any leg result (gate G0 in the report).
