# CLA-388 scripts — leg-selection rules from "2. Top actionable discoveries across the harvest"

Built 2026-12-27, from about 8:58 PM PT, in the Claude Architect parallel runner (worker 7).
`python3` was refused in this session, so every pass is a single-line `jq` program run from the
repository root. Paths are written out in full because shell variables are refused in the runner.

No database, `-wal`/`-shm` file or protected app was opened. No result for a game on
Dec 27, 2026 or later was read: every input stops at Dec 26.

## Inputs (built by earlier briefs, read only)

| File | Rows | Built by | Used for |
|---|---|---|---|
| `research/claude_architect/reports/CLA-290_scripts/legs_shadow.jsonl` | 22,573 | CLA-290 (Stage A on CLA-188 `dv_rows.jsonl`) | Tracked Kalshi legs asked at 80c+, Dec 3–26, with `mid`, `ask`, `width_c`, `tight`, `cal_p`, `y`, `leg_class`, `sport`, `side`, `game`. Its `prot_floor` class is the *standard* YES player prop (the tracked panel has no `*PROT` series) |
| `research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl` | 10,217 | CLA-359 | Settled placed contract × side up to Dec 26 with `series`, `side`, `ask`, `y`, `date`, `sport` (`cbb` = NCAAB, `cfb` = NCAAF) |

## Output written

| File | Rows | Contents |
|---|---|---|
| `n1_iso_rows.jsonl` | 10,544 | Forward rows (Dec 10–26, tight, mid ≥ 0.85, `cal_p` present) with walk-forward isotonic probabilities: `im` = isotonic on the mid, `ic` = isotonic on `cal_p`, each fitted by PAV on all tight legs dated before the row's date, 0.5c bins, capped at 0.995 |

## P1 — Walk-forward isotonic calibration (catalog row 8)

```
jq -s -c 'def pav: reduce .[] as $b ([]; . + [$b] | until((length < 2) or ((.[length-2].s/.[length-2].n) < (.[length-1].s/.[length-1].n)); .[0:length-2] + [{lo:.[length-2].lo, s:(.[length-2].s + .[length-1].s), n:(.[length-2].n + .[length-1].n)}])); def fit($rows; f): $rows | map({x:((f*200|floor)/200), y:.y}) | group_by(.x) | map({lo:.[0].x, s:(map(.y)|add), n:length}) | pav; def ap($bl; $x): ($bl | map(select(.lo <= $x)) | if length == 0 then $bl[0] else .[length-1] end) | (.s/.n); map(select(.tight and .cal_p != null and .y != null and .mid != null)) as $A | ($A|map(.date)|unique) as $D | $D[7:][] as $t | ($A|map(select(.date < $t))) as $tr | fit($tr; .mid) as $bm | fit($tr; .cal_p) as $bc | $A[] | select(.date == $t and .mid >= 0.85) | {d:.date, sp:.sport, cls:.leg_class, sd:.side, se:.series, g:.game, a:.ask, y:.y, m:.mid, c:.cal_p, im:([ap($bm; .mid), 0.995]|min), ic:([ap($bc; .cal_p), 0.995]|min)}' /workspace/master-betting/research/claude_architect/reports/CLA-290_scripts/legs_shadow.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-388_scripts/n1_iso_rows.jsonl
```

Check value: 10,544 rows; first row KXNBA3PT CHIIOKORO35-3 no, `im` 0.87689, `ic` 0.89173.

## P2 — Score P1 (Brier difference against the mid, ×10⁻⁴, date-clustered SE)

```
jq -s -c 'def pd($X; f): ($X|length) as $n | ($X|map(. + {z:(((f) - .y)*((f) - .y) - (.m - .y)*(.m - .y))})) as $Z | ($Z|map(.z)|add/$n) as $mu | ($Z|group_by(.d)|map({c:length, s:(map(.z)|add)})) as $g | ($g|length) as $k | [($mu*1000000|round/100), (if $k < 2 then null else (((($g|map((.s - .c*$mu)|.*.)|add)*$k/($k-1))|sqrt)/$n*1000000|round/100) end)]; def sm($X): ($X|length) as $n | {n:$n, dates:($X|map(.d)|unique|length), hit:(($X|map(.y)|add/$n*1000|round)/10), m:(($X|map(.m)|add/$n*1000|round)/10), im:(($X|map(.im)|add/$n*1000|round)/10), ic:(($X|map(.ic)|add/$n*1000|round)/10), c:(($X|map(.c)|add/$n*1000|round)/10), brier_m:(($X|map((.m - .y)*(.m - .y))|add/$n*100000|round)/100000), d_im:pd($X; .im), d_ic:pd($X; .ic), d_c:pd($X; .c)}; . as $A | [["all", $A], ["nba", ($A|map(select(.sp=="nba")))], ["nhl", ($A|map(select(.sp=="nhl")))], ["ncaab", ($A|map(select(.sp=="ncaab")))], ["prop_yes", ($A|map(select(.cls=="prot_floor")))], ["no_ceiling", ($A|map(select(.cls=="no_ceiling")))], ["game_legs", ($A|map(select(.cls=="tail_total" or .cls=="alt_spread" or .cls=="game_line")))], ["m90p", ($A|map(select(.m >= 0.90)))], ["h1_dec10_17", ($A|map(select(.d <= "2026-12-17")))], ["h2_dec18_26", ($A|map(select(.d > "2026-12-17")))], ["dec26", ($A|map(select(.d == "2026-12-26")))]] | map({k:.[0]} + sm(.[1]))[]' /workspace/master-betting/research/claude_architect/reports/CLA-388_scripts/n1_iso_rows.jsonl
```

Check values (`[mean, SE]`, ×10⁻⁴): all 10,544 legs: isotonic-mid +0.47 (0.57), isotonic-`cal_p` +11.35 (3.27), raw `cal_p` +22.23 (5.80). NBA 5,418: +0.50 (0.97), +0.06 (0.91), −0.18 (0.96). NCAAB 4,525: +0.73 (1.18), +26.28 (4.66), +52.36 (6.23). NHL 601: −1.71 (2.37), +0.70 (2.77), −2.62 (2.81). Halves: isotonic-mid +0.65 / +0.30.

## P3 — Model-market consensus (catalog row 4 "bet only on consensus"), fixed bands, no fitting

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.y - .mid)|add/$n) as $mu | ($X|group_by(.date)|map({c:length, s:(map(.y - .mid)|add)})) as $g | ($g|length) as $k | {n:$n, mid:(($X|map(.mid)|add/$n*1000|round)/10), hit:(($X|map(.y)|add/$n*1000|round)/10), dmid:(($mu*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end)} end; def gap: ((.cal_p - .mid)*100); def gb: if gap < -3 then "a_lt_m3" elif gap < -1 then "b_m3_m1" elif gap <= 1 then "c_pm1" elif gap <= 3 then "d_p1_p3" else "e_gt_p3" end; map(select(.tight and .cal_p != null and .y != null and .mid != null and .mid >= 0.85)) as $A | ($A | group_by(gb) | map({gb:(.[0]|gb), all:cl(.), h1:cl(map(select(.date <= "2026-12-14"))), h2:cl(map(select(.date > "2026-12-14"))), nba:cl(map(select(.sport=="nba"))), ncaab:cl(map(select(.sport=="ncaab"))), nhl:cl(map(select(.sport=="nhl"))), yes:cl(map(select(.side=="yes"))), no:cl(map(select(.side=="no")))})[]), {consensus_m90_c90:cl($A|map(select(.mid >= 0.90 and .cal_p >= 0.90))), m90_c_lt90:cl($A|map(select(.mid >= 0.90 and .cal_p < 0.90))), m90_c_lt90_exncaab:cl($A|map(select(.mid >= 0.90 and .cal_p < 0.90 and .sport != "ncaab"))), consensus_exncaab:cl($A|map(select(.mid >= 0.90 and .cal_p >= 0.90 and .sport != "ncaab")))}' /workspace/master-betting/research/claude_architect/reports/CLA-290_scripts/legs_shadow.jsonl
```

Check values (hit − mid, pp ± SE): gap < −3: +0.4 ± 0.5 (2,579); −3 to −1: −1.7 ± 0.8 (990; halves −0.7 / −3.1); ±1: +0.5 ± 0.3 (7,404); +1 to +3: +0.4 ± 0.7 (2,705); > +3: +0.2 ± 0.9 (1,297). Consensus mid ≥ 0.90 and `cal_p` ≥ 0.90: +0.1 ± 0.2 (7,971); mid ≥ 0.90 and `cal_p` < 0.90: +0.5 ± 0.5 (1,411).

## P4 — Tracked band table by class × sport × mid band, with realised κ

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.y - .mid)|add/$n) as $mu | ($X|group_by(.date)|map({c:length, s:(map(.y - .mid)|add)})) as $g | ($g|length) as $k | ($X|map(.y)|add/$n) as $h | {n:$n, mid:(($X|map(.mid)|add/$n*1000|round)/10), hit:(($h*1000|round)/10), dmid:(($mu*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end), h1:((($X|map(select(.date <= "2026-12-14"))) as $Y | if ($Y|length) > 0 then (($Y|map(.y - .mid)|add/($Y|length))*1000|round/10) else null end)), h2:((($X|map(select(.date > "2026-12-14"))) as $Y | if ($Y|length) > 0 then (($Y|map(.y - .mid)|add/($Y|length))*1000|round/10) else null end)), kap:(if $h < 1 then ((($X|map(.ask|log)|add/$n) / ($h|log))*100|round/100) else null end)} end; def bd: if .mid < 0.90 then "a_85_90" elif .mid < 0.94 then "b_90_94" elif .mid < 0.96 then "c_94_96" elif .mid < 0.98 then "d_96_98" else "e_98p" end; def gc: if (.leg_class=="tail_total" or .leg_class=="alt_spread" or .leg_class=="game_line") then "game" else .leg_class end; map(select(.tight and .y != null and .mid != null and .mid >= 0.85)) | group_by([gc, .sport, bd]) | map(select(length >= 25) | {k:[(.[0]|gc), .[0].sport, (.[0]|bd)]} + cl(.))[]' /workspace/master-betting/research/claude_architect/reports/CLA-290_scripts/legs_shadow.jsonl
```

Check values: 17 cells; NBA standard YES 85–90c +2.0 ± 1.1, κ 1.11 (1,077); NBA NO 96–98c −1.1 ± 1.0, κ 0.52 (484); NCAAB game 98c+ κ 0.54 (434). Every game-leg cell is NCAAB (the tracked panel has no other sport's game legs at 85c+).

## P5 — Placed line legs, ex-NCAAB, Dec 1–26, by sport × kind × side and kind × ask band

```
jq -s -c 'def cl($X): ($X|length) as $n | ($X|map(.y - .ask)|add/$n) as $mu | ($X|group_by(.date)|map({c:length, s:(map(.y - .ask)|add)})) as $g | ($g|length) as $k | {n:$n, k_dates:$k, ask:(($X|map(.ask)|add/$n*1000|round)/10), hit:(($X|map(.y)|add/$n*1000|round)/10), dask:(($mu*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end)}; def kind: if (.series|test("TOTAL")) then "total" elif (.series|test("SPREAD")) then "spread" else "game" end; def bd: if .ask < 0.85 then "a_80_85" elif .ask < 0.90 then "b_85_90" elif .ask < 0.94 then "c_90_94" elif .ask < 0.96 then "d_94_96" else "e_96p" end; map(select(.ask != null and .y != null and .ask >= 0.80 and .date >= "2026-12-01" and (.series|test("TOTAL|SPREAD|GAME")) and (.series|test("PROT")|not) and (.sport|IN("nba","nfl","nhl","cfb","mlb")))) as $A | ($A|group_by([.sport, kind, .side]) | map(select(length >= 15) | {k:[.[0].sport, (.[0]|kind), .[0].side]} + cl(.))[]), ($A|group_by([kind, bd]) | map(select(length >= 15) | {kb:[(.[0]|kind), (.[0]|bd)]} + cl(.))[]), {all_lines:cl($A), h1:cl($A|map(select(.date < "2026-12-15"))), h2:cl($A|map(select(.date >= "2026-12-15")))}' /workspace/master-betting/research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl
```

Check values (hit − ask): NBA total NO +6.4 ± 2.3 (85); NHL total NO +5.1 ± 3.5 (35); NBA spread NO −3.5 ± 5.5 (92); NHL spread NO −10.0 ± 12.3 (31); spread 80–85c −7.6 ± 3.5 (62); total 85–90c +5.4 ± 2.7 (79); all 375 line legs 0.0 ± 2.1.

## P6 — Placed line legs pooled by kind × side, halves split at Dec 18

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.y - .ask)|add/$n) as $mu | ($X|group_by(.date)|map({c:length, s:(map(.y - .ask)|add)})) as $g | ($g|length) as $k | {n:$n, k_dates:$k, ask:(($X|map(.ask)|add/$n*1000|round)/10), hit:(($X|map(.y)|add/$n*1000|round)/10), dask:(($mu*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end)} end; def kind: if (.series|test("TOTAL")) then "total" elif (.series|test("SPREAD")) then "spread" else "game" end; map(select(.ask != null and .y != null and .ask >= 0.80 and .date >= "2026-12-01" and (.series|test("TOTAL|SPREAD|GAME")) and (.series|test("PROT")|not) and (.sport|IN("nba","nfl","nhl","cfb","mlb")))) as $A | [["total_no", ($A|map(select(kind=="total" and .side=="no")))], ["total_yes", ($A|map(select(kind=="total" and .side=="yes")))], ["spread_all", ($A|map(select(kind=="spread")))], ["game_yes", ($A|map(select(kind=="game" and .side=="yes")))], ["game_no", ($A|map(select(kind=="game" and .side=="no")))]] | map(. as $p | {k:$p[0], all:cl($p[1]), h1:cl($p[1]|map(select(.date < "2026-12-18"))), h2:cl($p[1]|map(select(.date >= "2026-12-18"))), ge90:cl($p[1]|map(select(.ask >= 0.90))), sports:($p[1]|group_by(.sport)|map({s:.[0].sport, n:length, hit:((map(.y)|add/length*1000|round)/10), ask:((map(.ask)|add/length*1000|round)/10)}))})[]' /workspace/master-betting/research/claude_architect/reports/CLA-359_scripts/placed_legs_d26.jsonl
```

Check values: total NO +6.4 ± 1.8 (128, 9 dates; halves +4.7 / +7.1; ask ≥ 90c +5.5 ± 2.3, 45); total YES −1.4 ± 4.3 (88); spreads −4.6 ± 3.3 (145; halves +5.9 / −6.3); game YES +5.5 ± 6.1 (11).

## P7 — Worked ladder arithmetic (fill legs needed to reach the fair target F)

Leg true probability `q` is set from measured gaps: lines and 96c+ `*PROT` at ask − 0.009; `*PROT` 93–96c at ask − 0.079 (CLA-383 P7); spreads at 80–85c at ask − 0.075 (P5).

```
jq -c '.[] | . as $t | ($t.anchors | map(.k * (0 - (.a|log))) | add) as $La | (((($t.F|log) - $La) / (0 - ($t.fill.a|log))) | ceil | if . < 0 then 0 else . end) as $kf | ($t.anchors + [{k:$kf, a:$t.fill.a, q:$t.fill.q}]) as $L | ($L | map(.k * (0 - (.a|log))) | add) as $lnm | ($L | map(.k * (.q|log)) | add | exp) as $P | ($L | map(.k * (1 - .q)) | add) as $EM | {name:$t.name, M:$t.M, F:$t.F, fill_legs:$kf, legs:($L|map(.k)|add), fair_mult:(($lnm|exp)|round), pwin_pct:(($P*100000|round)/1000), exp_miss:(($EM*100|round)/100), ev_usd:(((($t.stake) * ($P * $t.M - 1))*100|round)/100), w_bar:(((($lnm + ($P|log)) / $lnm) * 0 + ((0 - ($P|log)) / ($t.M|log) - 1))*1000|round/1000)}' <<< '[{"name":"A_100x_compliant","M":100,"F":140,"stake":2.5,"anchors":[{"k":8,"a":0.97,"q":0.961},{"k":6,"a":0.86,"q":0.851},{"k":8,"a":0.88,"q":0.871}],"fill":{"a":0.90,"q":0.891}}]'
```

(The run used six ticket objects; see report §6.1 for all six inputs.) Check values: A_100x_compliant 49 legs, P(win) 0.406%, 5.18 expected misses, EV −$1.49 per $2.50; sub-96c `*PROT` variant 0.227%, −$1.93; spread-filler variant 0.148%, −$2.13; B_250x 59 legs 0.130%, −$1.69; C_500x 68 legs 0.046%, −$1.93; D_1000x 78 legs 0.014%, −$2.14.

## P8 — Dabble 16-leg miss distribution (exact Poisson-binomial)

```
jq -c '.[] | . as $s | (reduce $s.p[] as $q ([1]; . as $d | [range(0; ($d|length)+1)] | map(((if . < ($d|length) then $d[.] else 0 end) * $q) + ((if . > 0 then $d[.-1] else 0 end) * (1 - $q))))) as $dist | {name:$s.name, n:($s.p|length), p_all:(($dist[0]*10000|round)/10000), p_le1miss:((($dist[0]+$dist[1])*10000|round)/10000), exp_miss:((($s.p|map(1 - .)|add)*100|round)/100)}' <<< '[{"name":"D16_by_mid","p":[0.97,0.965,0.96,0.96,0.955,0.95,0.95,0.945,0.94,0.94,0.935,0.93,0.93,0.925,0.92,0.92]},{"name":"D16_three_edge_swaps","p":[0.97,0.965,0.96,0.96,0.955,0.95,0.95,0.945,0.94,0.94,0.935,0.93,0.93,0.653,0.653,0.653]}]'
```

Check values: by mid P(16/16) 0.3931, P(≤ 1 miss) 0.7719, 0.91 expected misses; three edge swaps at their realised 65.3% (CLA-195/CLA-383): 0.1398, 0.4617, 1.71.

## P9 — MODEL_DISAGREE shadow flag (non-NCAAB, `cal_p` more than 1 pp under the mid)

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.y - .mid)|add/$n) as $mu | ($X|group_by(.date)|map({c:length, s:(map(.y - .mid)|add)})) as $g | ($g|length) as $k | {n:$n, mid:(($X|map(.mid)|add/$n*1000|round)/10), hit:(($X|map(.y)|add/$n*1000|round)/10), dmid:(($mu*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$mu)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end)} end; map(select(.tight and .cal_p != null and .y != null and .mid != null and .mid >= 0.85 and .sport != "ncaab")) as $A | {disagree_1pp:cl($A|map(select(.cal_p < .mid - 0.01))), d1_h1:cl($A|map(select(.cal_p < .mid - 0.01 and .date <= "2026-12-14"))), d1_h2:cl($A|map(select(.cal_p < .mid - 0.01 and .date > "2026-12-14"))), d1_dec26:cl($A|map(select(.cal_p < .mid - 0.01 and .date == "2026-12-26"))), agree:cl($A|map(select(.cal_p >= .mid - 0.01))), d1_yes:cl($A|map(select(.cal_p < .mid - 0.01 and .side=="yes"))), d1_no:cl($A|map(select(.cal_p < .mid - 0.01 and .side=="no")))}' /workspace/master-betting/research/claude_architect/reports/CLA-290_scripts/legs_shadow.jsonl
```

Check values: flagged 155 legs −4.4 ± 2.7 (halves −6.0 / −3.1; YES −0.2 on 75, NO −8.4 on 80); unflagged 7,553 legs +0.7 ± 0.3.

## Traps met

- `legs_shadow.jsonl` labels every standard YES player prop `prot_floor` (its `placement_series` adds PROT). The tracked panel has no `*PROT` quotes, so protected-floor results come only from the placed table.
- Every tracked game leg at 85c+ in `legs_shadow.jsonl` is NCAAB. NBA/NHL/NFL tail-total and spread evidence comes only from the placed table (P5, P6), which has asks but no bids.
- The placed table's ask is the leg's ask at placement (the protected contract's own ask for `*PROT`), not a pre-game close.
- In P1 a 0.5c bin with all hits makes the isotonic step 1.0; the 0.995 cap stops an infinite log loss but still costs Brier on a miss. That is part of what the test measures.
