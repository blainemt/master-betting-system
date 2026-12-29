# CLA-782 scripts

All of this ran as inline `jq` (jq 1.7) from the repo root on 2026-12-28. `python3` was not allowed in this runner. Paths below are absolute in the original calls; `R` = `/workspace/master-betting/research/claude_architect/reports`.

| File | Contents |
|---|---|
| `nfl_twin_legs.jsonl` | NFL box-score twin legs (QBF, QBC, RBF, WRF, WRC), with prior-only thresholds |
| `a1_nfl_twin_pairs.json` | 45 pair classes: S (same team), O (opposing teams), X (adjacent-game placebo), with season splits |
| `nhl_twin_legs.jsonl` | NHL box twin legs (PC2, PC3, PF1, SF2) |
| `b1_nhl_twin_pairs.json` | 30 NHL pair classes, by month |
| `b2_nhl_twin_ceiling_calibration.json` | Poisson NO-ceiling calibration buckets |
| `c1_s751n1_walkforward.json` | S751-N1 week × class, fallers by date, expanding split |
| `d1_ticket_rows.json` | 252 placed tickets: p_ind, twin factor (`lt`), twin + NBA factor (`lf`), won |
| `d1_ticket_walkforward_summary.json` | Brier, log loss, factor buckets, windows |
| `d2_placed_pairs_vs_twin.json` | Twin classes on de-duplicated placed NFL/NHL pairs |
| `d3_placed_nhl_topgame.json` | NHL placed NO × NO pairs with top-game removal |
| `multiple_testing_ledger.jsonl` | 129 cells this pass |

## nfl_twin_legs

```
cat /workspace/master-betting/data/raw/nfl_week_20*.csv | jq -R -n -c 'def pct($a;$q): ($a|sort) as $s | $s[(($q*($s|length))|floor)]; def num: (tonumber? // 0); [inputs | select(startswith("player_id")|not) | gsub("\"[^\"]*\"";"") | split(",") | select(.[3]|test("^(QB|RB|WR|TE)$")) | select(.[8]=="REG" or .[8]=="POST") | {p:.[0],pos:.[3],s:(.[6]|num),k:((.[6]|num)*100+(.[7]|num)),g:.[9],t:.[10],att:(.[13]|num),py:(.[14]|num),car:(.[32]|num),ry:(.[33]|num),tg:(.[45]|num),rey:(.[46]|num)}] | map(select(.k < 202616 and .s>=2020)) | group_by(.p) | map(sort_by(.k) | . as $h | range(0;length) as $i | $h[$i] as $r | ($h[([0,$i-16]|max):$i]) as $pr | select(($pr|length)>=6) | $pr[-1] as $last | if $r.pos=="QB" then ($pr|map(select(.att>=15))) as $q | select($last.att>=15 and $last.t==$r.t and ($q|length)>=6) | ($q|map(.py)) as $v | {g:$r.g,t:$r.t,s:$r.s,k:$r.k,p:$r.p,ty:"QBF",th:pct($v;0.15),x:$r.py,miss:($r.py < pct($v;0.15))}, {g:$r.g,t:$r.t,s:$r.s,k:$r.k,p:$r.p,ty:"QBC",th:pct($v;0.85),x:$r.py,miss:($r.py > pct($v;0.85))} elif $r.pos=="RB" then select($last.car>=8 and ($pr|map(.car)|add/length)>=10) | ($pr|map(.ry)) as $v | {g:$r.g,t:$r.t,s:$r.s,k:$r.k,p:$r.p,ty:"RBF",th:pct($v;0.15),x:$r.ry,miss:($r.ry < pct($v;0.15))} else select($last.tg>=3 and ($pr|map(.rey)|add/length)>=40) | ($pr|map(.rey)) as $v | {g:$r.g,t:$r.t,s:$r.s,k:$r.k,p:$r.p,ty:"WRF",th:pct($v;0.15),x:$r.rey,miss:($r.rey < pct($v;0.15))}, {g:$r.g,t:$r.t,s:$r.s,k:$r.k,p:$r.p,ty:"WRC",th:pct($v;0.85),x:$r.rey,miss:($r.rey > pct($v;0.85))} end) | .[]' > R/CLA-782_scripts/nfl_twin_legs.jsonl
```

`k < 202616` drops 2026 week 16 and later (holdout).

## a1 (NFL pairs) and b1 (NHL pairs)

The same program runs over both leg files. NFL uses season `.s` and week `.k` for the placebo grouping; NHL uses month `.m` and date `.d`.

```
jq -s -c '(group_by([.s,.ty])|map({key:"\(.[0].s)\(.[0].ty)",value:((map(select(.miss))|length)/length)})|from_entries) as $m | def cls($a;$b;$pre): ([$a.ty,$b.ty]|sort|join("|")) as $c | {c:"\($pre):\($c)",s:$a.s,g:$a.g,j:(if $a.miss and $b.miss then 1 else 0 end),e:($m["\($a.s)\($a.ty)"]*$m["\($b.s)\($b.ty)"])}; ( [group_by(.g)[] | . as $L | range(0;length) as $i | range($i+1;length) as $j | select($L[$i].p != $L[$j].p) | cls($L[$i];$L[$j]; (if $L[$i].t==$L[$j].t then "S" else "O" end))] ) as $P | ( [group_by(.k)[] | group_by(.g) as $G | range(0;($G|length)-1) as $gi | $G[$gi][] as $a | $G[$gi+1][] as $b | cls($a;$b;"X")] ) as $X | ($P+$X) | group_by(.c) | map(. as $rows | (map(.j)|add) as $J | (map(.e)|add) as $E | ($J/$E) as $R | {c:.[0].c, pairs:length, games:(map(.g)|unique|length), joint:$J, exp:($E*10|round/10), R:($R*100|round/100), se:((group_by(.g)|map(((map(.j)|add) - $R*(map(.e)|add))|.*.)|add|sqrt)/$E*100|round/100), by_season:(group_by(.s)|map((map(.j)|add) as $j|(map(.e)|add) as $e|"\(.[0].s):\($j)/\($e*10|round/10)=\(if $e>0 then ($j/$e*100|round/100) else null end)"))})' R/CLA-782_scripts/nfl_twin_legs.jsonl > R/CLA-782_scripts/a1_nfl_twin_pairs.json
```

For NHL (b1): replace `.s` by `.m` in the marginal key and in `cls`, and `group_by(.k)` by `group_by(.d)`.

## nhl_twin_legs

```
cat /workspace/master-betting/data/raw/nhl_box/*.json | jq -n -c '[inputs | select(.gameDate < "2026-12-27") | . as $G | ("awayTeam","homeTeam") as $side | $G.playerByGameStats[$side] as $P | (($P.forwards // []) + ($P.defense // []))[] | {p:.playerId, t:$G[$side].abbrev, g:$G.id, d:$G.gameDate, m:($G.gameDate[0:7]), pts:(.points // 0), sog:(.sog // 0)}] | group_by(.p) | map(sort_by(.d) | . as $h | range(0;length) as $i | $h[$i] as $r | ($h[([0,$i-20]|max):$i]) as $pr | select(($pr|length)>=8) | ($pr|map(.pts)|add/length) as $mp | ($pr|map(.sog)|add/length) as $ms | {g:$r.g,t:$r.t,d:$r.d,m:$r.m,p:$r.p,mp:$mp,ms:$ms,pts:$r.pts,sog:$r.sog} as $b | (if $mp>=0.5 then $b+{ty:"PC2",miss:($r.pts>=2)} else empty end), (if $mp>=0.9 then $b+{ty:"PC3",miss:($r.pts>=3)} else empty end), (if $mp>=0.9 then $b+{ty:"PF1",miss:($r.pts==0)} else empty end), (if $ms>=3.0 then $b+{ty:"SF2",miss:($r.sog<2)} else empty end)) | .[]' > R/CLA-782_scripts/nhl_twin_legs.jsonl
```

## b2 (NHL Poisson calibration)

```
jq -s -c 'def pois($k;$l): reduce range(0;$k) as $i ({s:0,t:((0-$l)|exp)}; .s += .t | .t = .t*$l/($i+1)) | .s; [.[] | select(.ty=="PC2" or .ty=="PC3") | (if .ty=="PC2" then 2 else 3 end) as $k | . + {ph:pois($k;.mp)}] | map(. + {b:(if .ph>=0.95 then "95+" elif .ph>=0.90 then "90-95" elif .ph>=0.85 then "85-90" elif .ph>=0.80 then "80-85" else "lt80" end)}) | group_by([.ty,.b]) | map({ty:.[0].ty,b:.[0].b,n:length,games:(map(.g)|unique|length),pred:((map(.ph)|add/length)*1000|round/10),hit:((map(select(.miss|not))|length)/length*1000|round/10),brier:((map(((if .miss then 0 else 1 end)-.ph)|.*.)|add/length)*10000|round/10000),by_month:(group_by(.m)|map("\(.[0].m):\(length):\((map(select(.miss|not))|length)/length*1000|round/10)vs\((map(.ph)|add/length)*1000|round/10)"))})' R/CLA-782_scripts/nhl_twin_legs.jsonl > R/CLA-782_scripts/b2_nhl_twin_ceiling_calibration.json
```

## c1 (S751-N1 walk-forward)

```
jq -s -c 'def r1: . * 1000 | round / 10; map(select(.s == "nhl" and .d < "2026-12-27" and .t1 < .tip and (.a0-.b0) <= 0.0501 and .b0 >= 0.30 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30 and .a0 <= 0.99) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), dh:(((.a1+.b1)*100|round) - ((.a0+.b0)*100|round)), sd:(.l|split(":")[1])} | select(.m0 >= 0.85 and 0.90 > .m0 and (.l|startswith("KXNHLPTS")) and .sd=="no")) | map(. + {cls:(if .dh < 0 then "fell" elif .dh == 0 then "flat" else "rose" end), wk:(if .d <= "2026-12-07" then "W1 Dec03-07" elif .d <= "2026-12-14" then "W2 Dec08-14" elif .d <= "2026-12-21" then "W3 Dec15-21" else "W4 Dec22-26" end)}) | {by_week:(group_by([.wk,.cls]) | map({wk:.[0].wk, cls:.[0].cls, n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r1), m0:(map(.m0)|add/length|r1), m1:(map(.m1)|add/length|r1), r:(map(.y-.m1)|add/length|r1), brier_m1:(map((.y-.m1)|.*.)|add/length*10000|round/10000), brier_m0:(map((.y-.m0)|.*.)|add/length*10000|round/10000)})), fallers_by_date:(map(select(.cls=="fell")) | group_by(.d) | map({d:.[0].d, n:length, y:(map(.y)|add), r:(map(.y-.m1)|add/length|r1), m0_better:((map((.y-.m0)|.*.)|add) < (map((.y-.m1)|.*.)|add))})), expanding:( (map(.d)|unique) as $D | [range(3;$D|length) as $i | $D[$i] as $t | (map(select(.d < $t and .cls=="fell"))) as $tr | (map(select(.d == $t and .cls=="fell"))) as $te | select(($te|length)>0) | {d:$t, train_n:($tr|length), train_r:($tr|map(.y-.m1)|add/length|r1), test_n:($te|length), test_r:($te|map(.y-.m1)|add/length|r1)}])}' R/CLA-645_scripts/e645.jsonl > R/CLA-782_scripts/c1_s751n1_walkforward.json
```

Note: `dh` here is in whole cents ×2 via `(a+b)*100` (the same half-cent integer convention as CLA-751's R0-INT); only its sign is used.

## d1 (ticket rows) and d1 summary

```
jq -s -c 'def tm($e;$M): ([3,2,4] | map(. as $L | select(($e|length) > $L and (($e[0:$L] == $M[0:$L]) or ($e[0:$L] == $M[(($M|length)-$L):])))) | first) as $L | if $L == null then null else $e[0:$L] end; def ty($s): if ($s|test("NFLPASS")) then "QB" elif ($s|test("NFLREC")) then "REC" elif ($s|test("NFLRSH")) then "RB" elif ($s|test("NHL(PTS|GOAL|AST)")) then "SK" elif ($s|test("NBA(PTS|REB|AST|3PT|PRA|BLK|STL)")) then "NB" else "O" end; def rr($a;$b;$nba): if $a.sport != $b.sport then 1 elif $a.ent == $b.ent then (if $a.sport=="nba" and $nba then (if $a.side != $b.side then 0.5 elif $a.ser != $b.ser then 3.0 else 1 end) else 1 end) elif $a.sport=="nfl" and $a.unit==$b.unit and ([$a.ty,$b.ty]|sort)==["QB","REC"] then (if $a.dir != $b.dir then 0.30 elif $a.dir == -1 then 1.6 else 2.36 end) elif $a.sport=="nhl" and $a.ty=="SK" and $b.ty=="SK" then (if $a.unit==$b.unit then (if $a.dir != $b.dir then 0.63 elif $a.dir==1 then 1.5 else 1.27 end) elif $a.dir==1 and $b.dir==1 then 0.84 else 1 end) else 1 end; {nba:1.03,nhl:0.92,nfl:1.20,cbb:1.23} as $K | map(select(.slate_date < "2026-12-27" and .ticker != null and .combo != null)) | group_by(.combo) | map(select(all(.[]; .result|IN("hit","miss","void"))) | map(select(.result != "void" and .ask != null and .ask < 0.995)) | select(length >= 2) | map((.ticker|split("-")) as $p | ($p[0]|test("GAME|SPREAD|TOTAL|1H|1Q")) as $gm | (($p[0]|test("TOTAL")) and ($p[0]|test("TEAM")|not)) as $tot | ($p[0]|sub("PROT";"")) as $ser | . + {gt:$p[1], ser:$ser, ty:ty($ser), ent:(if $gm then ($p[2]|gsub("[0-9]";"")) else $p[2] end), kind:(if $gm then "G" else "P" end), q:((1-.ask)*($K[.sport] // 1)), unit:(if $tot then "GAME" elif $gm then ($p[2]|gsub("[0-9]";"")) else tm($p[2]; ($p[1][7:])) end), dir:(if .side == "yes" then -1 else 1 end)}) | . as $T | [range(0;$T|length) as $i | range($i+1;$T|length) as $j | $T[$i] as $a | $T[$j] as $b | select($a.gt == $b.gt and $a.kind=="P" and $b.kind=="P" and $a.unit != null and $b.unit != null) | {t:((rr($a;$b;false)-1)*$a.q*$b.q), f:((rr($a;$b;true)-1)*$a.q*$b.q)}] as $X | {c:$T[0].combo, d:$T[0].slate_date, n:length, sp:($T|map(.sport)|unique), won:(all(.[]; .result=="hit")), pi:(map([1-.q,0.001]|max|log)|add|exp), lt:($X|map(.t)|add // 0), lf:($X|map(.f)|add // 0)}) | map(. + {pt:([.pi*(.lt|exp),0.999]|min), pf:([.pi*(.lf|exp),0.999]|min)})' research/loss_autopsy/legs_all.jsonl > R/CLA-782_scripts/d1_ticket_rows.json

jq -c 'def L(p): if .won then (p|log) else ((1-p)|log) end; {n:length, wins:(map(select(.won))|length), brier_ind:(map((((if .won then 1 else 0 end)-.pi))|.*.)|add/length*100000|round/100000), brier_twin:(map((((if .won then 1 else 0 end)-.pt))|.*.)|add/length*100000|round/100000), brier_full:(map((((if .won then 1 else 0 end)-.pf))|.*.)|add/length*100000|round/100000), ll_ind:(map(L(.pi))|add/length*-10000|round/10000), ll_twin:(map(L(.pt))|add/length*-10000|round/10000), ll_full:(map(L(.pf))|add/length*-10000|round/10000), buckets:(map(. + {b:(if (.lt|exp) < 0.97 then "a_factor<0.97" elif (.lt|exp) <= 1.03 then "b_0.97-1.03" else "c_factor>1.03" end)}) | group_by(.b) | map({b:.[0].b, n:length, wins:(map(select(.won))|length), sum_pi:(map(.pi)|add*100|round/100), sum_pt:(map(.pt)|add*100|round/100), med_factor:(map(.lt|exp)|sort|.[length/2|floor]*1000|round/1000)})), windows:(group_by(.d >= "2026-12-10") | map({late:(.[0].d >= "2026-12-10"), n:length, wins:(map(select(.won))|length), sum_pi:(map(.pi)|add*100|round/100), sum_pt:(map(.pt)|add*100|round/100), sum_pf:(map(.pf)|add*100|round/100)})), won_rows:(map(select(.won))|map({c,d,n,pi:(.pi*1000|round/1000),f:(.lt|exp*1000|round/1000)}))}' R/CLA-782_scripts/d1_ticket_rows.json > R/CLA-782_scripts/d1_ticket_walkforward_summary.json
```

jq trap: a `{…} as $K;` binding followed by `;` does not compile (the first d1 attempt). Bindings must be followed by `|`, after all `def`s.

## d2 (placed pairs vs twin classes) and d3 (top-game removal)

d2 uses the d1 `tm`/`ty` helpers, a `cl($a;$b)` classifier returning the class labels shown in the report (`NFL_S_QBxREC_oppdir(0.30)`, …, `NHL_O_nono(0.84)`), restricted to NFL/NHL graded legs. Pairs are de-duplicated with `unique_by([.c, sorted ticker:side pair])`, and windows split at Dec 10. d3 restricts to NHL NO PTS/GOAL/AST legs, de-duplicates in the same way, groups by game token, sorts by joint misses, and reports R without the top 1 and top 3 games. Both full texts are in the session transcript; their structure is identical to d1 apart from the classifier and the aggregation.
