# CLA-330 analysis passes, as run

Every pass below ran as one inline, single-line `jq` command on 2026-12-27 between 16:05 and 16:16 PT.
`python3` and `jq -f` are refused in this runner, so nothing here was run from a file.

Paths: `R` = `/workspace/master-betting/research/claude_architect/reports`, `D` = `/workspace/master-betting/data`.
The program bodies are copied verbatim from the session. Input and output paths are shortened with `R` and `D`
(the runs used the full absolute paths, with no `cd`).

Shared helper used by most passes (date- or game-clustered mean and standard error, printed in percentage points):

```
def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C};
```

Reading note: when a cell has one cluster (`c` = 1) the printed `se` is 0, and when every leg in a cell hit the
printed `se` only reflects spread in the rated probabilities. Neither is a usable standard error.

---

## 0. Base table: `rows330.jsonl`

Inputs (one `cat` stream): `R/CLA-235_scripts/wf235.jsonl`, `R/CLA-235_scripts/feat235.jsonl`,
`R/CLA-235_scripts/pg235.jsonl`, `R/CLA-141_scripts/tot141.jsonl`. Output: `R/CLA-330_scripts/rows330.jsonl`
(2,507 rows). Program: `build_rows330.jq` (run as `cat … | jq -n -c '<body>' > rows330.jsonl`). Re-run by the
packaging step and compared with `cmp`: identical.

Summary printed after the build:

```
jq -s -c '{n:length, f85:(map(select(.f85!=null))|length), f90:(map(select(.f90!=null))|length), c90:(map(select(.c90!=null))|length), pc_null:(map(select(.pc==null))|length), pc_out:(map(select(.pc!=null and .pc.played==false))|length), pc_self:(map(select(.pc!=null and .pc.id==.id))|length), sp_null:(map(select(.sp==null))|length), dates:(map(.d)|unique|length), games:(map(.g)|unique|length), gapd:(map(select(.pc!=null and .pc.played==false)|.pc.gap)|group_by(.)|map([.[0],length]))}' R/CLA-330_scripts/rows330.jsonl
```

## 0b. Spread sign check (no output file)

Inputs: `cat R/CLA-235_scripts/pg235.jsonl R/CLA-141_scripts/tot141.jsonl`.

```
jq -n -c 'reduce inputs as $r ({pt:{},tot:[]}; if ($r|has("dt")) then .pt[$r.g+"|"+$r.t] += $r.pts else .tot += [$r] end) | . as $S | [$S.tot[] | {hm:(($S.pt[.id+"|"+.h] // null) as $h | ($S.pt[.id+"|"+.a] // null) as $a | if $h==null or $a==null then null else $h-$a end), sp:.sp, mres:.mres}] | map(select(.hm != null)) | {n:length, plus:(map(select(((.hm + .sp) - .mres | fabs) < 0.01))|length), minus:(map(select(((.hm - .sp) - .mres | fabs) < 0.01))|length), home_fav_wins:(map(select(.sp < 0))| {n:length, hm:(map(.hm)|add/length)}), home_dog:(map(select(.sp > 0))| {n:length, hm:(map(.hm)|add/length)})}'
```

## R1. Real Kalshi legs by creation tier (no output file)

Input: `R/CLA-145_scripts/legs145.jsonl`.

```
jq -s -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; def tr: if .scs < 0.19 then "low" elif .scs >= 0.34 then "high" else "mid" end; map(select(.bid != null and .ask != null and .bid > 0 and (.ask - .bid) < 0.05)) | map(. + {tr: tr, mid: ((.ask+.bid)/2)}) | . as $all | ([["a90",0.90,1.0],["b85_95",0.85,0.95]][] | . as [$lab,$lo,$hi] | ($all | map(select(.ask >= $lo and .ask <= $hi)) | group_by([.d,.id,.mk,.side]) | map(if .[0].side=="yes" then max_by(.k) else min_by(.k) end)) | group_by([.mk,.side,.tr])[] | {band:$lab, mk:.[0].mk, side:.[0].side, tr:.[0].tr, pl:(map(.id)|unique|length), hit:(map(.hit)|add/length*1000|round/10), ask:(map(.ask)|add/length*1000|round/10), vs_ask:cl(.hit - .ask; .d), vs_mid:(cl(.hit - .mid; .d)|[.m,.se])})'
```

## P1. Floors and ceilings by primary-creator status → `p1_creator_out.jsonl`

Input: `R/CLA-330_scripts/rows330.jsonl`.

```
jq -s -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; def row($leg): cl(.[$leg].y - .[$leg].p; .g) + {hit:(map(.[$leg].y)|add/length*1000|round/10), rated:(map(.[$leg].p)|add/length*1000|round/10), dmin:(map(.min - .min20)|add/length*10|round/10), dpts:(map(.pts - .m20)|add/length*10|round/10), pl:(map(.id)|unique|length)}; map(. + {po:(if .pc.id==.id then "self" elif .pc.played then "in" elif .pc.gap==0 then "out_fresh" else "out_cont" end), role:(if .rk==null then "r_new" elif .rk<=1 then "r1" elif .rk<=3 then "r2_3" else "r4p" end)}) | . as $A | ( (["f85","f90","c90"][] as $leg | $A | map(select(.[$leg] != null)) | ( (group_by(.po)[] | {leg:$leg, k:.[0].po} + row($leg)), (map(select(.po != "self")) | group_by([.po,.tier])[] | {leg:$leg, k:(.[0].po+"|"+.[0].tier)} + row($leg)), (map(select(.po != "self")) | group_by([.po,.role])[] | {leg:$leg, k:(.[0].po+"|"+.[0].role)} + row($leg)) )), ($A | group_by(.po)[] | {leg:"all_rows", k:.[0].po, n:length, dmin:(map(.min - .min20)|add/length*10|round/10), dpts:(map(.pts - .m20)|add/length*10|round/10), dfga:(map(.fga)|add/length*10|round/10)}) )'
```

Note: `dfga` in the `all_rows` lines is mean field-goal attempts in the game, not a difference from the
player's own mean.

## P2. Floors by tier, star status and spread bucket → `p2_tier_spread.jsonl`

Input: `R/CLA-330_scripts/rows330.jsonl`.

```
jq -s -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; def row($leg): cl(.[$leg].y - .[$leg].p; .g) + {hit:(map(.[$leg].y)|add/length*1000|round/10), rated:(map(.[$leg].p)|add/length*1000|round/10), dmin:(map(.min - .min20)|add/length*10|round/10), lowmin:(map(if .min < 0.75*.min20 then 1 else 0 end)|add/length*1000|round/10), pl:(map(.id)|unique|length)}; map(. + {sb:(if .sp <= (0-8) then "fav8" elif .sp >= 8 then "dog8" else "close" end), star:(if .tier=="high" and .m20>=20 then "star_creator" elif .m20>=20 then "star_other" else "non_star" end)}) | . as $A | (["f85","f90"][] as $leg | $A | map(select(.[$leg] != null)) | ( (group_by(.sb)[] | {leg:$leg, k:.[0].sb} + row($leg)), (group_by([.tier,.sb])[] | {leg:$leg, k:(.[0].tier+"|"+.[0].sb)} + row($leg)), (group_by([.star,.sb])[] | {leg:$leg, k:(.[0].star+"|"+.[0].sb)} + row($leg)), (group_by(.star)[] | {leg:$leg, k:.[0].star} + row($leg)), (group_by(.tier)[] | {leg:$leg, k:.[0].tier} + row($leg)) ))'
```

## P3. Pair dependence of points floors → `p3_pairs.jsonl`

Input: `R/CLA-330_scripts/rows330.jsonl`.

```
jq -s -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/1000), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/1000), c:$C}; def pr: {bm:(map(.bm)|add), ebm:(map(.ebm)|add*10|round/10)}; map(select(.f85 != null) | {g,d,t,id,tier,pcself:(.pc.id==.id), y:.f85.y, p:.f85.p, z:((.f85.y - .f85.p)/((.f85.p*(1-.f85.p))|sqrt))}) | . as $L | [ $L | group_by(.g)[] | . as $G | range(0; length) as $i | range($i+1; length) as $j | $G[$i] as $a | $G[$j] as $b | {g:$a.g, typ:(if $a.t==$b.t then "tm" else "opp" end), tp:([$a.tier,$b.tier]|sort|join("-")), pcpair:(if $a.t==$b.t and ($a.pcself or $b.pcself) then 1 else 0 end), zz:($a.z*$b.z), bm:((1-$a.y)*(1-$b.y)), ebm:((1-$a.p)*(1-$b.p))} ] as $P | [ $L | group_by(.d)[] | . as $G | range(0; length) as $i | range($i+1; length) as $j | $G[$i] as $a | $G[$j] as $b | select($a.g != $b.g) | {d:$a.d, zz:($a.z*$b.z), bm:((1-$a.y)*(1-$b.y)), ebm:((1-$a.p)*(1-$b.p))} ] as $X | ( ($P | group_by(.typ)[] | {k:.[0].typ} + cl(.zz; .g) + pr), ($P | map(select(.typ=="tm")) | group_by(.tp)[] | {k:("tm|"+.[0].tp)} + cl(.zz; .g) + pr), ($P | map(select(.typ=="opp")) | group_by(.tp)[] | {k:("opp|"+.[0].tp)} + cl(.zz; .g) + pr), ($P | map(select(.pcpair==1)) | {k:"tm|primary_creator_x_teammate"} + cl(.zz; .g) + pr), ($X | {k:"cross_game_same_date"} + cl(.zz; .d) + pr), {k:"legs", n:($L|length), hit:($L|map(.y)|add/length), rated:($L|map(.p)|add/length)} )'
```

Note: this `cl` prints three decimals of the raw mean (a correlation-like number), not percentage points.

## P4. Spread slopes, fold stability, scoring shifts → `p4_slopes_folds.jsonl`

Input: `R/CLA-330_scripts/rows330.jsonl`.

```
jq -s -c 'def cl2(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*100|round/100), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*100|round/100), c:$C}; def slope($leg): map(select(.[$leg] != null) | {g, x:(.sp/10), r:(.[$leg].y - .[$leg].p)}) | (map(.x)|add/length) as $xb | (map(.r)|add/length) as $rb | (map((.x-$xb)*(.x-$xb))|add) as $sxx | ((map((.x-$xb)*(.r-$rb))|add)/$sxx) as $b | (group_by(.g)|map(map((.x-$xb)*((.r-$rb)-$b*(.x-$xb)))|add)|map(.*.)|add|sqrt) as $num | {n:length, slope_pp_per10:($b*1000|round/10), se:($num/$sxx*1000|round/10)}; map(. + {sb:(if .sp <= (0-8) then "fav8" elif .sp >= 8 then "dog8" else "close" end), star:(.tier=="high" and .m20>=20), po2:(if .pc.id==.id then "self" elif .pc.played then "in" else "out" end)}) | . as $A | ( (["f85","f90"][] as $leg | ({leg:$leg,k:"all"} + ($A|slope($leg))), ({leg:$leg,k:"high"} + ($A|map(select(.tier=="high"))|slope($leg))), ({leg:$leg,k:"mid"} + ($A|map(select(.tier=="mid"))|slope($leg))), ({leg:$leg,k:"low"} + ($A|map(select(.tier=="low"))|slope($leg))), ({leg:$leg,k:"star_creator"} + ($A|map(select(.star))|slope($leg))), ({leg:$leg,k:"not_star_creator"} + ($A|map(select(.star|not))|slope($leg)))), ($A | map(select(.star and .f85 != null and .sb != "close")) | group_by([.sb,.b])[] | {k:("star_creator|"+.[0].sb+"|fold"+(.[0].b|tostring)), n:length, hit85:(map(.f85.y)|add), rated85:(map(.f85.p)|add/length*1000|round/10), n90:(map(select(.f90!=null))|length), hit90:(map(select(.f90!=null)|.f90.y)|add)}), ($A | map(select(.po2 != "self")) | group_by([.po2,.tier])[] | {k:("dpts|"+.[0].po2+"|"+.[0].tier)} + cl2(.pts - .m20; .g) + {dmin:(cl2(.min - .min20; .g)|[.m,.se])}), ($A | map(select(.po2 != "self")) | group_by(.po2)[] | {k:("dpts|"+.[0].po2)} + cl2(.pts - .m20; .g) + {dmin:(cl2(.min - .min20; .g)|[.m,.se])}), ($A | map(select(.star)) | group_by(.sb)[] | {k:("star_creator_all_rows|"+.[0].sb)} + cl2(.pts - .m20; .g) + {dmin:(cl2(.min - .min20; .g)|[.m,.se])}) )'
```

Note: the slope standard error is the game-cluster sandwich without the C/(C−1) factor that `cl` applies
(about 0.3% smaller with 184 game clusters).

## P5. Real legs by primary-creator status and spread bucket → `p5_real_legs_creator_out.jsonl`

Inputs: `cat R/CLA-330_scripts/rows330.jsonl R/CLA-145_scripts/legs145.jsonl`.

```
jq -n -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; reduce inputs as $r ({R:{},L:[]}; if ($r|has("f85")) then .R[$r.g+"|"+$r.id] = {po:(if $r.pc==null then "na" elif $r.pc.id==$r.id then "self" elif $r.pc.played then "in" elif $r.pc.gap==0 then "out_fresh" else "out_cont" end), tier:$r.tier, sp:$r.sp, rk:$r.rk} else .L += [$r] end) | . as $S | [$S.L[] | select(.bid != null and .bid > 0 and (.ask - .bid) < 0.05 and .ask >= 0.85) | . + {x:$S.R[.gid+"|"+.id], mid:((.ask+.bid)/2)} | select(.x != null) | . + {po:(if .x.po=="out_fresh" or .x.po=="out_cont" then "pc_out" else .x.po end), sb:(if .x.sp <= (0-8) then "fav8" elif .x.sp >= 8 then "dog8" else "close" end)}] | group_by([.d,.id,.mk,.side]) | map(if .[0].side=="yes" then max_by(.k) else min_by(.k) end) | . as $one | ( {joined:($one|length)}, ($one | group_by([.mk,.side,.po])[] | {k:(.[0].mk+"|"+.[0].side+"|"+.[0].po), pl:(map(.id)|unique|length), hit:(map(.hit)|add/length*1000|round/10), ask:(map(.ask)|add/length*1000|round/10), vs_ask:cl(.hit - .ask; .d), vs_mid:(cl(.hit - .mid; .d)|[.m,.se])}), ($one | map(select(.mk=="player_points" and .side=="yes")) | group_by([.x.tier,.sb])[] | {k:("pts_yes|"+.[0].x.tier+"|"+.[0].sb), hit:(map(.hit)|add/length*1000|round/10), ask:(map(.ask)|add/length*1000|round/10), vs_ask:cl(.hit - .ask; .d)}), ($one | map(select(.side=="yes")) | group_by(.sb)[] | {k:("all_yes|"+.[0].sb), hit:(map(.hit)|add/length*1000|round/10), ask:(map(.ask)|add/length*1000|round/10), vs_ask:cl(.hit - .ask; .d)}) )'
```

## P5b. Assist cell by date, production probability, star creators on real legs → `p5b_real_legs_checks.jsonl`

Inputs: `cat R/CLA-330_scripts/rows330.jsonl R/CLA-145_scripts/legs145.jsonl`.

```
jq -n -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; reduce inputs as $r ({R:{},L:[]}; if ($r|has("f85")) then .R[$r.g+"|"+$r.id] = {po:(if $r.pc==null then "na" elif $r.pc.id==$r.id then "self" elif $r.pc.played then "in" elif $r.pc.gap==0 then "out_fresh" else "out_cont" end), tier:$r.tier, sp:$r.sp, rk:$r.rk, star:($r.tier=="high" and $r.m20>=20)} else .L += [$r] end) | . as $S | [$S.L[] | select(.bid != null and .bid > 0 and (.ask - .bid) < 0.05 and .ask >= 0.85) | . + {x:$S.R[.gid+"|"+.id], mid:((.ask+.bid)/2)} | select(.x != null) | . + {po:(if .x.po=="out_fresh" or .x.po=="out_cont" then "pc_out" else .x.po end), sb:(if .x.sp <= (0-8) then "fav8" elif .x.sp >= 8 then "dog8" else "close" end)}] | group_by([.d,.id,.mk,.side]) | map(if .[0].side=="yes" then max_by(.k) else min_by(.k) end) | . as $one | ( ($one | map(select(.mk=="player_assists" and .side=="yes" and .po=="pc_out")) | group_by(.d) | map([.[0].d, length, (map(.hit)|add), (map(.ask)|add/length*100|round)]) | {k:"ast_yes_pc_out_by_date", v:.}), ($one | map(select(.mk=="player_assists" and .side=="yes" and .po=="pc_out")) | group_by(.x.po)[] | {k:("ast_yes|"+.[0].x.po), n:length, hit:(map(.hit)|add), ask:(map(.ask)|add/length*1000|round/10), tiers:(group_by(.x.tier)|map([.[0].x.tier,length,(map(.hit)|add)]))}), ($one | map(select(.po=="pc_out")) | group_by([.mk,.side])[] | {k:("cp|"+.[0].mk+"|"+.[0].side+"|pc_out"), vs_cp:cl(.hit - .cp; .d), cp:(map(.cp)|add/length*1000|round/10), brier_ask:(map((.hit-.ask)*(.hit-.ask))|add/length*10000|round/10000), brier_mid:(map((.hit-.mid)*(.hit-.mid))|add/length*10000|round/10000), brier_cp:(map((.hit-.cp)*(.hit-.cp))|add/length*10000|round/10000)}), ($one | map(select(.x.star and .side=="yes")) | group_by([.mk,.sb])[] | {k:("star_creator|"+.[0].mk+"|yes|"+.[0].sb), hit:(map(.hit)|add/length*1000|round/10), ask:(map(.ask)|add/length*1000|round/10), vs_ask:cl(.hit - .ask; .d)}), ($one | map(select(.x.star and .side=="yes")) | group_by(.sb)[] | {k:("star_creator|all_yes|"+.[0].sb), pl:(map(.id)|unique|length), hit:(map(.hit)|add/length*1000|round/10), ask:(map(.ask)|add/length*1000|round/10), vs_ask:cl(.hit - .ask; .d)}) )'
```

## P5c. Real points legs by creator status and star-creator spread bucket → `p5c_real_points_context.jsonl`

Inputs: `cat R/CLA-330_scripts/rows330.jsonl R/CLA-145_scripts/legs145.jsonl`.

```
jq -n -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; def hr: {pl:(map(.id)|unique|length), hit:(map(.hit)|add/length*1000|round/10), ask:(map(.ask)|add/length*1000|round/10), cp:(map(.cp)|add/length*1000|round/10)}; reduce inputs as $r ({R:{},L:[]}; if ($r|has("f85")) then .R[$r.g+"|"+$r.id] = {po:(if $r.pc.id==$r.id then "self" elif $r.pc.played then "in" else "out" end), cr:(if $r.tier=="low" then "low" else "high_mid" end), sb:(if $r.sp <= (0-8) then "fav8" elif $r.sp >= 8 then "dog8" else "close" end), star:($r.tier=="high" and $r.m20>=20)} else .L += [$r] end) | . as $S | [$S.L[] | select(.bid != null and .bid > 0 and (.ask - .bid) < 0.05 and .ask >= 0.85 and .mk=="player_points") | . + {x:$S.R[.gid+"|"+.id], mid:((.ask+.bid)/2)} | select(.x != null)] | group_by([.d,.id,.side]) | map(if .[0].side=="yes" then max_by(.k) else min_by(.k) end) | . as $one | ( ($one | map(select(.side=="no" and .x.po != "self")) | group_by([.x.po,.x.cr])[] | {k:("pts_no|pc_"+.[0].x.po+"|"+.[0].x.cr)} + hr + {vs_ask:cl(.hit - .ask; .d), vs_cp:(cl(.hit - .cp; .d)|[.m,.se])}), ($one | map(select(.side=="yes" and .x.po != "self")) | group_by([.x.po,.x.cr])[] | {k:("pts_yes|pc_"+.[0].x.po+"|"+.[0].x.cr)} + hr + {vs_ask:cl(.hit - .ask; .d), vs_cp:(cl(.hit - .cp; .d)|[.m,.se])}), ($one | map(select(.side=="no" and .x.star)) | group_by(.x.sb)[] | {k:("pts_no|star_creator|"+.[0].x.sb)} + hr + {vs_ask:cl(.hit - .ask; .d), vs_cp:(cl(.hit - .cp; .d)|[.m,.se])}), ($one | map(select(.side=="yes" and .x.star)) | group_by(.x.sb)[] | {k:("pts_yes|star_creator|"+.[0].x.sb)} + hr + {vs_ask:cl(.hit - .ask; .d), vs_cp:(cl(.hit - .cp; .d)|[.m,.se])}) )'
```

## P6. Ceilings and breakout rates by creator status and spread → `p6_right_tail.jsonl`

Input: `R/CLA-330_scripts/rows330.jsonl`.

```
jq -s -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; map(. + {po2:(if .pc.id==.id then "self" elif .pc.played then "in" else "out" end), cr:(if .tier=="low" then "low" else "high_mid" end), sb:(if .sp <= (0-8) then "fav8" elif .sp >= 8 then "dog8" else "close" end), star:(.tier=="high" and .m20>=20)}) | . as $A | ( ($A | map(select(.c90 != null and .po2 != "self")) | group_by([.po2,.cr])[] | {k:("c90|"+.[0].po2+"|"+.[0].cr), hit:(map(.c90.y)|add/length*1000|round/10), rated:(map(.c90.p)|add/length*1000|round/10)} + cl(.c90.y - .c90.p; .g)), ($A | map(select(.f85 != null and .po2 != "self")) | group_by([.po2,.cr])[] | {k:("f85|"+.[0].po2+"|"+.[0].cr), hit:(map(.f85.y)|add/length*1000|round/10), rated:(map(.f85.p)|add/length*1000|round/10)} + cl(.f85.y - .f85.p; .g)), ($A | map(select(.po2 != "self")) | group_by([.po2,.cr])[] | {k:("plus10|"+.[0].po2+"|"+.[0].cr)} + cl((if .pts >= .m20 + 10 then 1 else 0 end); .g) + {minus8:(cl((if .pts <= .m20 - 8 then 1 else 0 end); .g)|[.m,.se])}), ($A | map(select(.star)) | group_by(.sb)[] | {k:("star_creator|plus10|"+.[0].sb)} + cl((if .pts >= .m20 + 10 then 1 else 0 end); .g) + {minus8:(cl((if .pts <= .m20 - 8 then 1 else 0 end); .g)|[.m,.se]), c90:(map(select(.c90!=null))|[length,(map(.c90.y)|add),(map(.c90.p)|add/length*1000|round/10)])}), ($A | map(select(.star and .f85 != null)) | {k:"star_creator_fav8_minus_dog8_f85", fav:(map(select(.sb=="fav8"))|cl(.f85.y - .f85.p; .g)), dog:(map(select(.sb=="dog8"))|cl(.f85.y - .f85.p; .g)), teams_fav:(map(select(.sb=="fav8")|.t)|unique|length), teams_dog:(map(select(.sb=="dog8")|.t)|unique|length), pl_fav:(map(select(.sb=="fav8")|.id)|unique|length), pl_dog:(map(select(.sb=="dog8")|.id)|unique|length)}) )'
```

## P7. Floor Brier scores and star-creator underdog misses (no output file)

Input: `R/CLA-330_scripts/rows330.jsonl`.

```
jq -s -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; map(select(.f85 != null)) | map(. + {star:(.tier=="high" and .m20>=20), sb:(if .sp <= (0-8) then "fav8" elif .sp >= 8 then "dog8" else "close" end)}) | ( {k:"brier_f85_all", n:length, base:(map((.f85.y-.f85.p)*(.f85.y-.f85.p))|add/length*100000|round/100000), twin:(map((.f85.y-.f85.p2)*(.f85.y-.f85.p2))|add/length*100000|round/100000), hit:(map(.f85.y)|add/length*1000|round/10), rated:(map(.f85.p)|add/length*1000|round/10)}, (map(select(.star and .sb != "close")) | {k:"star_script_contrast_f85", diff:((map(select(.sb=="fav8"))|map(.f85.y-.f85.p)|add/length) - (map(select(.sb=="dog8"))|map(.f85.y-.f85.p)|add/length)|.*1000|round/10)}), (map(select(.star)) | group_by(.b)[] | {k:("star_slope_fold"+(.[0].b|tostring)), n:length, fav:(map(select(.sb=="fav8"))|[length,(map(.f85.y)|add)]), dog:(map(select(.sb=="dog8"))|[length,(map(.f85.y)|add)]), close:(map(select(.sb=="close"))|[length,(map(.f85.y)|add)])}), (map(select(.star)) | {k:"star_creator_by_player_dog8", v:(map(select(.sb=="dog8"))|group_by(.id)|map([.[0].nm,length,(map(.f85.y)|add)])|sort_by(0 - .[1])|.[0:8])}), (map(select(.star and .sb=="dog8" and .f85.y==0)) | {k:"star_dog8_misses", v:map([.nm,.d,.f85.k,.pts,.min,(.min20|round),.sp])}) )'
```

## P8. Placed protected points floors by tier, spread and creator status → `p8_placed_prot_points.jsonl`

Two earlier attempts against `R/CLA-234_scripts/legs234.jsonl` stopped with a divide error: that file has no
rows with `"prot":true` (checked with `grep -c`: 0), so the joined set was empty. The pass that produced the
saved output reads the ticket-leg table instead.

Inputs: `cat R/CLA-330_scripts/rows330.jsonl R/CLA-305_scripts/ticket_legs_rung.jsonl`.

```
jq -n -c 'def cl(f; c): (map(f)|add/length) as $m | length as $n | (group_by(c)|map((map(f)|add) - (length*$m))) as $s | ($s|length) as $C | {n:$n, m:($m*1000|round/10), se:(((($s|map(.*.)|add)|sqrt)/$n * (($C/(if $C>1 then $C-1 else 1 end))|sqrt))*1000|round/10), c:$C}; def hr: {hits:(map(.y)|add), hit:(map(.y)|add/length*1000|round/10), ask:(map(.a)|add/length*1000|round/10)}; def k2e: {"WAS":"WSH","UTA":"UTAH","NOP":"NO","NYK":"NY","GSW":"GS","SAS":"SA"}[.] // .; def mon: {"OCT":"10","NOV":"11","DEC":"12"}[.]; def nk: (split(" ")) as $w | ($w[0][0:1] + ($w[1:]|map(select(test("^(Jr\\.?|Sr\\.?|II|III|IV)$")|not))|join(""))) | ascii_upcase | gsub("[^A-Z]";""); reduce inputs as $r ({R:{},L:{},np:0}; if ($r|has("f85")) then .R[$r.d+"|"+$r.t+"|"+($r.nm|nk)] = {id:$r.id, tier:$r.tier, star:($r.tier=="high" and $r.m20>=20), sb:(if $r.sp <= (0-8) then "fav8" elif $r.sp >= 8 then "dog8" else "close" end), po:(if $r.pc.id==$r.id then "self" elif $r.pc.played then "in" else "out" end)} elif ((($r.m // "")|startswith("KXNBAPTSPROT")) and $r.s=="yes" and $r.y != null and $r.a != null) then .L[$r.m] = $r else . end) | . as $S | [$S.L[] | (.m|split("-")) as $p | ("20"+$p[1][0:2]+"-"+($p[1][2:5]|mon)+"-"+$p[1][5:7]) as $d | ($p[2][0:3]|k2e) as $t | ($p[2][3:]|gsub("[0-9]";"")) as $nm | . + {d:$d, x:$S.R[$d+"|"+$t+"|"+$nm]}] | . as $all | map(select(.x != null)) | ( {uniq_prot_pts_yes:($all|length), dates_all:($all|map(.d)|unique|length), joined:length, all_hit:($all|hr)}, ({k:"joined_all", dates:(map(.d)|unique|length)} + hr + cl(.y - .a; .d)), (group_by(.x.tier)[] | {k:("tier|"+.[0].x.tier), pl:(map(.x.id)|unique|length)} + hr + cl(.y - .a; .d)), (group_by(.x.star)[] | {k:("star_creator="+(.[0].x.star|tostring))} + hr + cl(.y - .a; .d)), (group_by(.x.sb)[] | {k:("sb|"+.[0].x.sb)} + hr + cl(.y - .a; .d)), (map(select(.x.star)) | group_by(.x.sb)[] | {k:("star_creator|"+.[0].x.sb), n:length} + hr), (group_by(.x.po)[] | {k:("pc_"+.[0].x.po)} + hr + cl(.y - .a; .d)), (map(select(.a >= 0.96)) | {k:"ask96+", n:length, hits:(map(.y)|add)}), (map(select(.a < 0.96)) | {k:"under96"} + hr + cl(.y - .a; .d)) )'
```

Notes: the joined set covers two dates, so every `se` in this output rests on one or two clusters and should
not be quoted. A market that appeared on several tickets keeps the last row read (`.L[$r.m] = $r`). Player
tokens that carry a position suffix do not join.

## P9. Dabble NBA legs by creation tier (no output file)

Inputs: `cat R/CLA-330_scripts/rows330.jsonl R/CLA-088_scripts/legs_u.jsonl`.

```
jq -n -c 'def nn: ascii_downcase | gsub("[^a-z]";""); reduce inputs as $r ({R:{},L:[]}; if ($r|has("f85")) then .R[$r.g+"|"+($r.nm|nn)] = {tier:$r.tier, star:($r.tier=="high" and $r.m20>=20)} elif ($r.lg=="nba" and $r.hit != null) then .L += [$r] else . end) | . as $S | ($S.L|length) as $tot | [$S.L[] | . + {x:$S.R[(.ev|tostring)+"|"+(.player|nn)]} | select(.x != null)] | ( {nba_graded:$tot, joined:length, dates:(map(.date)|unique|length), in16:(map(select(.in16))|length)}, (group_by(.x.tier)[] | {k:.[0].x.tier, n:length, hit:(map(.hit)|add/length*1000|round/10), pm:(map(select(.pm!=null)|.pm)|if length>0 then add/length*1000|round/10 else null end)}), (group_by([.x.tier, (if .side=="more" or .side=="over" then "more" else "less" end)])[] | {k:(.[0].x.tier+"|"+(if .[0].side=="more" or .[0].side=="over" then "more" else "less" end)), n:length, hit:(map(.hit)|add/length*1000|round/10)}), (group_by([.stat, .x.tier])[] | {k:(.[0].stat+"|"+.[0].x.tier), n:length, hit:(map(.hit)|add/length*1000|round/10)}) )'
```

Note: the name key drops every non-ASCII letter, so a Dabble name spelled with a diacritic does not join a
feature row spelled without one.

## P10. Dec 26 forward day for the star-creator spread lead (no output file)

Inputs: `cat D/raw/nba_v2/scoreboard/2026-12-26.json R/CLA-235_scripts/fwd_dec26.jsonl`.

```
jq -n -c 'def k2e: {"WAS":"WSH","UTA":"UTAH","NOP":"NO","NYK":"NY","GSW":"GS","SAS":"SA"}[.] // .; reduce inputs as $r ({sp:{},st:{},L:[]}; if ($r|has("events")) then reduce $r.events[] as $e (.; ($e.competitions[0]) as $c | ($c.odds[0].details // "") as $det | ($det|split(" ")) as $pp | ($c.competitors|map(.team.abbreviation)) as $tms | if ($pp|length)==2 and ($pp[1]|tonumber? != null) then reduce $tms[] as $t (.; .sp[$t] = (if $t==$pp[0] then ($pp[1]|tonumber) else (0 - ($pp[1]|tonumber)) end) | .st[$t] = $e.status.type.name) else . end) else .L += [$r] end) | . as $S | [$S.L[] | select(.mkt != "3pt" and .ask != null and .scs != null) | (.tkr|split("-")[2][0:3]|k2e) as $t | . + {t:$t, sp:$S.sp[$t], star:(.tier=="high" and .m20>=20)} | . + {sb:(if .sp==null then "na" elif .sp <= (0-8) then "fav8" elif .sp >= 8 then "dog8" else "close" end)}] | ( {teams_with_spread:($S.sp|length), status:($S.st|to_entries|map(.value)|unique), legs:length, mk:(group_by(.mkt+"|"+.side)|map([.[0].mkt+"|"+.[0].side,length]))}, (map(select(.side=="yes")) | group_by([.star,.sb])[] | {k:("pts_yes|star="+(.[0].star|tostring)+"|"+.[0].sb), n:length, hits:(map(.y)|add), ask:(map(.ask)|add/length*1000|round/10), who:(map(.nm)|unique|.[0:8])}), (map(select(.side=="no")) | group_by([.star,.sb])[] | {k:("pts_no|star="+(.[0].star|tostring)+"|"+.[0].sb), n:length, hits:(map(.y)|add), ask:(map(.ask)|add/length*1000|round/10)}) )'
```

## T1. Today's pre-bet legs → `d27_nba_prop_legs.jsonl`

Input: `cat D/real_bets/2026-12-27_D27_*.json` (28 receipts). Whitelisted fields only; no fill, payout,
settlement or result field is read.

```
jq -c '. as $t | .legs[] | select(.sport=="NBA" and .player != null) | {tag:$t.tag, stake:$t.stake, tm:$t.target_multiple, ticker, series, side, player, team:.player_team, rung, ask:.side_ask, bid:.side_bid, model_p, game_key, start_utc, phase, inj:.injury_status, prot:.protected, fav:.favorite_side, leg_type}'
```

## T2. Primary creators in today's shadow feed (no output file)

Input: `R/CLA-235_scripts/shadow_nba08_2026-12-27.jsonl`. This listing has no recency cut; stage A applies one
(`history.last_game_date >= "2026-12-11"`), so its primary creator differs for teams whose top creator has
been out for weeks.

```
jq -s -c 'map(select(.features != null)) | group_by(.team)[] | (map(. + {scpg:(.features.sc36*.features.min20/36)}) | sort_by(0 - .scpg)) as $r | {team:$r[0].team, opp:$r[0].opponent, game:$r[0].kalshi_game_code, pc:$r[0].player_name, pc_scpg:($r[0].scpg*10|round/10), pc_tier:$r[0].features.tier, pc_inj:$r[0].injury_status, pc_last:$r[0].history.last_game_date, n:($r|length), second:$r[1].player_name, second_inj:$r[1].injury_status}'
```

## T3. Stage A (tagger) and stage B (audit)

- `stage_a_leg_rules.jq`: `cat D/raw/nba_v2/scoreboard/2026-12-27.json R/CLA-235_scripts/shadow_nba08_2026-12-27.jsonl R/CLA-330_scripts/d27_nba_prop_legs.jsonl | jq -n -c '<body>' > R/CLA-330_scripts/shadow_cla330_2026-12-27.jsonl`
- `stage_b_audit.jq`: `cat R/CLA-330_scripts/shadow_cla330_2026-12-27.jsonl R/CLA-330_scripts/d27_nba_prop_legs.jsonl | jq -n -c '<body>' > R/CLA-330_scripts/audit_2026-12-27.json`

Summary printed after stage A:

```
jq -s -c '{rows:length, no_feed:(map(select(.flags|index("NO_FEED_ROW")))|length), no_feat:(map(select(.flags|index("NO_FEATURE")))|length), spread_na:(map(select(.sb=="na"))|length), tiers:(group_by(.tier)|map([.[0].tier,length])), sb:(group_by(.sb)|map([.[0].sb,length])), flags:(map(.flags[])|group_by(.)|map([.[0],length])), creator_out_legs:(map(select(.creator_out))|length), star_legs:(map(select(.star_creator==true))|length), teams_pc_out:(map(select(.creator_out)|.team+":"+.pc_name)|unique)}' R/CLA-330_scripts/shadow_cla330_2026-12-27.jsonl
```

Summary printed after stage B:

```
jq -c '{tickets, slate_stake, nba_prop_slots, unique_legs, slot_share_by_tier, slot_share_by_mk, n_players:(.players|length), over25:(.players|map(select(.share>25))|length), over50:(.players|map(select(.share>50))|length), top:(.players[0:10]|map([.player,.team,.tier,.star,.sb,.legs,.tickets,.stake,.share])), star_over25:(.players|map(select(.star==true and .share>25))|map([.player,.sb,.share])), tick:(.per_ticket|map([.tag,.props,.star_legs,.creator_out_legs,.s1,.s2,.s5,.max_legs_one_player,.players_3plus,.same_team_max]))}' R/CLA-330_scripts/audit_2026-12-27.json
```

Flagged-leg listing used for the worked examples:

```
jq -c 'select((.flags|index("S1_STAR_CREATOR_AGAINST_SCRIPT")) or (.flags|index("S2_CREATOR_OUT_TEAMMATE_AST_YES")) or (.flags|index("S5_PTS_NO_35PLUS_HIGH_CREATION_WATCH")) or (.flags|index("A1_MODEL_ABOVE_MID_CREATOR_OUT")) or (.flags|index("I2_PLAYER_LISTED_DTD")) or (.mk=="pts" and .star_creator==true) or (.mk=="pts" and .creator_out)) | [.player,.team,.mk,.side,.rung,.ask,.bid,.mid,.model_p,.tier,.scs20,.pts_mean20,.star_creator,.team_spread,.sb,.pc_name,.pc_injury,.creator_out,.n_tickets,.stake_riding,.flags]' R/CLA-330_scripts/shadow_cla330_2026-12-27.jsonl
```
