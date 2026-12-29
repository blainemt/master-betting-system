# CLA-357 scripts: booster-leg counts as leg-selection rules

Support for `../cla-357_leg_selection_rules_2_booster_leg_counts.md`. Every number in that report came from the inline `jq` programs below. Each one was run from `/workspace/master-betting` on 2026-12-27 between 8:00 and 8:20 PM PT. No database was opened and no Dec 27+ result was read. `python3` was refused in this session, so the Python sketch in the report (§10) is unexecuted.

`R=research/claude_architect/reports`

## P1: placed unique legs by class × band, early/late split (report §3.1)

```
jq -s -c 'map(select(.ld>="2026-12-03" and .a!=null and .a>=0.80 and .a<=0.98 and .y!=null and .sp!="ncaab" and .sp!="cbb")) | group_by(.m+"|"+.s) | map(min_by(.ld)) | map(. + {k:(if .prot then "PROT_YES" elif .prop then ("PROP_"+(.s|ascii_upcase)) else ("LINE_"+(.s|ascii_upcase)) end), bd:(if .a<0.85 then "80-84" elif .a<0.90 then "85-89" elif .a<0.95 then "90-94" elif .a<0.96 then "95" else "96-98" end)}) | group_by([.k,.bd]) | map(. as $g | ($g|length) as $n | ($g|map(.y)|add/$n) as $h | ($g|map(.a)|add/$n) as $a | ($g|map(select(.ld<="2026-12-18"))) as $e | ($g|map(select(.ld>"2026-12-18"))) as $l | def ef($x): if ($x|length)==0 then null else (($x|map(.y)|add/length) as $hh | ($x|map(.a)|add/length) as $aa | if $hh==0 then -9 else ((($hh/$aa)|log)/((1/$aa)|log)*100|round/100) end) end; {k:$g[0].k,b:$g[0].bd,n:$n,hit:($h*1000|round/1000),ask:($a*1000|round/1000),se:((($h*(1-$h)/$n)|sqrt)*1000|round/1000),brier:($g|map((.y-.a)*(.y-.a))|add/$n*10000|round/10000),eff:ef($g),ne:($e|length),eff_e:ef($e),nl:($l|length),eff_l:ef($l),dl:(if ($l|length)>0 then ($l|map(.y-.a)|add/length*1000|round/1000) else null end),dates:($g|map(.ld)|unique|length)}) | .[]' $R/CLA-305_scripts/ticket_legs_rung.jsonl
```

Trap: NCAAB is coded `cbb` in this file, not `ncaab`. A first pass that filtered only `ncaab` left 419 NCAAB legs in the line classes (272 line NO, 147 line YES).

## P2: quoted NBA/NHL/NFL NO-ceiling universe by band (report §3.2)

```
jq -s -c 'map(select(.ok==true and .y!=null and .sport!="ncaab")) | map(. + {bd:(if .a<0.85 then "80-84" elif .a<0.90 then "85-89" elif .a<0.95 then "90-94" elif .a<0.96 then "95" else "96-98" end)}) | group_by([.sport,.bd]) | map(. as $g | def ef($x): if ($x|length)==0 then null else (($x|map(.y)|add/length) as $hh | ($x|map(.a)|add/length) as $aa | ((($hh/$aa)|log)/((1/$aa)|log)*100|round/100)) end; def efm($x): if ($x|length)==0 then null else (($x|map(.y)|add/length) as $hh | ($x|map(.mid)|add/length) as $aa | ((($hh/$aa)|log)/((1/$aa)|log)*100|round/100)) end; ($g|map(select(.d<="2026-12-14"))) as $e | ($g|map(select(.d>"2026-12-14"))) as $l | {s:$g[0].sport,b:$g[0].bd,n:length,hit:($g|map(.y)|add/length*1000|round/1000),ask:($g|map(.a)|add/length*1000|round/1000),mid:($g|map(.mid)|add/length*1000|round/1000),hs:($g|map(.a-.mid)|add/length*1000|round/1000),eff_ask:ef($g),eff_mid:efm($g),ne:($e|length),eff_e:ef($e),nl:($l|length),eff_l:ef($l)})|.[]' $R/CLA-262_scripts/legs_panel.jsonl
```

## P3: walk-forward ticket replay, summary (report §4)

```
jq -s -c 'map(select(.ok==true and .y!=null and (.sport=="nba" or .sport=="nhl") and .cls=="PROP_CEILING_NO" and .d>"2026-12-14")) | group_by([.d,.sport]) | map(. as $g | [ {pol:"S_all_80_98", rows:$g}, {pol:"E_85_94", rows:($g|map(select(.a>=0.85 and .a<=0.94)))}, {pol:"X_95_98", rows:($g|map(select(.a>=0.95)))} ] | map(. as $p | [100,250,1000] | map(. as $M | ($p.rows|group_by(.unit)|map(max_by(.mid))|sort_by(0-.mid)) as $c | (reduce $c[] as $r ({lm:0,legs:[]}; if .lm >= ($M|log) then . else .lm += ((1/$r.a)|log) | .legs += [$r] end)) as $t | {d:$g[0].d,s:$g[0].sport,pol:$p.pol,M:$M,reached:($t.lm >= ($M|log)),n:($t.legs|length),em:($t.legs|map(1-.mid)|add),miss:($t.legs|map(1-.y)|add),hs:($t.legs|map(.y)|add),as:($t.legs|map(.a)|add),lpa:($t.legs|map(.mid/.a|log)|add)})) | add) | add | map(select(.reached)) | group_by([.pol,.M]) | map({pol:.[0].pol,M:.[0].M,tickets:length,legs:(map(.n)|add/length*10|round/10),em:(map(.em)|add/length*100|round/100),miss:(map(.miss)|add/length*100|round/100),clean:(map(select(.miss==0))|length),le1:(map(select(.miss<=1))|length),hit:((map(.hs)|add)/(map(.n)|add)*1000|round/1000),ask:((map(.as)|add)/(map(.n)|add)*1000|round/1000),drag_mid:(map(.lpa)|add/length*1000|round/1000),drag_real:(((map(.hs)|add)/(map(.as)|add)|log)*(map(.n)|add/length)*1000|round/1000)})|.[]' $R/CLA-262_scripts/legs_panel.jsonl
```

Policy X (95–98¢ only) never reached 100x on any slate, so it prints no row.

## P4: paired by slate, E minus S (report §4)

```
jq -s -c 'map(select(.ok==true and .y!=null and (.sport=="nba" or .sport=="nhl") and .cls=="PROP_CEILING_NO" and .d>"2026-12-14")) | group_by([.d,.sport]) | map(. as $g | [100,250] | map(. as $M | [($g), ($g|map(select(.a>=0.85 and .a<=0.94)))] | map((group_by(.unit)|map(max_by(.mid))|sort_by(0-.mid)) as $c | (reduce $c[] as $r ({lm:0,legs:[]}; if .lm >= ($M|log) then . else .lm += ((1/$r.a)|log) | .legs += [$r] end)) | {ok:(.lm >= ($M|log)), n:(.legs|length), miss:(.legs|map(1-.y)|add), em:(.legs|map(1-.mid)|add)}) | select(.[0].ok and .[1].ok) | {d:$g[0].d,s:$g[0].sport,M:$M,dn:(.[1].n-.[0].n),dmiss:(.[1].miss-.[0].miss),dem:(.[1].em-.[0].em),m2S:(.[0].miss<=2),m2E:(.[1].miss<=2)})) | add | group_by(.M) | map({M:.[0].M,k:length,dn:(map(.dn)|add/length*10|round/10),dmiss:(map(.dmiss)|add/length*100|round/100),se:((map(.dmiss)|add/length) as $m | (map((.dmiss-$m)*(.dmiss-$m))|add/(length-1)/length|sqrt*100|round/100)),dem:(map(.dem)|add/length*100|round/100),better:(map(select(.dmiss<0))|length),worse:(map(select(.dmiss>0))|length),le2S:(map(select(.m2S))|length),le2E:(map(select(.m2E))|length)})|.[]' $R/CLA-262_scripts/legs_panel.jsonl
```

## P5: real tickets by leg count (report §5)

```
jq -s -c 'map(. + {nb:(if .n<=8 then "a_le8" elif .n<=16 then "b_9_16" elif .n<=30 then "c_17_30" elif .n<=50 then "d_31_50" else "e_51plus" end)}) | group_by(.nb) | map(. as $g | {nb:$g[0].nb, tickets:length, legs_mean:($g|map(.n)|add/length*10|round/10), em_mean:($g|map(.em0)|add/length*100|round/100), miss_mean:($g|map(.miss)|add/length*100|round/100), clean:($g|map(select(.miss==0))|length), clean_pred:($g|map(.f0.c)|add*100|round/100), le1:($g|map(select(.miss<=1))|length), le1_pred:($g|map(.f0.w1)|add*100|round/100), stake:($g|map(.stake)|add*100|round/100), dates:($g|map(.ld)|unique|length)})|.[]' $R/CLA-214_scripts/tb.jsonl
```

## P6: ladder leg-count and drag table (report §2.2)

```
echo '{}' | jq -c '[0.85,0.88,0.90,0.92,0.94,0.96,0.97] | map(. as $a | [100,250,500,1000] | map(. as $M | ((($M|log)/((1/$a)|log))|ceil) as $n | ($a - 0.009) as $p | {a:$a,M:$M,n:$n,em:($n*(1-$p)*100|round/100),pclean:(pow($p;$n)*100000|round/100000),rel:(pow($p;$n)*$M*1000|round/1000),post:(pow(1/$a;$n)|round)})) | add | .[]'
```

## P7: per-ticket ticket efficiency, block/warn/pass counts (report §6.4, R-C2)

```
jq -s -c 'map(select(.ok==true and .y!=null and (.sport=="nba" or .sport=="nhl") and .cls=="PROP_CEILING_NO" and .d>"2026-12-14")) | group_by([.d,.sport]) | map(. as $g | [ {pol:"S", rows:$g}, {pol:"E", rows:($g|map(select(.a>=0.85 and .a<=0.94)))} ] | map(. as $p | [100,250,1000] | map(. as $M | ($p.rows|group_by(.unit)|map(max_by(.mid))|sort_by(0-.mid)) as $c | (reduce $c[] as $r ({lm:0,legs:[]}; if .lm >= ($M|log) then . else .lm += ((1/$r.a)|log) | .legs += [$r] end)) as $t | select($t.lm >= ($M|log)) | {pol:$p.pol,M:$M,eb:(($t.legs|map(.mid/.a|log)|add)/$t.lm)})) | add) | add | group_by([.pol,.M]) | map({pol:.[0].pol,M:.[0].M,k:length,min:(map(.eb)|min*1000|round/1000),max:(map(.eb)|max*1000|round/1000),block:(map(select(.eb < -0.14))|length),warn:(map(select(.eb < -0.10 and .eb >= -0.14))|length),ok:(map(select(.eb >= -0.10))|length)})|.[]' $R/CLA-262_scripts/legs_panel.jsonl
```

## Check values

| Program | Value |
|---|---|
| P1 | `*PROT` YES 90–94¢: n 259, hit 0.853, ask 0.920, e −0.91. 96–98¢: n 69, hit 1.000. Prop NO 96–98¢: n 111, e −0.85 |
| P2 | NBA 96–98¢: n 877, e at the ask −0.44, at the mid −0.08. NHL 96–98¢: n 98, −1.03 |
| P3 | E at 100x: 10 tickets, 59.5 legs, 3.40 misses, drag at the mid −0.509. S at 100x: 9 tickets, 82.1 legs, 4.89 misses, −0.84 |
| P4 | 100x: k 8, Δ misses −1.25 (SE 0.56), 5 better and 1 worse. 250x: k 6, −1.33 (SE 0.49), 4 and 0 |
| P7 | S block 5 / 5 / 5 of 9 / 9 / 7 tickets at 100x / 250x / 1000x. E block 1 / 1 / 1 of 10 / 8 / 7 |
| P5 | 51+ legs: 79 tickets, 0 clean (0.18 predicted). 31–50: 149 tickets, 0 clean (1.71) |
