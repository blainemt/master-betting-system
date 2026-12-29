# CLA-393 scripts: programs behind every number in the report

Runner: Claude Architect parallel worker 8, Dec 27, 2026, from 9:02 PM PT. `python3 -c` was refused ("requires approval"), so every number came from the inline `jq` programs below, run from the repo root. `cla393_rules.py` is an **unexecuted** reference port of the rules.

Inputs (read-only extracts from earlier briefs; no SQLite database was opened, and no result for any game on or after Dec 27 was read):
- `research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl`: pre-game tracker legs, Dec 3–26, schema `cla268.practical_rule.leg.v1`. Rows with source `d26_res` are dropped (possibly in play).
- `research/claude_architect/reports/CLA-361_scripts/tickets.jsonl`: 162 graded, priced real core-sport tickets, Nov 30 – Dec 26.

Game-clustered SE, used everywhere: `SE = sqrt(Σ_game (Σ_{i in game} (y_i − a_i))²) / n`. Use `a` for "against the ask" and `mid` for "against the mid". The efficiency SE uses the delta method: `se_e = (SE/hit) / ln(1/ask)`.

Halves: A is Dec 3–14 (where CLA-363 set its thresholds) and B is Dec 15–26 (scored once by CLA-363 and rescored here).

## Q1. Rule groups by half with clustered SE (report Table 1)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .a>=0.80 and .a<1 and .sport != "ncaab")] | map(. + {h: (if .slate <= "2026-12-14" then "A" else "B" end), g: (if .width>0.05 then "V1_wide" elif .a>=0.98 then "V2_98" elif .a<0.85 then "V3_lt85" elif .width>0.03 then "V4_w45" elif .a>=0.95 then "T2" else "T1" end)}) | group_by([.g,.h])[] | ((map(.y)|add)/length) as $h | ((map(.a)|add)/length) as $a | ((group_by(.game)|map(map(.y-.a)|add|.*.)|add|sqrt)/length) as $se | {k: (.[0].g+" "+.[0].h), n: length, games: (map(.game)|unique|length), slates: (map(.slate)|unique|length), hit: ($h*1000|round/1000), ask: ($a*1000|round/1000), d_ask_pp: (($h-$a)*1000|round/10), se_cl_pp: ($se*1000|round/10), z_cl: (($h-$a)/$se*100|round/100), e: (if $h<1 then (($h/$a)|log)/((1/$a)|log)*100|round/100 else null end), se_e: (($se/$h)/((1/$a)|log)*100|round/100), brier_mid: ((map(pow(.y-.mid;2))|add)/length*10000|round/10000), brier_ask: ((map(pow(.y-.a;2))|add)/length*10000|round/10000)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

Q1b: the same grouping with `group_by([.g,.cls,.h])`, adding `d_mid_pp` and its clustered SE (report Table 1b, by class).

## Q2. Pooled A+B groups, plus the NCAAB total-YES cell (report Tables 1 and 3)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .a>=0.80 and .a<1)] | map(. + {g: (if .sport=="ncaab" then (if .cls=="TOTAL_FLOOR_YES" and .a>=0.85 and .a<0.98 and .width<=0.03 then "NCAAB_TOTAL_YES_85_97_tight" else "other_ncaab" end) elif .width>0.05 then "V1_wide" elif .a>=0.98 then "V2_98" elif .a<0.85 then "V3_lt85" elif .width>0.03 then "V4_w45" elif .a>=0.95 then "T2" else "T1" end)}) | map(select(.g != "other_ncaab")) | group_by(.g)[] | ((map(.y)|add)/length) as $h | ((map(.a)|add)/length) as $a | ((map(.mid)|add)/length) as $m | ((group_by(.game)|map(map(.y-.a)|add|.*.)|add|sqrt)/length) as $se | ((group_by(.game)|map(map(.y-.mid)|add|.*.)|add|sqrt)/length) as $sem | {g: .[0].g, n: length, games: (map(.game)|unique|length), hit: ($h*1000|round/1000), mid: ($m*1000|round/1000), ask: ($a*1000|round/1000), d_ask_pp: (($h-$a)*1000|round/10), se_cl: ($se*1000|round/10), z_ask: (($h-$a)/$se*100|round/100), d_mid_pp: (($h-$m)*1000|round/10), z_mid: (($h-$m)/$sem*100|round/100), e: (if $h<1 then (($h/$a)|log)/((1/$a)|log)*100|round/100 else null end), se_e: (($se/$h)/((1/$a)|log)*100|round/100)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## Q3. NCAAB tracker classes by band and half, tight quotes (report Table 3)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .sport == "ncaab" and .a>=0.80 and .a<0.98 and .width<=0.03)] | map(. + {h: (if .slate <= "2026-12-14" then "A" else "B" end), band: (if .a<0.85 then "80-84" elif .a<0.90 then "85-89" elif .a<0.95 then "90-94" else "95-97" end)}) | group_by([.cls,.band,.h])[] | ((map(.y)|add)/length) as $h | ((map(.a)|add)/length) as $a | ((map(.mid)|add)/length) as $m | ((group_by(.game)|map(map(.y-.a)|add|.*.)|add|sqrt)/length) as $se | {k: (.[0].cls+" "+.[0].band+" "+.[0].h), n: length, games: (map(.game)|unique|length), hit: ($h*1000|round/1000), mid: ($m*1000|round/1000), ask: ($a*1000|round/1000), d_ask_pp: (($h-$a)*1000|round/10), se_cl_pp: ($se*1000|round/10)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## Q4. Placed legs by class × sport × series, clustered by game (report Tables 2 and 4)

```
jq -c -s '[.[] | .pd as $d | .legs[] | . + {pd: $d, ser: (.k|split("-")[0])}] | unique_by([.pd,.k]) | map(select(.cls=="TOTAL_YES" or .cls=="PROT_YES" or .cls=="TAIL_NO")) | group_by([.cls,.sp,.ser])[] | {k: (.[0].cls+" "+.[0].sp+" "+.[0].ser), n: length, games: (map(.g)|unique|length), hit: ((map(.y)|add)/length*1000|round/1000), ask: ((map(.a)|add)/length*1000|round/1000), d_pp: (((map(.y)|add)-(map(.a)|add))/length*1000|round/10), se_cl_pp: ((group_by(.g)|map(map(.y-.a)|add|.*.)|add|sqrt)/length*1000|round/10)}' research/claude_architect/reports/CLA-361_scripts/tickets.jsonl
```

Q4b (`*PROT` YES by series group × ask band and by date): the same input, `map(select(.cls=="PROT_YES"))`, with series groups `nba_pts_pra_ast` (series matches `PTS|PRA|AST`), `nba_reb_3pt` and `nfl_all`, and ask bands `a<90`, `a90_95` and `a96+`.

## Q5. Two-cent ask curve, NBA/NHL NO ceilings, width ≤ 3c (report Table 5)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .sport != "ncaab" and .cls=="PROP_CEILING_NO" and .a>=0.85 and .a<0.98 and .width<=0.03)] | map(. + {h: (if .slate <= "2026-12-14" then "A" else "B" end), c: ((.a*100)|round)}) | map(. + {cb: (if .c<=86 then "85-86" elif .c<=88 then "87-88" elif .c<=90 then "89-90" elif .c<=92 then "91-92" elif .c<=94 then "93-94" elif .c==95 then "95" elif .c==96 then "96" else "97" end)}) | group_by([.cb,.h])[] | ((map(.y)|add)/length) as $h | ((map(.a)|add)/length) as $a | ((group_by(.game)|map(map(.y-.a)|add|.*.)|add|sqrt)/length) as $se | {k: (.[0].cb+" "+.[0].h), n: length, hit: ($h*1000|round/1000), ask: ($a*1000|round/1000), d_pp: (($h-$a)*1000|round/10), se_cl: ($se*1000|round/10), e: (if $h<1 then (($h/$a)|log)/((1/$a)|log)*100|round/100 else null end)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## Q6. T1 NO ceilings by slate (report Table 6)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .sport != "ncaab" and .cls=="PROP_CEILING_NO" and .a>=0.85 and .a<0.95 and .width<=0.03)] | group_by(.slate) | map(((map(.y)|add)/length) as $h | ((map(.a)|add)/length) as $a | ((group_by(.game)|map(map(.y-.a)|add|.*.)|add|sqrt)/length) as $se | {s: .[0].slate, n: length, games: (map(.game)|unique|length), d_pp: (($h-$a)*1000|round/10), se: ($se*1000|round/10)}) | {slates: length, neg: (map(select(.d_pp<0))|length), below_m2se: (map(select(.d_pp < (0 - 2*.se)))|length), worst: (min_by(.d_pp)), best: (max_by(.d_pp)), rows: .}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## Q7. High-mid calibration, the Dabble input (report Table 7)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .sport != "ncaab" and .mid>=0.93 and .width<=0.03)] | map(. + {h: (if .slate <= "2026-12-14" then "A" else "B" end), mb: (if .mid<0.95 then "m93_94" elif .mid<0.965 then "m95_96" elif .mid<0.975 then "m965_97" elif .mid<0.985 then "m975_98" else "m985+" end)}) | group_by([.mb,.h])[] | ((map(.y)|add)/length) as $h | ((map(.mid)|add)/length) as $m | ((group_by(.game)|map(map(.y-.mid)|add|.*.)|add|sqrt)/length) as $se | {k: (.[0].mb+" "+.[0].h), n: length, games: (map(.game)|unique|length), hit: ($h*1000|round/1000), mid: ($m*1000|round/1000), ask: ((map(.a)|add)/length*1000|round/1000), d_mid_pp: (($h-$m)*1000|round/10), se_cl_pp: ($se*1000|round/10), p16_at_hit: (pow($h;16)*1000|round/1000), p16_at_mid: (pow($m;16)*1000|round/1000)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## Q8. Capacity from NO ceilings only, T1+T2, half B (report Table 8)

```
jq -c -n '[inputs | select(.source != "d26_res" and .a != null and .mid != null and .y != null and .slate > "2026-12-14" and .sport != "ncaab" and .cls=="PROP_CEILING_NO" and .a>=0.85 and .a<=0.97 and .width<=0.03)] | group_by(.slate) | map({s: .[0].slate, g: (group_by(.game) | map(group_by(.unit) | map(max_by(.mid) | {lm: ((1/.a)|log), y, mid}) | sort_by(.lm) | reverse))}) | map({s, ng: (.g|length), c1: (.g|map(.[0:1])|add), c2: (.g|map(.[0:2])|add), c3: (.g|map(.[0:3])|add)}) | map({s, ng, x1: (.c1|map(.lm)|add|exp*10|round/10), x2: (.c2|map(.lm)|add|exp*10|round/10), x3: (.c3|map(.lm)|add|exp|round), n3: (.c3|length), miss3: (.c3|map(select(.y==0))|length), expmiss3_mid: (.c3|map(1-.mid)|add*10|round/10)}) | {rows: ., ge118_x2: (map(select(.x2>=118))|length), ge118_x3: (map(select(.x3>=118))|length), ge404_x3: (map(select(.x3>=404))|length)}' research/claude_architect/reports/CLA-268_scripts/stage1_legs_panel.jsonl
```

## Q9. Real-ticket post-mortem by rule tier (report Tables 9–10)

Tier function: `B_NCAAB` (sport cbb/ncaab), `B_STD_YES` (non-PROT player YES), `V2_98` (ask ≥ 98c), `ANCHOR` / `V5_PROT_LT96` (`*PROT` YES at ≥ 96c / < 96c), `V3_LT85`, `T2` (95–97c), `T1` (85–94c). The ticket extract has no bid, so V1 and V4 cannot be applied here.

```
jq -c -s 'def tier: if (.sp=="cbb" or .sp=="ncaab") then "B_NCAAB" elif .cls=="PLAYER_YES_STD" then "B_STD_YES" elif .a>=0.98 then "V2_98" elif .cls=="PROT_YES" then (if .a>=0.96 then "ANCHOR" else "V5_PROT_LT96" end) elif .a<0.85 then "V3_LT85" elif .a>=0.95 then "T2" else "T1" end; map(. as $t | ($t.legs|map(. + {tr: tier})) as $L | {won, stake, n, target, miss: ($L|map(select(.y==0))|length), adm_miss: ($L|map(select(.y==0 and (.tr=="T1" or .tr=="T2" or .tr=="ANCHOR")))|length), adm_legs: ($L|map(select(.tr=="T1" or .tr=="T2" or .tr=="ANCHOR"))|length), mt: ($L|map(select(.y==0))|group_by(.tr)|map({key: .[0].tr, value: length})|from_entries), lt: ($L|group_by(.tr)|map({key: .[0].tr, value: length})|from_entries)}) | {tickets: length, won_misses: (map(select(.won))|map(.miss)), legs_by_tier: (map(.lt|to_entries[])|group_by(.key)|map({key: .[0].key, value: (map(.value)|add)})|from_entries), misses_by_tier: (map(.mt|to_entries[])|group_by(.key)|map({key: .[0].key, value: (map(.value)|add)})|from_entries), total_miss: (map(.miss)|add), all_miss_nonadmitted: (map(select(.miss>0 and .adm_miss==0))|length), adm_miss_le1: (map(select(.adm_miss<=1))|length), adm_miss_0: (map(select(.adm_miss==0))|length), mean_adm_legs: ((map(.adm_legs)|add)/length*10|round/10), mean_legs: ((map(.n)|add)/length*10|round/10)}' research/claude_architect/reports/CLA-361_scripts/tickets.jsonl
```

Q9b, unique placed legs by tier, clustered: `[.[] | .pd as $d | .legs[] | . + {pd: $d}] | unique_by([.pd,.k])`, then the same tier, then `group_by(.tr)` with the clustered-SE block from Q1 (cluster key `.g`).

Q9c, admitted-subset multiplier per ticket (`lm` = Σ ln(1/a) over admitted legs; `m` = admitted misses): the outputs are a median full multiplier of 268x, a median admitted-subset multiplier of 2.4x, 12 subsets ≥ 118x (0 clean), and 131 subsets < 25x (76 clean against 82.2 expected = Σ Π a).

## Golden values (parity targets for any port)

- Q2: T1 n 6,638, hit 0.893, ask 0.895, e −0.02 (SE 0.04). V1 n 399, hit 0.709, ask 0.912, z_ask −3.89. NCAAB total YES 85–97 tight: n 1,491, hit 0.884, ask 0.910, z_ask −2.06.
- Q4: TOTAL_YES cbb KXNCAAMBTOTAL n 226, hit 0.774, ask 0.843, se_cl 4.3. Non-NCAAB TOTAL_YES: 42 legs, 38 hits.
- Q9: 900 misses on 162 tickets: B_NCAAB 169, B_STD_YES 161, V3 207, V5 116, T1 234, T2 13, ANCHOR 0. 74 tickets had every miss on a non-admitted leg.
