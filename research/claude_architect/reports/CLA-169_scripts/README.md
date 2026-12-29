# CLA-169 scripts and reproduction notes

Every number in the CLA-169 report was computed with single-line `jq` programs over JSON and JSONL files.
`python3` was refused in this session's runner (`python3 -c` and `python3 <script>` both returned "requires approval"),
so the per-start velocity column (`research/freebuff_runs/fbq529_work/sc_agg/pg_2023..2026.parquet`, zstd) was not opened.

## Files here

| File | What it is |
|---|---|
| `cla169_velo_walkforward_proto.py` | The single-feature walk-forward the report asks for. **Never executed.** Reuses CLA-166's per-start table and Kalshi leg table. |
| `probe.py` | Six-line reader used to test whether Python would run. **Never executed.** |
| `r_lockzone.jsonl` | 90%+ floor and ceiling cells by specialist model version, target and season (program 1). |
| `r_within_start.json` | One-day within-start velocity and spin fade, per-starter rows included (program 4). |

## Inputs (all read-only)

| Short name | Path |
|---|---|
| WFB | `research/claude_architect/reports/CLA-070_scripts/wf_buckets.jsonl` (MLB specialist walk-forward buckets, flattened by CLA-070) |
| F529 | `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.json` |
| F833 | `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json` |
| SC | `research/claude_architect/reports/CLA-070_scripts/sc_slim.jsonl` (one day of pitches, 2025-07-04; `rs` = release speed, `spin` = spin rate) |
| C166 | `research/claude_architect/reports/CLA-166_scripts/results.json` (baseline lock-zone numbers from a Python run in a sibling session) |

## Programs

Run from the repository root. Keep each program on one line; `-s` goes before the program text.

1. Lock zone by version, target, class and season (report section 3). Floor = YES at rung 2+ or 3+ (strikeouts) or 10 to 13 outs; ceiling = NO at 7+ strikeouts and up or 18 outs and up. The Brier column is rebuilt from bucket means, so it ignores spread inside a five-point band.

```
jq -s -c 'def cls: if .stat == "k" then (if .side == "yes" and .k <= 3 then "floor" elif .side == "no" and .k >= 7 then "ceiling" else "other" end) else (if .side == "yes" and .k <= 13 then "floor" elif .side == "no" and .k >= 18 then "ceiling" else "other" end) end; [.[] | select(.band == "90-95" or .band == "95-100") | . + {c: cls}] | (group_by([.stat, .v, .c, .yr]) + group_by([.stat, .v, .c])) | map((map(.n) | add) as $n | {stat: .[0].stat, v: .[0].v, c: .[0].c, yr: (if (map(.yr) | unique | length) == 1 then .[0].yr else "all" end), n: $n, pred: ((map(.n * .pred) | add) / $n * 10000 | round / 10000), hit: ((map(.n * .hit) | add) / $n * 10000 | round / 10000), brier: ((map(.n * (.hit * (1 - .pred) * (1 - .pred) + (1 - .hit) * .pred * .pred)) | add) / $n * 100000 | round / 100000)}) | .[]' WFB
```

2. Season folds by feature block (section 4): `F529.historical_season_wf[]` fields `NB2_BASE.brier_pooled`, `NB2_MECH.brier_pooled`, `.hit_by_k`. For F833, difference `brier_model` between `k_folds.<F>.models.K_CEILING.outcome_rungs` and `K_BASE.outcome_rungs` by rung.

3. Real 2026 Kalshi legs (section 5): `F833.k_market.by_k_line`; the stuff-composite cell is `F833.k_market.candidate_cells.high_stuff_high_rung` and its price-matched control `F833.k_market.placebo.high_stuff_high_rung`. NO ask is derived as `1 - (2 * mean_mid - mean_ask)`.

4. Within-start fade (section 6). Starters are the first pitcher for each side of each game. Primary fastball is whichever of four-seamer or sinker the starter threw more. Fade = mean of primary fastballs in pitches 1 to 30 minus mean in pitches 31 to 60, for starters with at least five in each window and more than 60 pitches.

```
jq -s -c 'def mean: if length == 0 then null else (add / length) end; def corr(f; g): (map(f) | add / length) as $mx | (map(g) | add / length) as $my | (map((f - $mx) * (g - $my)) | add) as $sxy | (map((f - $mx) * (f - $mx)) | add) as $sxx | (map((g - $my) * (g - $my)) | add) as $syy | if $sxx * $syy == 0 then null else ($sxy / (($sxx * $syy) | sqrt)) end; def r3: if . == null then null else (. * 1000 | round / 1000) end; [.[] | {gp, tb, pit, ab: (.ab | tonumber), pn: (.pn | tonumber), pt, rs: (if .rs == "" or .rs == null then null else (.rs | tonumber) end), spin: (if .spin == "" or .spin == null then null else (.spin | tonumber) end), ev}] as $all | ($all | group_by(.gp + .tb) | map(min_by(.ab * 100 + .pn) | (.pit + "_" + .gp))) as $st | [$all | group_by(.pit + "_" + .gp)[] | select((.[0].pit + "_" + .[0].gp) as $k | any($st[]; . == $k)) | sort_by(.ab * 100 + .pn) | to_entries | map(.value + {i: (.key + 1)})] as $S | ($S | map(. as $p | (map(select(.pt == "FF")) | length) as $nff | (map(select(.pt == "SI")) | length) as $nsi | (if $nff >= $nsi then "FF" else "SI" end) as $prim | ($p | map(select(.pt == $prim and .rs != null))) as $fb | select(($fb | length) >= 15) | ($fb | map(.rs) | mean) as $m | ($fb | map(select(.spin != null) | .spin) | mean) as $ms | {id: ($p[0].pit + "_" + $p[0].gp), n: ($p | length), nfb: ($fb | length), fb: ($fb | map({b: (if .i <= 25 then 1 elif .i <= 50 then 2 elif .i <= 75 then 3 elif .i <= 100 then 4 else 5 end), dv: (.rs - $m), ds: (if .spin == null then null else (.spin - $ms) end)})), early: ($fb | map(select(.i <= 30) | .rs)), mid: ($fb | map(select(.i > 30 and .i <= 60) | .rs)), earlys: ($fb | map(select(.i <= 30 and .spin != null) | .spin)), mids: ($fb | map(select(.i > 30 and .i <= 60 and .spin != null) | .spin)), bf: ($p | map(select(.ev != "")) | length), k: ($p | map(select(.ev == "strikeout" or .ev == "strikeout_double_play")) | length), bf_a: ($p | map(select(.ev != "" and .i > 60)) | length), k_a: ($p | map(select((.ev == "strikeout" or .ev == "strikeout_double_play") and .i > 60)) | length)})) as $T | ($T | map(select((.early | length) >= 5 and (.mid | length) >= 5 and .n > 60) | {id, drop: ((.early | mean) - (.mid | mean)), sdrop: ((.earlys | mean) - (.mids | mean)), n, after: (.n - 60), bf, k, bf_a, k_a})) as $D | {starters_used: ($T | length), buckets: ([$T[] | .fb[]] | group_by(.b) | map({b: .[0].b, n: length, dv: (map(.dv) | mean | r3), ds: (map(select(.ds != null) | .ds) | mean | r3)})), nD: ($D | length), r_drop_after: ($D | corr(.drop; .after) | r3), r_drop_bf: ($D | corr(.drop; .bf) | r3), r_drop_krate_after: ($D | map(select(.bf_a >= 3)) | corr(.drop; .k_a / .bf_a) | r3), r_sdrop_after: ($D | corr(.sdrop; .after) | r3), r_sdrop_krate_after: ($D | map(select(.bf_a >= 3)) | corr(.sdrop; .k_a / .bf_a) | r3), r_drop_sdrop: ($D | corr(.drop; .sdrop) | r3), rows: $D}' SC
```

The pitch-noise pass (within pitcher and pitch-type SD, fastballs per start, four-seamer minus sinker gap) uses the same `$S` construction; its outputs are quoted in section 6 of the report.

5. Leg sensitivity (section 7): conditional Poisson tails, mean solved by bisection so the leg sits at the stated probability, then the mean scaled by the strikeout-rate change.

```
jq -n -c 'def ptail($mu; $r): 1 - (reduce range(0; $r) as $j ({s: 0, t: 1}; .s += .t | .t = .t * $mu / ($j + 1)) | .s) * ((0 - $mu) | exp); def solve($r; $target): reduce range(0; 60) as $i ({lo: 0.1, hi: 20}; ((.lo + .hi) / 2) as $m | if ptail($m; $r) < $target then .lo = $m else .hi = $m end) | (.lo + .hi) / 2; [{r: 2, t: 0.945}, {r: 3, t: 0.945}, {r: 9, t: 0.045}, {r: 10, t: 0.045}] | map(. as $c | solve($c.r; $c.t) as $mu | {r: $c.r, t: $c.t, mu: $mu, shifts: ([0.978, 0.957, 0.935, 0.913, 1.043] | map({f: ., p: ptail($mu * .; $c.r)}))}) | .[]'
```

## Stored velocity column, for whoever runs the prototype

`pg_*.parquet` columns (from the footer): game_pk, pitcher, game_date, p_throws, pitches, swing, whiff, called, inzone, oz_pitch, oz_called, iz_pitch, iz_called, pa, k, bb, hbp, bbe, hard, barrel, xwoba, wden, velo_fb.
`velo_fb` is the mean `release_speed` over four-seamers and sinkers together. There is no spin column, no pitch-type split and no within-game split.
`research/claude_architect/reports/CLA-070_scripts/agg_statcast_v2_draft.py` (also never run) already sketches a pitcher-game by pitch-type table with velocity and spin sums; section 10 of the report lists the three columns to add to it.
