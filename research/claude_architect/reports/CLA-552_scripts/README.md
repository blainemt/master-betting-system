# CLA-552 scripts and reproduction

Every number in the CLA-552 report comes from single-line `jq` programs run inline on 2026-12-28 between 02:00 and 02:20 PT by Claude Architect worker 6. `python3` and `duckdb` are refused in this runner, so `cla552_gap_guard_proto.py` was **not executed**. No SQLite file, `-wal`/`-shm` file, live model or network source was opened. No results for games dated Dec 27, 2026 or later were read; NFL research rows with week key `2026_16` or later are dropped in every program (NFL week 16 of 2026 spans Dec 24–28).

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-552_scripts`. Type both in full; the runner refuses shell variables.

## Inputs (all earlier extracts, read-only)

| Input | Rows used | What |
|---|---:|---|
| `R/CLA-103_scripts/panel_trk.jsonl` | 25,712 with model and ask; 16,881 at c ≥ 0.80 with ask 0.50–0.99 (NBA 7,779 legs / 104 games, NCAAB 7,781 / 681, NHL 1,321 / 96) | Tracked Kalshi legs Dec 3–25: sport, family, side, date, ask `a`, mid `m`, production `cal_p` `c`, result `y`, game `g` |
| `R/CLA-103_scripts/panel_plc.jsonl` | 2,703 with model (2,204 at c ≥ 0.80, ask 0.50–0.99); 4,973 without | Placed ticket legs Oct 21–Dec 25, same fields plus `prot` |
| `R/CLA-057_scripts/dataset_a_dedup.jsonl` | 2,703 priced | Settled contracts; **the priced rows are the same legs as `panel_plc`** (identical tables), so they are not a second sample |
| `R/CLA-181_scripts/wf90.jsonl` | 9,241 | Legs with `cal_p` ≥ 0.90 Dec 6–26 with walk-forward expanding (`sh`) and 7-day (`sh7`) logit shifts fit on strictly earlier dates |
| `R/CLA-183_scripts/tails.jsonl` | 173,003 | Research tail predictions at q ≥ 0.90 for all six sports, `{src, q, y, cl}` |
| `R/CLA-055_scripts/legs_graded.jsonl` | 258 unique Dabble legs | Graded Dabble legs Nov 28–Dec 11 with model `pm` and no-vig price `q` |
| `R/CLA-321_scripts/kx_rush_graded_legs.jsonl` | 31 with ask and model | NFL Kalshi rushing legs with CLA-081 model `pm` = P(over) |
| `research/mlb_specialist/backtests/kalshi_edge2_raw_v3.json`, `kalshi_edge2_batter_v1.json` | aggregate | MLB specialist model vs Kalshi mid, 2026 season (read as published) |

## Programs

### T1 cell table (`t1_cap_by_cell.jsonl`)
The ΔBrier fields in this file were rounded to zero by a bad rounding expression; only `n, D, hit, c, a, m, above, hit_above, a_above, c_above` are used from it. ΔBrier values come from T1b and T2.

```
jq -s -c 'def r4: (.*10000|round/10000); def mn($a; $b): if $a < $b then $a else $b end; def b(f): (f - .y)*(f - .y); def dl(f): ...; map(select(.c != null and .a != null and .m != null and .a < 1 and .m < 1 and .a >= 0.5 and .c >= 0.90)) | map(. + {k: (.sp + "|" + .fam + "|" + .sd)}) | (group_by(.k) + group_by(.sp) | map(select(length >= 150))) | .[] | {k: ..., n: length, D: (map(.d)|unique|length), hit: (map(.y)|add/length|r4), c: ..., a: ..., m: ..., above: (map(select(.c > .a))|length), hit_above: ..., a_above: ..., c_above: ...}' R/CLA-103_scripts/panel_trk.jsonl > S/t1_cap_by_cell.jsonl
```

### T1b gap buckets (`t1b_gap_buckets.jsonl`)
```
jq -s -c 'def r4: (.*10000|round/10000); def mn($a; $b): if $a < $b then $a else $b end; def b(f): (f - .y)*(f - .y); def dl(f): length as $n | (map(b(f) - b(.c))|add/$n) as $dm | (group_by(.d) | map({s: (map(b(f) - b(.c))|add), n: length})) as $cs | ($cs|length) as $D | (if $D>1 then ((($D/($D-1)) * ($cs|map((.s - $dm*.n)*(.s - $dm*.n))|add))|sqrt)/$n else 0.0000001 end) as $se | [($dm*100000|round/100000), ($se*100000|round/100000), ($dm/($se+0.0000001)*100|round/100)]; def gb: (.c - .a) as $g | if $g <= 0 then "g0_le0" elif $g <= 0.03 then "g1_0to3" elif $g <= 0.08 then "g2_3to8" else "g3_8plus" end; def band: if .c >= 0.90 then "c90" else "c80" end; map(select(.c != null and .a != null and .m != null and .a < 1 and .m < 1 and .a >= 0.5 and .c >= 0.80)) | map(. + {k: (.sp + "|" + band + "|" + gb)}) | group_by(.k) | map(select(length >= 40)) | .[] | {k: .[0].k, n: length, D: (map(.d)|unique|length), hit: (map(.y)|add/length|r4), c: (map(.c)|add/length|r4), a: (map(.a)|add/length|r4), m: (map(.m)|add/length|r4), hit_minus_a: ((map(.y)|add/length) - (map(.a)|add/length) | .*1000|round/10), se_bin: ((map(.y)|add/length) as $p | ($p*(1-$p)/length)|sqrt*1000|round/10), dB_minask: dl(mn(.c; .a)), dB_mid: dl(.m)}' R/CLA-103_scripts/panel_trk.jsonl > S/t1b_gap_buckets.jsonl
```
`dl` returns `[mean ΔBrier vs raw c, date-clustered SE, z]`.

### T2 walk-forward prior shift vs price anchors (`t2_prior_shift_wf.jsonl`)
```
jq -s -c 'def mn($a; $b): if $a < $b then $a else $b end; def b(f): (f - .y)*(f - .y); def dl(f): <as T1b>; map(select(.c != null and .a != null and .m != null and .a < 1 and .m < 1 and .sh != null and .ntr >= 200)) | group_by(.sp) | .[] | {sp: .[0].sp, n: length, D: (map(.d)|unique|length), d0: (map(.d)|min), hit: ..., c: ..., sh: ..., a: ..., dB_shift_exp: dl(.sh), dB_shift_7d: dl(.sh7), dB_minask: dl(mn(.c; .a)), dB_ask: dl(.a), dB_mid: dl(.m), dB_minask_then_shift: dl(mn(.sh; .a))}' R/CLA-181_scripts/wf90.jsonl > S/t2_prior_shift_wf.jsonl
```

### T3 cross-season base-rate shift on research tails
Season tagging (`tails_season.jsonl`): NFL and MLB season = first four characters of `cl`; NHL and NCAAF season = year of `cl` if month ≥ 8 else year − 1; NBA and NCAAB (game-id clusters, one season) = `"one"`.
```
jq -c 'select(.src | test("^(nfl|mlb|nhl|ncaaf|nba|ncaab)")) | . + {sn: (if (.src|test("^nfl")) then (.cl|tostring|.[0:4]) elif (.src|test("^mlb")) then (.cl|tostring|.[0:4]) elif (.src|test("^nhl|^ncaaf")) then ((.cl|tostring) as $c | if ($c[5:7]|tonumber) >= 8 then $c[0:4] else (($c[0:4]|tonumber) - 1|tostring) end) else "one" end)}' R/CLA-183_scripts/tails.jsonl > S/tails_season.jsonl
```
Walk-forward (`t3_cross_season_shift.jsonl`): for each source, test season k uses a logit shift δ fit by four Newton steps on all earlier seasons (`exp`) or on season k−1 only (`prev`); single-season sources are split into chronological thirds by cluster key (`within: true`). `c95` = flat clip at 0.95. ΔBrier ×10⁻⁴ is pooled over test rows; SE is across test seasons.
```
jq -s -c 'def cl: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; def lg: (cl) as $q | ($q/(1-$q))|log; def sig: 1/(1 + ((0 - .)|exp)); def fit($rows): reduce range(0;4) as $i (0; . as $d | ($rows | map(((.q|lg) + $d)|sig) ) as $ps | ([$rows, $ps] | transpose | map(.[0].y - .[1]) | add) as $g | ($ps | map(. * (1 - .)) | add) as $h | $d + ($g / ($h + 0.000001))); def br(f): map((f - .y)*(f - .y)) | add; map(select((.src|test("^nfl")|not) or ((.cl|tostring) < "2026_16"))) | group_by(.src) | map(. as $S | (if ($S|map(.sn)|unique|length) == 1 then ($S | sort_by(.cl|tostring) | . as $o | ($o|length) as $n | [range(0;$n) as $i | $o[$i] + {sn: ("t" + (($i*3/$n)|floor|tostring))}]) else $S end) | . as $R | ($R | map(.sn) | unique) as $ss | [range(1; $ss|length) as $k | ($R | map(select(.sn < $ss[$k]))) as $tr | ($R | map(select(.sn == $ss[$k-1]))) as $pv | ($R | map(select(.sn == $ss[$k]))) as $te | fit($tr) as $de | fit($pv) as $dp | {s: $ss[$k], n: ($te|length), de: $de, dp: $dp, b_raw: ($te|br(.q)), b_exp: ($te|br(((.q|lg) + $de)|sig)), b_prev: ($te|br(((.q|lg) + $dp)|sig)), b_c95: ($te|br(if .q > 0.95 then 0.95 else .q end))}] as $T | ($T|map(.n)|add) as $N | ($T|length) as $K | {src: $R[0].src, within: ($R[0].sn|startswith("t")), test_seasons: $K, n_test: $N, mean_shift_exp: ($T|map(.de)|add/$K*1000|round/1000), dB_exp_x1e4: (($T|map(.b_exp - .b_raw)|add)/$N*10000*100|round/100), dB_prev_x1e4: (($T|map(.b_prev - .b_raw)|add)/$N*10000*100|round/100), dB_c95_x1e4: (($T|map(.b_c95 - .b_raw)|add)/$N*10000*100|round/100), wins_exp: ($T|map(select(.b_exp < .b_raw))|length), wins_prev: ($T|map(select(.b_prev < .b_raw))|length), se_exp_x1e4: (($T|map((.b_exp - .b_raw)/.n)) as $v | ($v|add/$K) as $mu | (if $K>1 then (($v|map((. - $mu)*(. - $mu))|add)/($K-1)/$K|sqrt) else 0 end)*10000*100|round/100)}) | .[]' S/tails_season.jsonl > S/t3_cross_season_shift.jsonl
```

### T3b season-gap dispersion and persistence (`t3b_season_dispersion.jsonl`)
`chi2_over_df` uses the leg-level binomial variance and ignores within-game clustering, so values above 1 are partly clustering; `lag1_corr` is the correlation of consecutive season gaps.
```
jq -s -c 'map(select((.src|test("^nfl")|not) or ((.cl|tostring) < "2026_16"))) | map(select(.sn != "one")) | group_by(.src) | map(select((map(.sn)|unique|length) >= 2)) | map(. as $S | ($S | group_by(.sn) | map({n: length, g: (((map(.y)|add) - (map(.q)|add))/length), v: (map(.q*(1-.q))|add/length/length)})) as $T | ($T|length) as $K | ($T|map(.g)|add/$K) as $mu | {src: $S[0].src, seasons: $K, sd_gap_pp: (($T|map((.g - $mu)*(.g - $mu))|add/($K-1))|sqrt*1000|round/10), binom_sd_pp: (($T|map(.v)|add/$K)|sqrt*1000|round/10), chi2_over_df: (($T|map((.g - $mu)*(.g - $mu)/.v)|add)/($K-1)*100|round/100), lag1_corr: (if $K >= 4 then ([range(1;$K)] | map([$T[.-1].g - $mu, $T[.].g - $mu])) as $P | (($P|map(.[0]*.[1])|add) / ((($P|map(.[0]*.[0])|add) * ($P|map(.[1]*.[1])|add))|sqrt) * 100|round/100) else null end)}) | .[]' S/tails_season.jsonl > S/t3b_season_dispersion.jsonl
```

### T4 placed legs and settled ledger (`t4a_placed_gap.jsonl`, `t4b_settled_gap.jsonl`, `t4c_nfl_rush_gap.json`)
T4a: the T1b bucket program on `panel_plc.jsonl` with `hit_minus_c_pp` added and minimum cell 20. T4b: same on `dataset_a_dedup.jsonl` with field names `ask, pcal, sport, date` (identical numbers: same legs). T4c:
```
jq -s -c 'map(select(.ask != null and .pm != null) | . + {q: (if .side == "yes" then .pm else 1 - .pm end), y: (if .outcome == "hit" then 1 else 0 end)}) | map(. + {gb: (if .q > .ask then "model_above" else "model_at_or_below" end)}) | group_by(.side + "|" + .gb) | map({k: (.[0].side + "|" + .[0].gb), n: length, games: (map(.g)|unique|length), hit: (map(.y)|add), ask: ..., q: ..., brier_q: ..., brier_ask: ..., brier_min: ...})' R/CLA-321_scripts/kx_rush_graded_legs.jsonl > S/t4c_nfl_rush_gap.json
```

### T5 sixteen-leg replay (`t5_sixteen_leg_replay.jsonl`)
One leg per game (pool `all3`) or two per game (pool NBA + NHL), top 16 per date by the ranking, ties broken by ask descending then game id.
```
jq -s -c 'def mn($a; $b): if $a < $b then $a else $b end; def pick($rows; f; $cap): ($rows | group_by(.d) | map((sort_by([(0 - f), (0 - .a), .g]) | reduce .[] as $r ({seen: {}, out: []}; if ((.seen[$r.g] // 0) >= $cap) or ((.out|length) >= 16) then . else (.seen[$r.g] = ((.seen[$r.g] // 0) + 1) | .out += [$r]) end) | .out) | select(length == 16))); def rep($sl; f): {slates: ($sl|length), hit_pct: ..., perfect: ..., le1miss: ..., exp_misses_f: (($sl|map(map(1 - f)|add)|add)/($sl|length)*100|round/100), exp_misses_mid: ..., real_misses: ..., ncaab_share: ...}; map(select(.c != null and .a != null and .m != null and .a < 1 and .m < 1 and .a >= 0.5 and .c >= 0.80)) as $R | ($R | map(select(.sp != "ncaab"))) as $X | [ six {pool, rank, v: rep(pick(...))} rows ] | .[]' R/CLA-103_scripts/panel_trk.jsonl > S/t5_sixteen_leg_replay.jsonl
```

### T6 Dabble model vs no-vig price (`t6_dabble_gap.jsonl`)
`unique_by(.key)` then the T1b bucket logic with `pm` as model, `q` as price, `hit` as outcome; `dl(f; g)` is ΔBrier of f against g with date-clustered SE.

### T7 disagreement slope (`t7_disagreement_slope.jsonl`, `t7b_dabble_slope.jsonl`)
Logistic model `y ~ offset(logit mid) + a + b·(logit model − logit mid)`, ten Newton steps, date-clustered sandwich SE for b. Tracker legs with c ≥ 0.80; Dabble legs with `q` as the offset.
```
jq -s -c 'def cl: if . < 0.002 then 0.002 elif . > 0.998 then 0.998 else . end; def lg: (cl) as $q | ($q/(1-$q))|log; def sig: 1/(1 + ((0 - .)|exp)); def fit($R): reduce range(0;10) as $it ([0,0]; . as $t | ($R | map((.o + $t[0] + $t[1]*.z)|sig) ) as $P | ([$R,$P]|transpose) as $RP | ($RP|map(.[0].y - .[1])|add) as $g0 | ($RP|map((.[0].y - .[1])*.[0].z)|add) as $g1 | ($RP|map(.[1]*(1-.[1]))|add) as $h00 | ($RP|map(.[1]*(1-.[1])*.[0].z)|add) as $h01 | ($RP|map(.[1]*(1-.[1])*.[0].z*.[0].z)|add) as $h11 | ($h00*$h11 - $h01*$h01) as $det | [$t[0] + ($h11*$g0 - $h01*$g1)/$det, $t[1] + ($h00*$g1 - $h01*$g0)/$det]); def se($R; $t): ($R | map(. + {p: ((.o + $t[0] + $t[1]*.z)|sig)})) as $Q | ($Q|map(.p*(1-.p))|add) as $h00 | ($Q|map(.p*(1-.p)*.z)|add) as $h01 | ($Q|map(.p*(1-.p)*.z*.z)|add) as $h11 | ($h00*$h11 - $h01*$h01) as $det | [[$h11/$det, (0 - $h01)/$det], [(0 - $h01)/$det, $h00/$det]] as $Hi | ($Q | group_by(.cl) | map([(map(.y - .p)|add), (map((.y - .p)*.z)|add)])) as $U | ($U|map(.[0]*.[0])|add) as $m00 | ($U|map(.[0]*.[1])|add) as $m01 | ($U|map(.[1]*.[1])|add) as $m11 | ($Hi[1][0]*($m00*$Hi[0][1] + $m01*$Hi[1][1]) + $Hi[1][1]*($m01*$Hi[0][1] + $m11*$Hi[1][1])) | sqrt; map(select(.c != null and .m != null and .a != null and .a < 1 and .m < 1 and .m > 0 and .a >= 0.5 and .c >= 0.80)) | map({sp, y, o: (.m|lg), z: ((.c|lg) - (.m|lg)), cl: .d}) | group_by(.sp) | map(. as $R | fit($R) as $t | {sp: $R[0].sp, n: ($R|length), mean_abs_z: ..., a: ($t[0]*1000|round/1000), b: ($t[1]*1000|round/1000), se_b: (se($R; $t)*1000|round/1000)}) | .[]' R/CLA-103_scripts/panel_trk.jsonl > S/t7_disagreement_slope.jsonl
```

## Golden values (check after any re-run)
- T2 NCAAB: n 4,939, ΔBrier `min(c, ask)` −0.00583, z −5.16; NBA +0.00001, z 1.59; NHL −0.00013, z −0.79.
- T1b NCAAB c90 g3_8plus: 525 legs, hit 0.7581, ask 0.8015, model 0.9432.
- T3 nfl_SD: 16 test seasons, ΔBrier exp +0.29e-4, prev +2.45e-4, clip95 +5.8e-4.
- T7 NCAAB b −0.039 (SE 0.058) on 7,781 legs.
- T6 Dabble NHL: `min(pm, q)` vs `q` +0.0022, z +3.7.

## Prototype
`cla552_gap_guard_proto.py` — writes `cla552.gap_guard.v1` shadow rows (report section 8). **Not executed.** First check: `python3 cla552_gap_guard_proto.py --selftest` must print `selftest ok`.
