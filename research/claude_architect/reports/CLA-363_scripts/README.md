# CLA-363 scripts — programs behind every number in the report

Runner: Claude Architect parallel worker 5, Dec 27, 2026, 8:04–8:40 PM PT. `python3` needed approval and was not used.
Every number came from the inline `jq` programs below, run from the repo root. Inputs are read-only extracts from earlier briefs.
No SQLite database was opened. No results for games on or after Dec 27 were read.

Inputs:
- `research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl`: 34,514 pre-game leg rows, Dec 3–26, schema `cla268.practical_rule.leg.v1`. The `d26_res` source rows are dropped because they may be in play.
- `research/claude_architect/reports/CLA-361_scripts/tickets.jsonl`: 162 graded, fully priced real core-sport tickets, Nov 30 – Dec 26.

## P1. Calibration by price band × date half (report Table 1)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .a>=0.80 and .a<1)] | map(. + {h: (if .slate <= "2026-12-14" then "A_dec03_14" else "B_dec15_26" end), band: (if .a<0.85 then "80-84" elif .a<0.90 then "85-89" elif .a<0.95 then "90-94" elif .a<0.98 then "95-97" else "98-99" end), sp: (if .sport=="ncaab" then "ncaab" else "nba_nhl" end)}) | group_by([.sp,.band,.h])[] | {k: (.[0].sp+" "+.[0].band+" "+.[0].h), n: length, games: (map(.game)|unique|length), hit: ((map(.y)|add)/length*1000|round/1000), mid: ((map(.mid)|add)/length*1000|round/1000), ask: ((map(.a)|add)/length*1000|round/1000), brier_mid: ((map(pow(.y-.mid;2))|add)/length*10000|round/10000), brier_ask: ((map(pow(.y-.a;2))|add)/length*10000|round/10000), wide: (map(select(.width>0.03))|length)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## P2. Calibration by quote width, NBA/NHL, 85–97c (report Table 2)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .a>=0.85 and .a<0.98 and .sport != "ncaab")] | map(. + {h: (if .slate <= "2026-12-14" then "A" else "B" end), wb: (if .width<=0.01 then "w<=1c" elif .width<=0.03 then "w2-3c" elif .width<=0.05 then "w4-5c" else "w>5c" end)}) | group_by([.wb,.h])[] | {k: (.[0].wb+" "+.[0].h), n: length, hit: ((map(.y)|add)/length*1000|round/1000), mid: ((map(.mid)|add)/length*1000|round/1000), ask: ((map(.a)|add)/length*1000|round/1000), gap_mid_pp: (((map(.y)|add) - (map(.mid)|add))/length*1000|round/10), se_pp: ((map(.mid*(1-.mid))|add|sqrt)/length*1000|round/10)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## P3. Walk-forward rule groups on the held-out half Dec 15–26 (report Table 3)

The thresholds come from half A only: the 98c+ and over-5c cells failed there. Half B is scored once.

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .a>=0.80 and .a<1 and .slate > "2026-12-14")] | map(. + {g: (if .sport=="ncaab" then "X_ncaab_excluded" elif .width>0.05 then "V1_wide_gt5c" elif .a>=0.98 then "V2_ask98plus" elif .a<0.85 then "V3_below85" elif .width>0.03 then "V4_width4_5c" elif .a>=0.95 then "T2_95_97_tight" else "T1_85_94_tight" end)}) | group_by(.g)[] | {g: .[0].g, n: length, games: (map(.game)|unique|length), hit: ((map(.y)|add)/length*1000|round/1000), mid: ((map(.mid)|add)/length*1000|round/1000), ask: ((map(.a)|add)/length*1000|round/1000), hit_minus_ask_pp: (((map(.y)|add)-(map(.a)|add))/length*1000|round/10), brier_mid: ((map(pow(.y-.mid;2))|add)/length*10000|round/10000), brier_ask: ((map(pow(.y-.a;2))|add)/length*10000|round/10000), kappa_real: (((map(.y)|add)/length) as $h | if $h<1 then (((map(.a|log)|add)/length)/($h|log)*100|round/100) else null end)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## P4. Within-game vs cross-game co-miss (report Table 4)

One leg per (game, player), the safest rung (highest mid) in 85–97c. Within each slate, observed co-misses over all pairs are Σ_{i<j}(1−y_i)(1−y_j) = (S² − Q)/2, where S is the sum of the miss indicators and Q the sum of their squares. Expected co-misses use the same formula with 1 − mid.
Cross-game = all pairs on the slate − within-game pairs. The pooled version (no width filter) and the by-sport, by-half version (width ≤ 5c) are both in the report.

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .a>=0.85 and .a<0.98 and .player != null)] | group_by([.game,.player]) | map(max_by(.mid)) | group_by(.slate) | map({slate: .[0].slate, sp: .[0].sport, g: (group_by(.game) | map({o: ((map(1-.y)|add) as $s | (map(pow(1-.y;2))|add) as $q | ($s*$s-$q)/2), e: ((map(1-.mid)|add) as $s | (map(pow(1-.mid;2))|add) as $q | ($s*$s-$q)/2), np: (length*(length-1)/2)})), all: {o: ((map(1-.y)|add) as $s | (map(pow(1-.y;2))|add) as $q | ($s*$s-$q)/2), e: ((map(1-.mid)|add) as $s | (map(pow(1-.mid;2))|add) as $q | ($s*$s-$q)/2), np: (length*(length-1)/2)}}) | map({w_o: (.g|map(.o)|add), w_e: (.g|map(.e)|add), w_n: (.g|map(.np)|add), x_o: (.all.o - (.g|map(.o)|add)), x_e: (.all.e - (.g|map(.e)|add)), x_n: (.all.np - (.g|map(.np)|add))}) | {within_pairs: (map(.w_n)|add), within_obs: (map(.w_o)|add), within_exp: (map(.w_e)|add|round), within_ratio: (((map(.w_o)|add)/(map(.w_e)|add))*100|round/100), cross_pairs: (map(.x_n)|add), cross_obs: (map(.x_o)|add), cross_exp: (map(.x_e)|add|round), cross_ratio: (((map(.x_o)|add)/(map(.x_e)|add))*100|round/100)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

The by-sport, by-half variant (within-game pairs only, width ≤ 5c):

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .a>=0.85 and .a<0.98 and .width<=0.05 and .player != null)] | group_by([.game,.player]) | map(max_by(.mid)) | group_by([.sport, (if .slate <= "2026-12-14" then "A" else "B" end)]) | map({k: (.[0].sport + " " + (if .[0].slate <= "2026-12-14" then "A" else "B" end)), r: (group_by(.game) | map({o: ((map(1-.y)|add) as $s | (map(pow(1-.y;2))|add) as $q | ($s*$s-$q)/2), e: ((map(1-.mid)|add) as $s | (map(pow(1-.mid;2))|add) as $q | ($s*$s-$q)/2), np: (length*(length-1)/2)}))}) | .[] | {k, pairs: (.r|map(.np)|add), obs: (.r|map(.o)|add), exp: ((.r|map(.e)|add)*10|round/10), ratio: (((.r|map(.o)|add)/(.r|map(.e)|add))*100|round/100)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## P5. Real-ticket lint and placed-leg hit rate by class (report Tables 5–6)

```
jq -c -s 'map(. as $t | {won, stake, n, target, maxg: ($t.legs|group_by(.g)|map(length)|max), games: ($t.legs|map(.g)|unique|length), a98: ($t.legs|map(select(.a>=0.98))|length), prot_lo: ($t.legs|map(select(.cls=="PROT_YES" and .a<0.96))|length), ncaab: ($t.legs|map(select(.sp=="ncaab" or .sp=="cbb"))|length), expmiss: ($t.legs|map(1-.a)|add), misses: ($t.legs|map(select(.y==0))|length)}) | {tickets: length, wins: (map(select(.won))|length), staked: (map(.stake)|add*100|round/100), med_legs: (map(.n)|sort|.[length/2|floor]), share_maxg_ge4: ((map(select(.maxg>=4))|length)/length*100|round), share_a98: ((map(select(.a98>=1))|length)/length*100|round), share_prot_lo: ((map(select(.prot_lo>=1))|length)/length*100|round), share_expmiss_ge2: ((map(select(.expmiss>=2))|length)/length*100|round), compliant: (map(select(.maxg<=3 and .prot_lo==0 and .ncaab==0 and .expmiss<2))|length), mean_misses: ((map(.misses)|add)/length*10|round/10), mean_expmiss_ask: ((map(.expmiss)|add)/length*10|round/10)}' research/claude_architect/reports/CLA-361_scripts/tickets.jsonl

jq -c -s '[.[] | .pd as $d | .legs[] | . + {pd: $d}] | unique_by([.pd,.k]) | map(. + {c: (if .cls=="PROT_YES" then (if .a>=0.96 then "PROT_YES_96plus" else "PROT_YES_lt96" end) elif .a>=0.98 then (.cls+"_98plus") else (.cls+"_lt98") end)}) | group_by(.c)[] | {c: .[0].c, n: length, hit: ((map(.y)|add)/length*1000|round/1000), ask: ((map(.a)|add)/length*1000|round/1000), gap_pp: (((map(.y)|add)-(map(.a)|add))/length*1000|round/10)}' research/claude_architect/reports/CLA-361_scripts/tickets.jsonl
```

## P6. Slate capacity from T1 legs under game caps (report Table 7)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .slate > "2026-12-14" and .sport != "ncaab" and .a>=0.85 and .a<=0.94 and .width<=0.03)] | group_by(.slate) | map({s: .[0].slate, g: (group_by(.game) | map(group_by(.unit) | map(max_by(.mid) | (1/.a)|log) | sort | reverse))}) | map({s, c1: (.g|map(.[0:1]|add)|add), c2: (.g|map(.[0:2]|add)|add), c3: (.g|map(.[0:3]|add)|add), call: (.g|map(add)|add)}) | {per_slate: map({s, x1: (.c1|exp*10|round/10), x2: (.c2|exp*10|round/10), x3: (.c3|exp*10|round/10), x_all_units: (.call|exp|round)}), n_ge_118_cap3: (map(select(.c3>=4.77))|length), n_ge_118_all: (map(select(.call>=4.77))|length)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

Trap: an earlier draft summed `max_by(.mid)` per game and took the mean of that over slates. It reported a mean log-multiplier of 0.8 (about 2.2x) at 1 per game, which is the right order of magnitude. A second draft claimed "288 legs per slate" and was wrong; the measured figure is 432 T1 legs and 12.5 games per slate.

## Multiple-testing ledger

`multiple_testing_ledger.jsonl`: 49 rows, schema `cla363.mt_ledger.v1`.

## Golden values (for parity tests of any port)

- P3, `T1_85_94_tight`: n 3,458, hit 0.897, mid 0.888, ask 0.896, kappa_real 1.02. `V1_wide_gt5c`: n 226, hit 0.774, ask 0.914.
- P4 pooled: within 16,007 pairs, 139 observed vs 114 expected co-misses (ratio 1.21); cross 236,016 pairs, 1,554 vs 1,661 (ratio 0.94).
- P5: 162 tickets, 2 wins, $218.29 staked, 3 fully compliant tickets; `PROT_YES_lt96` n 296, hit 0.794 against an ask of 0.864.
