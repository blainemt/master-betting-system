# CLA-358 scripts — Leg-Selection Rules: By sport

Run from any directory with absolute paths. Every program was run inline as a single-line jq program on Dec 27, 2026, between 7:53 and 8:10 PM PT. Python was refused in this runner, so `by_sport_rules.py` is unexecuted. Its parity targets are the outputs below.

Inputs (all saved extracts from earlier briefs; no database opened; Dec 27 outcomes not read):

- `R=/workspace/master-betting/research/claude_architect/reports`
- `$R/CLA-173_scripts/wf_trk.jsonl`: tracked legs, Dec 8–25, 80–98c, width ≤ 5c, with mid `m`, ask `a`, game `g`.
- `$R/CLA-295_scripts/wf_plc.jsonl`: rows with `"kind":"leg"` are 7,272 unique placed legs, Nov 8–Dec 26 (`a` ask, `y` outcome, `sp`, `cls`, `sd`, `gk`, `d`).
- `$R/CLA-263_scripts/audit_tickets_graded.jsonl`: 568 graded tickets. Each leg has `sp`, `cls`, `a`, `o`.
- `$R/CLA-295_scripts/in_pool_dec27.jsonl`: 732 Dec 27 pool legs, last pre-game quote (`a`, `b`, `lty`).
- `$R/CLA-295_scripts/tickets_dec27.jsonl`: 23 Dec 27 tickets, pre-bet and fill fields.
- `$R/CLA-088_scripts/legs_u.jsonl`: Dabble unique legs.

## 1. Placed cells → `plc_band_cells.jsonl`

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'def bd: if .a == null then "na" elif .a < 0.80 then "lt80" elif .a < 0.85 then "80_85" elif .a < 0.90 then "85_90" elif .a < 0.95 then "90_95" elif .a < 0.98 then "95_98" else "98p" end; def per: if .d <= "2026-12-15" then "train" else "test" end; def st: length as $n | (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $a | (group_by(.gk) | map((map(.y - .a)|add)) | map(. * .) | add) as $ss | {n:$n, G:(map(.gk)|unique|length), D:(map(.d)|unique|length), hit:($h*1000|round/1000), ask:($a*1000|round/1000), gap_pp:(($h-$a)*1000|round/10), se_pp:((($ss|sqrt)/$n)*1000|round/10), brier_ask:(map((.y-.a)*(.y-.a))|add/$n*10000|round/10000)}; map(select(.a != null) + {bd:bd, per:per}) | [group_by(.per + "|" + .sp + "|" + .cls + "|" + .sd + "|" + .bd)[] | {k:(.[0].per + "|" + .[0].sp + "|" + .[0].cls + "|" + .[0].sd + "|" + .[0].bd)} + st] | .[]' > plc_band_cells.jsonl
```

Golden values:

| Cell | n | Gap | SE |
|---|---|---|---|
| `test\|nba\|prot_floor_yes\|yes\|90_95` | 245 | −6.7 | 2.9 |
| `test\|nba\|prop_no_ceiling\|no\|90_95` | 453 | −0.5 | — |

The file has 150 cell-halves.

## 2. Tracked cells → `trk_band_cells.jsonl`

```
jq -s -c 'def per: if .d <= "2026-12-17" then "train" else "test" end; def st: length as $n | (map(.y)|add/$n) as $h | (map(.m)|add/$n) as $m | (group_by(.g) | map((map(.y - .m)|add)) | map(. * .) | add) as $ss | {n:$n, G:(map(.g)|unique|length), D:(map(.d)|unique|length), hit:($h*1000|round/1000), mid:($m*1000|round/1000), gap_pp:(($h-$m)*1000|round/10), se_pp:((($ss|sqrt)/$n)*1000|round/10), brier_mid:(map((.y-.m)*(.y-.m))|add/$n*10000|round/10000)}; map(. + {per:per}) | [group_by(.per + "|" + .sp + "|" + .ty + "|" + .sd + "|" + .bd)[] | {k:(.[0].per + "|" + .[0].sp + "|" + .[0].ty + "|" + .[0].sd + "|" + .[0].bd)} + st] | .[]' $R/CLA-173_scripts/wf_trk.jsonl > trk_band_cells.jsonl
```

Sport-level summary: the same grouping by `per + sp`, with `b_mid` and `b_ask`. Golden values:

| Half · sport | n | Hit | Mid | Ask | Brier mid | Brier ask |
|---|---|---|---|---|---|---|
| test · nba | 2,841 | 0.878 | 0.877 | 0.887 | 0.1047 | 0.1049 |

The file has 113 cell-halves.

## 3. Protected-floor thresholds (printed only)

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'def s: {n:length, G:(map(.gk)|unique|length), hit:(if length > 0 then map(.y)|add/length*1000|round/1000 else null end), ask:(if length > 0 then map(.a)|add/length*1000|round/1000 else null end)}; map(select(.cls == "prot_floor_yes" and .a != null)) as $L | {by_date:($L|group_by(.sp + "|" + .d)|map({k:(.[0].sp + "|" + .[0].d)} + s)), thr:([0.80,0.85,0.88,0.90,0.92,0.94,0.96,0.97] | map(. as $t | {thr:$t, train:($L | map(select(.sp == "nba" and .d <= "2026-12-23" and .a >= $t)) | s), test:($L | map(select(.sp == "nba" and .d >= "2026-12-24" and .a >= $t)) | s)}))} | .by_date[], .thr[]'
```

Golden values:

| Threshold | Train | Test |
|---|---|---|
| 0.94 | 94 legs, 0.957 / 0.957 | 63 legs, 0.937 / 0.964 |
| 0.96 | 44 legs, 1.000 / 0.974 | 38 legs, 1.000 / 0.975 |

## 4. Rule v1 replay → `replay_rule_v1_placed.jsonl`

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'def rule: if .sp == "ncaab" then "B1_ncaab_excluded" elif .sp == "nhl" and .cls == "std_prop_yes" then "B2_nhl_yes_prop_no_prot_series" elif .cls == "std_prop_yes" then "B3_yes_prop_not_prot" elif .a < 0.85 then "B4_below_085" elif .a > 0.985 then "B5_above_0985" elif .cls == "prot_floor_yes" and .a < 0.96 then "B6_prot_below_096" elif .cls == "prop_no_ceiling" then "B7_player_no_ceiling_order" else "PASS" end; def s: length as $n | (map(.y)|add/$n) as $h | (map(.a)|add/$n) as $a | (group_by(.gk) | map((map(.y - .a)|add)) | map(. * .) | add) as $ss | {n:$n, G:(map(.gk)|unique|length), hit:($h*1000|round/1000), ask:($a*1000|round/1000), gap_pp:(($h-$a)*1000|round/10), se_pp:((($ss|sqrt)/$n)*1000|round/10), lneff:(($h/$a)|log*1000|round/1000), brier_ask:(map((.y-.a)*(.y-.a))|add/$n*10000|round/10000)}; map(select(.a != null) | . + {r:rule, per:(if .d <= "2026-12-15" then "train" else "test" end)}) | (group_by(.per + "|" + .r) | map({k:(.[0].per + "|" + .[0].r)} + s)), (map(select(.r == "PASS" or .r == "B7_player_no_ceiling_order")) | group_by(.per + "|" + .r + "|" + .sp) | map({k:(.[0].per + "|" + .[0].r + "|" + .[0].sp)} + s)) | .[]' > replay_rule_v1_placed.jsonl
```

"B7" here is a reporting label, not a block. In the report, ceilings pass under §5.2. The first replay, with ceilings inside PASS, gave:

| Half | Legs | Hit | Ask | lneff |
|---|---|---|---|---|
| test | 1,464 | 0.915 | 0.910 | +0.006 |
| train | 1,611 | 0.914 | 0.904 | +0.011 |

Golden value: B6 test, 492 legs, 0.846 / 0.901, SE 2.0.

## 5. Ticket level (printed only)

```
jq -s -c 'map(select(all(.legs[]; .a != null and (.o == "hit" or .o == "miss")))) | map({x:((.legs|map(if .o == "miss" then 1 else 0 end)|add) - (.legs|map(1 - .a)|add)), b6:(.legs|map(select(.cls == "prot_floor_yes" and .a < 0.96))|length), p96:(.legs|map(select(.cls == "prot_floor_yes" and .a >= 0.96))|length), b6miss:(.legs|map(select(.cls == "prot_floor_yes" and .a < 0.96) | (if .o == "miss" then 1 else 0 end) - (1 - .a))|add // 0), p96miss:(.legs|map(select(.cls == "prot_floor_yes" and .a >= 0.96) | (if .o == "miss" then 1 else 0 end) - (1 - .a))|add // 0)}) | (map(select(.b6 > 0))) as $P | (map(select(.b6 == 0))) as $Q | {prot_tickets:($P|length), mean_excess:($P|map(.x)|add/length*100|round/100), se:(($P|map(.x)|add/length) as $m | ($P|map((.x - $m)*(.x - $m))|add/(length - 1)/length)|sqrt*100|round/100), from_b6_legs:($P|map(.b6miss)|add/length*100|round/100), b6_legs_per_ticket:($P|map(.b6)|add/length*10|round/10), p96_legs:($P|map(.p96)|add), p96_excess_total:($P|map(.p96miss)|add*100|round/100), other_tickets:($Q|length), other_mean_excess:($Q|map(.x)|add/length*100|round/100), other_se:(($Q|map(.x)|add/length) as $m | ($Q|map((.x - $m)*(.x - $m))|add/(length - 1)/length)|sqrt*100|round/100)}' $R/CLA-263_scripts/audit_tickets_graded.jsonl
```

Golden output:

```
{"prot_tickets":57,"mean_excess":1.18,"se":0.3,"from_b6_legs":1.15,"b6_legs_per_ticket":16.2,"p96_legs":106,"p96_excess_total":-2.47,"other_tickets":291,"other_mean_excess":0.13,"other_se":0.11}
```

## 6. Same-game icc (printed only)

```
grep '"kind":"leg"' $R/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'map(select(.a != null and .a >= 0.80 and .a <= 0.99) | . + {r:(.y - .a)}) | group_by(.sp + "|" + .cls) | map(. as $L | ($L|map(.r*.r)|add/length) as $v | ($L|group_by(.gk)) as $gs | ($gs|map((map(.r)|add) as $s | (map(.r*.r)|add) as $q | ($s*$s - $q))|add) as $cross | ($gs|map(length*(length-1))|add) as $np | {k:($L[0].sp + "|" + $L[0].cls), legs:($L|length), games:($gs|length), pairs:$np, icc:(if $np > 0 then ($cross/$np/$v*1000|round/1000) else null end)}) | map(select(.pairs >= 20)) | .[]'
```

Golden values:

| Cell | icc |
|---|---|
| `nba\|game_line` | 0.144 |
| `ncaab\|game_line` | 0.224 |
| `nba\|prot_floor_yes` | 0.026 |

## 7. Dec 27 ticket value → `dec27_ticket_value.jsonl`

```
jq -s -c 'map((.legs|map(select(.b != null) | ((.a + .b)/2)|log)|add) as $lm | (.legs|map(.a|log)|add) as $la | {ticket, tm:.target_multiple, n:.n_legs, games:(.legs|map(.t|split("-")[1])|unique|length), lpg:((.n_legs/(.legs|map(.t|split("-")[1])|unique|length))*10|round/10), posted:(.posted_mult|round), filled:((.filled_mult // 0)|round), ftf:((.fill_to_fair // 0)*1000|round/1000), mid_over_ask:(($lm - $la)|exp*1000|round/1000), value_at_mid:(($lm|exp) * (.filled_mult // 0) * 1000|round/1000), stake:.all_in}) | sort_by(.value_at_mid) | .[]' $R/CLA-295_scripts/tickets_dec27.jsonl > dec27_ticket_value.jsonl
```

Golden values:

- Total stake $68.73; value at mid $14.75.
- `D27_PROT_A_1000X`: value 0.004.
- `D27_NBA_NO90_100X`: value 0.548.

## 8. Dec 27 pool build → `pool_build_v1.json`

This is the greedy program as run. Caps: game lines 1 per game (NHL 2); protected floors 3 per NBA game and 2 per NFL game; 4 legs per game; 1 leg per player; each leg on at most 2 tickets of the wave.

```
jq -s -c 'def cap_gl($s): if $s == "NHL" then 2 else 1 end; def cap_pr($s): if $s == "NBA" then 3 elif $s == "NFL" then 2 else 0 end; map(. + {sp:(.t|capture("^KX(?<s>NBA|NHL|NFL|NCAAF|NCAAMB|MLB)").s), m:((.a + .b)/2), w:(.a - .b), g:(.t|split("-")[1]), ser:(.t|split("-")[0]), pk:((.t|split("-")[2] // "")|sub("[0-9]+$";""))}) | map(select(.sp != "NCAAMB" and .w <= 0.05 and .a <= 0.985 and .m >= 0.85 and (if .lty == "prot_yes_floor" then .a >= 0.96 else true end))) | map(. + {gl:(.lty != "prot_yes_floor"), psk:(.g + "|" + .ser + "|" + .pk), plk:(.g + "|" + .pk)}) | group_by(.psk) | map(max_by(.m)) | sort_by([(0 - .m), (.a - .m)]) as $C | {schema:"cla358.pool_build.v1", eligible:($C|length), tickets:(reduce (100,250,500,1000) as $M ({used:{}, out:[]}; . as $st | (reduce $C[] as $c ({L:[], s:0, ng:{}, np:{}, nt:{}, pl:{}, done:false}; if .done or (($st.used[$c.t] // 0) >= 2) or ((.pl[$c.plk] // 0) >= 1) or ((.nt[$c.g] // 0) >= 4) or ($c.gl and ((.ng[$c.g] // 0) >= cap_gl($c.sp))) or (($c.gl|not) and ((.np[$c.g] // 0) >= cap_pr($c.sp))) then . else .L += [$c] | .s += (0 - ($c.a|log)) | .nt[$c.g] = ((.nt[$c.g] // 0) + 1) | .pl[$c.plk] = 1 | (if $c.gl then .ng[$c.g] = ((.ng[$c.g] // 0) + 1) else .np[$c.g] = ((.np[$c.g] // 0) + 1) end) | .done = (.s >= ($M|log)) end)) as $T | .out += [{M:$M, reached:$T.done, legs:($T.L|length), games:($T.L|map(.g)|unique|length), mult_ask:($T.s|exp*10|round/10), p_win_mid:(($T.L|map(.m|log)|add)|exp), legs_list:($T.L|map({t, sd, a, b, m, lty}))}] | reduce $T.L[] as $l (.; .used[$l.t] = ((.used[$l.t] // 0) + 1))) | .out)}' $R/CLA-295_scripts/in_pool_dec27.jsonl > pool_build_v1.json
```

Golden values:

| Build | Legs | Games | Multiplier | P(win) at mid |
|---|---|---|---|---|
| eligible pool | 155 | — | — | — |
| 100x | 75 | 35 | 22.6x, not reached | 0.0154 |
| 500x | 36 | 28 | 6.6x, reuse cap exhausted | — |

The relaxation variants in report §4.7 come from the same program with `$floor`, `$capgl` and `$prot` made parameters. In the variant runs, each variant ran alone, with no reuse cap and the protected cap at 3 for every sport. The `mid_over_ask` field printed by those runs had a sign error and is not used. Value is computed as `p_win_mid × mult_ask`.

## 9. Dabble by league (printed only)

```
jq -s -c 'map(select(.hit != null) | . + {pa:(.pinn // .book // .q // .pf)}) | map(select(.pa != null)) | group_by(.lg) | map({lg:.[0].lg, n:length, dates:(map(.date)|unique|length), hit:(map(.hit)|add/length*1000|round/1000), anchor:(map(.pa)|add/length*1000|round/1000), b_anchor:(map((.hit-.pa)*(.hit-.pa))|add/length*10000|round/10000), by:(group_by(.stat + "|" + .side)|map({k:(.[0].stat + "|" + .[0].side), n:length, hit:(map(.hit)|add/length*100|round), pa:(map(.pa)|add/length*100|round)})|map(select(.n >= 20)))}) | .[]' $R/CLA-088_scripts/legs_u.jsonl
```

Golden values:

| League | Legs | Hit | Anchor |
|---|---|---|---|
| NBA | 457 | 0.635 | 0.637 |
| NHL | 435 | 0.690 | 0.694 |
