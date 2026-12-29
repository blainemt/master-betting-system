# CLA-401 scripts: follow-through on CLA-362 (leg-selection rules from the GB-145 Findings)

Worker 5, 2026-12-27, from 9:12 PM PT. `python3` was refused in this runner, so every number comes from single-line inline `jq` programs run on extracts that earlier briefs had saved. Every program filters to dates before 2026-12-27; no result for Dec 27 or later was read. No database was opened, no RFQ or order was sent, and no secret was read. The Python in report §10 is a specification and **has not been executed**.

Paths: `R = /workspace/master-betting/research/claude_architect/reports`. Write outputs with absolute paths on both sides of the redirect (a `cd` plus `>` is refused in this runner).

## Inputs

| File | Rows used |
|---|---|
| `R/CLA-206_scripts/tl2.jsonl` | 6,079 unique placed legs (ask 0.80–0.995, NBA/NFL/NHL/NCAAF); 445 entity blocks |
| `R/CLA-361_scripts/tickets.jsonl` | 162 tickets (payout check, credit vs duplicate entities) |
| `R/CLA-079_scripts/obs.jsonl` | Settled fills (revenue by miss count; P2 re-run) |
| `R/CLA-268_scripts/stage1_legs_panel.jsonl` | 11,858 NBA/NHL tracker player legs with bid and ask (source `d26_res` dropped) |
| `R/CLA-088_scripts/legs_u.jsonl` | 893 unique graded Dabble legs |

## Outputs in this folder

| File | Built by |
|---|---|
| `q1_block_allhit.jsonl` | Q1 |
| `q2_rows.jsonl` | Q2 stage 1 (tracker player legs with mid, residual, bias-centred residual, team, player key) |
| `q2_tracker_pairs.jsonl` | Q2 stage 2 |
| `q3_dabble_pairs.jsonl` | Q3 |
| `q4_pair_walkforward.jsonl` | Q4 |
| `q5_legs_blocks.jsonl` | Q5 stage 1 (unique legs plus entity blocks) |
| `q5_block_walkforward.jsonl` | Q5 stage 2 |
| `q6_block_class_fold.json` | Q6 |

## Programs (as run)

**C0. One-miss payout check.**

```
jq -s -c 'group_by(.nm) | map({nm: .[0].nm, tickets: length, won: (map(select(.won==true))|length)})' R/CLA-361_scripts/tickets.jsonl
jq -s -c 'map(select(.src=="fill" and .outcome != null and .outcome.lg_complete == true)) | group_by(.outcome.lg_n_miss) | map({miss: .[0].outcome.lg_n_miss, fills: length, paid: (map(select(.outcome.revenue > 0))|length), won: (map(select(.outcome.won==true))|length), void_any: (map(select(.outcome.lg_n_void > 0))|length)}) | .[0:4]' R/CLA-079_scripts/obs.jsonl
```

**P6+. CLA-362 P6 re-run with zero-miss and one-miss counts.** This is the CLA-362 P6 body with `obs1`, `exp1`, `obs0`, `exp0` and `mean_k` added to the final object:

```
... | {entities: length, dates: (map(.d)|unique|length), obs2: (map(select(.miss>=2))|length), exp2: (map(1 - .p0 - .p1)|add), obs1: (map(select(.miss==1))|length), exp1: (map(.p1)|add), obs0: (map(select(.miss==0))|length), exp0: (map(.p0)|add), obs_miss: (map(.miss)|add), exp_miss: (map(.q|add)|add), mean_k: ((map(.k)|add)/length)}
```

**Q1. Block all-hit survival by fold, sport, direction and class** (tl2). The P6 block construction is reused, with `prot`/`yp` counts and fold `f` added. Then:

```
def summ(g): {g: g, blocks: length, dates: (map(.d)|unique|length), obs0: (map(select(.miss==0))|length), exp0: (map(.p0)|add), se: ((group_by(.d) | map(((map(select(.miss==0))|length) - (map(.p0)|add)) as $x | $x*$x) | add) | sqrt)}; [($B|summ("all")), ($B|group_by(.f)|map(summ(.[0].f))[]), ($B|group_by(.sp)|map(summ(.[0].sp))[]), ($B|group_by(.mix)|map(summ(.[0].mix))[]), ($B|group_by(.cl)|map(summ(.[0].cl))[])] | map(. + {o_minus_e: (.obs0 - .exp0), z: ((.obs0 - .exp0)/(.se+1e-9))}) | .[]
```

**P1c. Same-entity ρ on placed legs, raw and bias-centred.**

```
jq -s -c 'def blk(f): {s: (map(f)|add), q: (map(f*f)|add), sv: (map(.v|sqrt)|add), vv: (map(.v)|add)}; [.[] | select(.a != null and .a >= 0.80 and .a <= 0.995 and (.y == 0 or .y == 1) and .d < "2026-12-27" and (.sp|IN("nba","nfl","nhl","cfb")))] | unique_by(.d + .m + .s) | map((.m|split("-")) as $p | . + {r: (.a - .y), v: (.a * (1 - .a)), e: (.g + ":" + (if ($p|length) >= 4 then $p[2] else ($p[0]|sub("PROT";"")) end)), cell: (.sp + .cls + ((.a*20|floor)|tostring)), dir: (if (.cls=="PROT_YES" or .cls=="YES_PROP") then "F" elif .cls=="NO_CEIL" then "C" else ("G" + .s) end)}) | (group_by(.cell) | map({key: .[0].cell, value: ((map(.r)|add)/length)}) | from_entries) as $M | map(. + {rc: (.r - $M[.cell])}) as $X | def est(rows; f): (rows | group_by(.d) | map(. as $D | ($D | group_by(.e) | map(blk(f)))) | map({n: (map(.s*.s - .q)|add), dd: (map(.sv*.sv - .vv)|add)})) as $P | ($P|length) as $nd | (($P|map(.n)|add)/($P|map(.dd)|add)) as $rho | {rho: ($rho*1000|round/1000), se: (((($nd/($nd-1))*($P|map(pow(.n - $rho*.dd;2))|add))|sqrt)/($P|map(.dd)|add)*1000|round/1000)}; {legs: ($X|length), raw: est($X; .r), centred: est($X; .rc), raw_no_yes: est($X|map(select(.dir != "F")); .r), centred_no_yes: est($X|map(select(.dir != "F")); .rc), raw_yes_only: est($X|map(select(.dir == "F")); .r)}' R/CLA-206_scripts/tl2.jsonl
```

**Q2 stage 1. Tracker player-leg rows.**

```
jq -s -c '[.[] | select(.source != "d26_res" and .slate < "2026-12-27" and (.sport=="nba" or .sport=="nhl") and .player != null and .a != null and .b != null and .a >= 0.80 and .a <= 0.995 and (.y==0 or .y==1))] | unique_by(.slate + .tk + .sd) | map(. + {mid: ((.a + .b)/2)}) | map(. + {cell: (.sport + .cls + ((.mid*20|floor)|tostring))}) | (group_by(.cell) | map({key: .[0].cell, value: ((map(.y - .mid)|add)/length)}) | from_entries) as $DL | map({slate, game, sport, cls, stat, sd, a, b, mid, y, thr, pk: (.unit|split("|")[1]), tm: (.unit|split("|")[1][0:3]), r: (.y - .mid), rc: (.y - .mid - $DL[.cell]), v: (.mid*(1-.mid))}) | .[]' R/CLA-268_scripts/stage1_legs_panel.jsonl > R/CLA-401_scripts/q2_rows.jsonl
```

The panel's own `mid` field is null on some rows, so mid is recomputed from bid and ask.

**Q2 stage 2. Pair dependence by nested grouping** (player-stat-side ⊂ player-side ⊂ player ⊂ team ⊂ game ⊂ date):

```
jq -s -c 'def S(rows; f): (rows | group_by(f) | map({k: length, y: (map(.y)|add), yy: (map(.y*.y)|add), m: (map(.mid)|add), mm: (map(.mid*.mid)|add), r: (map(.r)|add), rr: (map(.r*.r)|add), c: (map(.rc)|add), cc: (map(.rc*.rc)|add), s: (map(.v|sqrt)|add), vv: (map(.v)|add)}) | {n: (map(.k*.k - .k)|add/2), YY: (map(.y*.y - .yy)|add/2), MM: (map(.m*.m - .mm)|add/2), RR: (map(.r*.r - .rr)|add/2), CC: (map(.c*.c - .cc)|add/2), VV: (map(.s*.s - .vv)|add/2)}); def DF(a; b): {n: (a.n - b.n), YY: (a.YY - b.YY), MM: (a.MM - b.MM), RR: (a.RR - b.RR), CC: (a.CC - b.CC), VV: (a.VV - b.VV)}; def perday: (group_by(.slate) | map(. as $d | S($d; .game+.pk+.stat+.sd) as $L | S($d; .game+.pk+.sd) as $PS | S($d; .game+.pk) as $P | S($d; .game+.tm) as $T | S($d; .game) as $G | S($d; .slate) as $W | {nested_same_stat: $L, cross_stat_same_side: DF($PS; $L), mixed_side_same_player: DF($P; $PS), teammate: DF($T; $P), opponent: DF($G; $T), cross_game: DF($W; $G)})); def agg($t): map(.[$t]) as $Q | ($Q|length) as $nd | ([($nd - 1), 1]|max) as $nd1 | (($Q|map(.n)|add) + 1e-12) as $n | (($Q|map(.VV)|add) + 1e-12) as $vv | (($Q|map(.RR)|add)/$vv) as $rho | (($Q|map(.CC)|add)/$vv) as $rhoc | (($Q|map(.YY - .MM)|add)/$n) as $ex | {type: $t, days: ($Q|map(select(.n > 0))|length), pairs: ($n|round), both_obs: (($Q|map(.YY)|add)/$n), both_exp_mid: (($Q|map(.MM)|add)/$n), excess_pp: (100*$ex), excess_se_pp: (100*(((($nd/$nd1)*($Q|map(pow((.YY - .MM) - .n*$ex;2))|add))|sqrt)/$n)), rho_mid: $rho, rho_se: ((((($nd/$nd1)*($Q|map(pow(.RR - $rho*.VV;2))|add))|sqrt)/$vv)), rho_centred: $rhoc, rhoc_se: ((((($nd/$nd1)*($Q|map(pow(.CC - $rhoc*.VV;2))|add))|sqrt)/$vv))}; . as $X | ["nba","nhl"][] as $sp | ($X|map(select(.sport==$sp))) as $R | ($R|perday) as $P | ["nested_same_stat","cross_stat_same_side","mixed_side_same_player","teammate","opponent","cross_game"][] as $t | ($P|agg($t)) + {sport: $sp, legs: ($R|length)}' R/CLA-401_scripts/q2_rows.jsonl > R/CLA-401_scripts/q2_tracker_pairs.jsonl
```

**Q3. Dabble pair dependence by direction.**

```
jq -s -c 'def S(rows; f): (rows | group_by(f) | map({k: length, y: (map(.y)|add), yy: (map(.y*.y)|add), m: (map(.mid)|add), mm: (map(.mid*.mid)|add), r: (map(.r)|add), rr: (map(.r*.r)|add), s: (map(.v|sqrt)|add), vv: (map(.v)|add)}) | {n: (map(.k*.k - .k)|add/2), YY: (map(.y*.y - .yy)|add/2), MM: (map(.m*.m - .mm)|add/2), RR: (map(.r*.r - .rr)|add/2), VV: (map(.s*.s - .vv)|add/2)}); def DF(a; b): {n: (a.n - b.n), YY: (a.YY - b.YY), MM: (a.MM - b.MM), RR: (a.RR - b.RR), VV: (a.VV - b.VV)}; def agg($t): map(.[$t]) as $Q | ($Q|length) as $nd | ([($nd - 1), 1]|max) as $nd1 | (($Q|map(.n)|add) + 1e-12) as $n | (($Q|map(.VV)|add) + 1e-12) as $vv | (($Q|map(.RR)|add)/$vv) as $rho | (($Q|map(.YY - .MM)|add)/$n) as $ex | {type: $t, pairs: ($n|round), both_obs: (($Q|map(.YY)|add)/$n*1000|round/1000), both_exp: (($Q|map(.MM)|add)/$n*1000|round/1000), rho: ($rho*1000|round/1000), rho_se: ((((($nd/$nd1)*($Q|map(pow(.RR - $rho*.VV;2))|add))|sqrt)/$vv)*1000|round/1000)}; [.[] | select(.date < "2026-12-27" and (.hit==0 or .hit==1) and .pf != null and (.lg|IN("nba","nhl","nfl","cfb","mlb")))] | unique_by(.date + (.player // "") + .stat + (.line|tostring) + .side) | map({d: .date, lg, ev, pl: (.player // ""), tm: (.team // ""), sd: .side, y: .hit, mid: .pf, r: (.hit - .pf), v: (.pf*(1-.pf))}) as $X | [["all","nba","nhl"][] as $sp | ($X|map(select($sp=="all" or .lg==$sp))) as $R | ($R|group_by(.d)|map(. as $d | S($d; .ev+.pl) as $P | S($d; .ev+.tm+.sd) as $TS | S($d; .ev+.tm) as $T | S($d; .ev+.sd) as $GS | S($d; .ev) as $G | S($d; .d) as $W | {same_player: $P, teammate_same_side: DF($TS; $P), teammate_mixed_side: DF($T; $TS), opponent_same_side: DF(DF($GS; $TS); {n:0,YY:0,MM:0,RR:0,VV:0}), opponent_mixed_side: DF(DF($G; $T); DF($GS; $TS)), cross_game: DF($W; $G)})) as $P | ["same_player","teammate_same_side","teammate_mixed_side","opponent_same_side","opponent_mixed_side","cross_game"][] as $t | ($P|agg($t)) + {sport: $sp, legs: ($R|length), days: ($R|map(.d)|unique|length)}] | .[]' R/CLA-088_scripts/legs_u.jsonl > R/CLA-401_scripts/q3_dabble_pairs.jsonl
```

Caveat: `teammate_same_side` subtracts the same-player pairs in total, including any same-player opposite-side pairs. There are 51 same-player pairs against 448 teammate same-side pairs, so the effect is small.

**Q3b. Dabble block survival** (same slip, same game, same side, 2+ legs):

```
jq -s -c '[.[] | select(.date < "2026-12-27" and (.hit==0 or .hit==1) and .pf != null and (.lg|IN("nba","nhl","nfl","cfb","mlb")) and .slip != null)] | (group_by(.lg) | map({key: .[0].lg, value: ((map(.hit - .pf)|add)/length)}) | from_entries) as $DL | [ (group_by(.slip + "|" + .ev + "|" + .side) | map(select(length >= 2)) | map({t: "same_game_same_side", lg: .[0].lg, d: .[0].date, k: length, y: (map(.hit)|min), e0: (map(.pf)|reduce .[] as $x (1; . * $x)), e1: (map(.pf + $DL[.lg])|reduce .[] as $x (1; . * $x))})[]), (group_by(.slip + "|" + (.player // "x") ) | map(select(length >= 2)) | map({t: "same_player", lg: .[0].lg, d: .[0].date, k: length, y: (map(.hit)|min), e0: (map(.pf)|reduce .[] as $x (1; . * $x)), e1: (map(.pf + $DL[.lg])|reduce .[] as $x (1; . * $x))})[]) ] | group_by(.t + .lg) | map({type: .[0].t, lg: .[0].lg, blocks: length, days: (map(.d)|unique|length), obs: (map(.y)|add), exp_engine: (map(.e0)|add*10|round/10), exp_bias_adj: (map(.e1)|add*10|round/10)}) | map(select(.blocks >= 5))' R/CLA-088_scripts/legs_u.jsonl
```

Caveat: `legs_u` is unique by leg, so a leg shared by two slips appears in only one. Block counts are therefore a lower bound.

**Q4. Pair walk-forward on the tracker panel** (fit ρ on Dec 3–14, score Dec 15–26):

```
jq -s -c 'def pairs: . as $g | [range(0; $g|length) as $i | range($i+1; $g|length) as $j | [$g[$i], $g[$j]]]; def typ: if .[0].pk == .[1].pk then (if .[0].stat == .[1].stat and .[0].sd == .[1].sd then "nested_same_stat" elif .[0].sd == .[1].sd then "cross_stat_same_side" else "mixed_side" end) else (if .[0].sd == .[1].sd then "teammate_same_side" else "teammate_mixed_side" end) end; [ (map(select(.sport=="nba")) | group_by(.slate+.game+.pk)[] | pairs[]), (map(select(.sport=="nhl")) | group_by(.slate+.game+.tm)[] | pairs[]) ] | map({sp: .[0].sport, t: typ, d: .[0].slate, h: (if .[0].slate < "2026-12-15" then "A" else "B" end), yy: (.[0].y * .[1].y), mm: (.[0].mid * .[1].mid), rr: (.[0].r * .[1].r), sv: ((.[0].v * .[1].v)|sqrt), lo: ([0, .[0].mid + .[1].mid - 1]|max), hi: ([.[0].mid, .[1].mid]|min)}) | group_by(.sp + .t) | map(. as $g | ($g|map(select(.h=="A"))) as $A | ($g|map(select(.h=="B"))) as $B | (($A|map(.rr)|add) / (($A|map(.sv)|add) + 1e-12)) as $rho | ($B|map(. + {pc: ([([.mm + $rho*.sv, .lo]|max), .hi]|min)})) as $Bp | ($Bp|group_by(.d)|map({n: length, dif: (map(pow(.yy - .mm;2) - pow(.yy - .pc;2))|add)})) as $D | ($Bp|length) as $n | {sport: $g[0].sp, type: $g[0].t, pairs_A: ($A|length), rho_A: ($rho*1000|round/1000), pairs_B: $n, days_B: ($D|length), obs_B: (($Bp|map(.yy)|add)/($n+1e-12)*1000|round/1000), pred_ind_B: (($Bp|map(.mm)|add)/($n+1e-12)*1000|round/1000), pred_rho_B: (($Bp|map(.pc)|add)/($n+1e-12)*1000|round/1000), brier_ind: (($Bp|map(pow(.yy - .mm;2))|add)/($n+1e-12)*100000|round/100000), brier_rho: (($Bp|map(pow(.yy - .pc;2))|add)/($n+1e-12)*100000|round/100000), gain_x1e4: ((($D|map(.dif)|add)/($n+1e-12))*10000*100|round/100), gain_se_x1e4: ((((($D|length)/(([($D|length)-1,1]|max)))*($D|map(pow(.dif - .n*(($D|map(.dif)|add)/($n+1e-12));2))|add))|sqrt)/($n+1e-12)*10000*100|round/100)}) | .[]' R/CLA-401_scripts/q2_rows.jsonl > R/CLA-401_scripts/q4_pair_walkforward.jsonl
```

jq trap: `[[a, b]|max, .hi]` parses as `[a, b] | (max, .hi)`. Parenthesise `([a, b]|max)`.

**Q5 stage 1. Unique legs plus entity blocks.**

```
jq -s -c '[.[] | select(.a != null and .a >= 0.80 and .a <= 0.995 and (.y == 0 or .y == 1) and .d < "2026-12-27" and (.sp|IN("nba","nfl","nhl","cfb")))] | map((.m|split("-")) as $p | . + {e: (.g + ":" + (if ($p|length) >= 4 then $p[2] else ($p[0]|sub("PROT";"")) end)), cell: (.sp + .cls + ((.a*20|floor)|tostring)), dir: (if (.cls=="PROT_YES" or .cls=="YES_PROP") then "F" elif .cls=="NO_CEIL" then "C" else ("G" + .s) end)}) | (unique_by(.d + .m + .s) | map({kind: "leg", d, m, s, a, y, e, cell, dir, sp, cls})) as $L | (group_by(.tk + .e) | map(select(length >= 2) | unique_by(.m + .s) | select(length >= 2) | {kind: "block", d: .[0].d, e: .[0].e, sp: .[0].sp, k: length, allhit: (if (map(.y)|min) == 1 then 1 else 0 end), legs: map({a, cell, dir, cls})}) | group_by(.d + .e) | map(max_by(.k))) as $B | ($L + $B)[]' R/CLA-206_scripts/tl2.jsonl > R/CLA-401_scripts/q5_legs_blocks.jsonl
```

**Q5 stage 2. Block walk-forward, M0 / M1 / M2.** Training uses only legs dated before the fold start. δ is shrunk by n/(n + 20). ρ is split into same-direction and mixed pairs.

```
jq -s -c '(map(select(.kind=="leg"))) as $L | (map(select(.kind=="block"))) as $B | def clip: if . < 0.01 then 0.01 elif . > 0.999 then 0.999 else . end; [{f: "F2", s: "2026-12-01", t: "2026-12-14"}, {f: "F3", s: "2026-12-14", t: "2026-12-27"}] | map(. as $F | ($L|map(select(.d < $F.s))) as $TR | ($TR|group_by(.cell)|map({key: .[0].cell, value: ((map(.y - .a)|add)/(length + 20))})|from_entries) as $DL | ($TR|map(. + {rc: (.y - .a - ($DL[.cell] // 0)), v: (.a*(1-.a))})|group_by(.d + .e)|map(. as $g | [range(0; $g|length) as $i | range($i+1; $g|length) as $j | {sd: ($g[$i].dir == $g[$j].dir), rr: ($g[$i].rc * $g[$j].rc), sv: (($g[$i].v * $g[$j].v)|sqrt)}])|add) as $PR | (($PR|map(select(.sd))|map(.rr)|add)/($PR|map(select(.sd))|map(.sv)|add)) as $rs | (($PR|map(select(.sd|not))|map(.rr)|add)/(($PR|map(select(.sd|not))|map(.sv)|add) + 1e-12)) as $rm | ($B|map(select(.d >= $F.s and .d < $F.t))|map(. as $b | ($b.legs|map(. + {p: ((.a + ($DL[.cell] // 0))|clip)})) as $q | ($q|map(.a)|reduce .[] as $x (1; . * $x)) as $m0 | ($q|map(.p)|reduce .[] as $x (1; . * $x)) as $m1 | ([range(0; $q|length) as $i | range($i+1; $q|length) as $j | (if $q[$i].dir == $q[$j].dir then $rs else $rm end) * (($q[$i].p*(1-$q[$i].p)*$q[$j].p*(1-$q[$j].p))|sqrt) / ($q[$i].p * $q[$j].p)]|add) as $lift | ([($m1 * (1 + $lift)), ($q|map(.p)|min)]|min|clip) as $m2 | {d: $b.d, y: $b.allhit, m0: $m0, m1: $m1, m2: $m2})) as $T | ($T|length) as $n | def br(k): ($T|map(pow(.y - .[k];2))|add/$n); def ll(k): ($T|map(if .y == 1 then (0 - (.[k]|log)) else (0 - ((1 - .[k])|log)) end)|add/$n); ($T|group_by(.d)|map(map(pow(.y - .m0;2) - pow(.y - .m2;2))|add)) as $DD | ($DD|length) as $nd | {fold: $F.f, train_legs: ($TR|length), rho_same_dir: ($rs*1000|round/1000), rho_mixed: ($rm*1000|round/1000), blocks: $n, days: $nd, obs_allhit: (($T|map(.y)|add)/$n*1000|round/1000), pred_m0: (($T|map(.m0)|add)/$n*1000|round/1000), pred_m1: (($T|map(.m1)|add)/$n*1000|round/1000), pred_m2: (($T|map(.m2)|add)/$n*1000|round/1000), brier_m0: (br("m0")*10000|round/10000), brier_m1: (br("m1")*10000|round/10000), brier_m2: (br("m2")*10000|round/10000), ll_m0: (ll("m0")*10000|round/10000), ll_m1: (ll("m1")*10000|round/10000), ll_m2: (ll("m2")*10000|round/10000), brier_gain_m2_vs_m0_x1e4: (($DD|add)/$n*1e6|round/100), gain_se_x1e4: (((($nd/([$nd - 1, 1]|max))*($DD|map(pow(. - ($DD|add)/$nd;2))|add))|sqrt)/$n*1e6|round/100)}) | .[]' R/CLA-401_scripts/q5_legs_blocks.jsonl > R/CLA-401_scripts/q5_block_walkforward.jsonl
```

**Q6. Block survival by stack class and period.**

```
jq -s -c 'map(select(.kind=="block")) | map(. + {p0: (.legs|map(.a)|reduce .[] as $x (1; . * $x)), f: (if .d < "2026-12-01" then "F1" elif .d < "2026-12-14" then "F2" else "F3" end), cl: (if (.legs|map(.cls)|any(. == "YES_PROP")) then "has_unprot_yes" elif (.legs|map(.cls)|any(. == "PROT_YES")) then (if (.legs|map(select(.cls=="PROT_YES"))|all(.a >= 0.96)) then "prot_96plus_only" else "has_prot_under96" end) else "no_yes_props" end)}) | group_by(.cl + (if .f == "F1" then "_F1" else "_F2F3" end)) | map({cls: .[0].cl, folds: (if .[0].f == "F1" then "F1" else "F2+F3" end), blocks: length, days: (map(.d)|unique|length), obs: (map(.allhit)|add), exp: (map(.p0)|add*10|round/10), se: ((group_by(.d)|map(((map(.allhit)|add) - (map(.p0)|add)) as $x | $x*$x)|add|sqrt)*10|round/10)}) | map(. + {z: (((.obs - .exp)/(.se + 1e-9))*100|round/100)})' R/CLA-401_scripts/q5_legs_blocks.jsonl > R/CLA-401_scripts/q6_block_class_fold.json
```

**C1. Credit share by duplicate entities** (CLA-361 tickets). Duplicates are counted per ticket as legs minus distinct entities. Two stratifications were run, by leg count (<30, 30–44, 45+) and by maximum legs in one game (≤6, 7–12, 13+), each splitting duplicates into 0 against 1+ (or 0 / 1–5 / 6+). The median of `Π ask / P` is reported.

## Golden values

- C0: 33 one-miss fills, 0 paid; 10 one-miss tickets, 0 won.
- P6+: 445 blocks; obs2 27 against 7.094; obs1 68 against 86.264; obs0 350 against 351.642; misses 125 against 100.63; mean k 2.330.
- P1c: raw 0.166 (0.022); centred 0.163 (0.020); no-YES 0.193 (0.028); YES-only 0.408 (0.046).
- Q1 all: obs0 350 against 351.64, SE 7.95, z −0.21. F1 +6.14 (z 1.12), F2 −1.19 (−0.34), F3 −6.59 (−1.44).
- Q2 NBA (10,212 legs, 18 days): nested 0.572 (0.056); cross-stat same side 0.122 (0.015); opposite sides −0.092 (0.011); teammates 0.004; opponents 0.002; cross-game 0.001. NHL (1,647 legs): teammates 0.119 (0.021).
- Q3: same player 0.384 (0.058); NHL opponents same side 0.258 (0.072); NHL opponents opposite sides −0.048 (0.056).
- Q3b: NHL 104 blocks, 51 observed against 50.3 (engine) and 47.0 (bias-adjusted); NBA 111 blocks, 37 against 40.5 and 39.3.
- Q4: NBA cross-stat ρ_A 0.120; B 8,482 pairs; Brier 0.15751 → 0.15723.
- Q5: F2 observed 0.760, M0 0.784, M2 0.808; F3 observed 0.760, M0 0.789, M2 0.809.
- Q6, F2+F3: `*PROT` < 96¢ 86 against 92.9; unprotected YES 22 against 24.9; compliant 101 against 97.6.

## Multiple-testing ledger (this brief)

94 cells: Q1 12, Q2 12, Q3 18, Q4 7, Q5 6, Q6 7, P1/P2/P6 re-runs 10, credit tables 15, Dabble blocks 3, fills by miss count 4. The Bonferroni bar is |z| ≥ 3.47. No survival-level result clears it, and nothing is promoted.
