# CLA-344 extra passes (run by the main thread after the packaging pass)

Both ran as inline one-line `jq` programs. Paste the body between single quotes.

## 1. Right-tail scoring by opponent foul rate (report §4.6)

Command: `jq -s -c '<body>' CLA-344_scripts/pl344.jsonl`

```
def mean: add/length; def rd: (.*1000|round)/1000; def cl(f): (map(f)|mean) as $m | {m:($m|rd), se:(((group_by(.dayn)|map(map(f-$m)|add)|map(.*.)|add|sqrt)/length)|rd)}; def scz(f; y): (map(f)|mean) as $mf | (map(y)|mean) as $my | (group_by(.dayn)|map(map((f-$mf)*(y-$my))|add)) as $S | {z:((($S|add)/(($S|map(.*.)|add)|sqrt))|rd)}; map(select(.tpm != null)) | map(. + {fd:(.fm/.pm), r15:(if .pts >= 1.5*.pm then 1 else 0 end), r20:(if .pts >= 2*.pm then 1 else 0 end)}) | def cell: {n:length, r15:cl(.r15), r20:cl(.r20)}; def by_o: {lo:(map(select(.opf<(0-0.00767)))|cell), mid:(map(select(.opf>=(0-0.00767) and .opf<0.01029))|cell), hi:(map(select(.opf>=0.01029))|cell), z15:scz(.opf;.r15).z, z20:scz(.opf;.r20).z}; {n:length, all:by_o, ftdep:(map(select(.fd>=0.3103))|by_o), by_odr:{lo:(map(select(.odr<(0-0.00347)))|cell), hi:(map(select(.odr>=0.01634))|cell), z15:scz(.odr;.r15).z}}
```

Output (rounded): all players 1.5x mean 14.4 / 15.0 / 15.3 percent across opponent foul thirds (z 0.9), 2x mean 4.0 / 3.7 / 3.4 (z -1.5); free-throw-dependent players 14.0 / 15.5 / 12.8 and 4.2 / 4.1 / 2.3 (z 0.2 and -2.0).

## 2. Walk-forward NO Over flag without the empty-box games (report §4.3, §10)

Drops games `401929289` and `401920737` (zero attempts and fouls in the CLA-069 table) and every later game (day number above 20784) of the four teams involved (ESPN ids 344, 213, 77, 111).

Command: `cat CLA-069_scripts/game_feats_2027.jsonl CLA-344_scripts/g344.jsonl | jq -c -n '<body>'`

```
def mean: add/length; def rd: (.*1000|round)/1000; def b01(c): if c then 1 else 0 end; def scz(f; y): (map(f)|mean) as $mf | (map(y)|mean) as $my | (group_by(.dayn)|map(map((f-$mf)*(y-$my))|add)) as $S | {b:((($S|add)/(map((f-$mf)*(f-$mf))|add))|rd), z:((($S|add)/(($S|map(.*.)|add)|sqrt))|rd)}; reduce inputs as $r ({T:{}, G:[]}; if ($r|has("xh")) then .G += [$r] else .T[$r.id] = {h:$r.h.id, a:$r.a.id} end) | . as $S | ([$S.T["401929289"], $S.T["401920737"]] | map(.h, .a)) as $bad | ($S.G | map(. as $g | $S.T[$g.id] as $t | select(($g.rh.fga + $g.ra.fga) > 0) | select((($g.dayn > 20784) and (any($bad[]; . == $t.h) or any($bad[]; . == $t.a))) | not) | {dayn, w:(.xh+.xa-2*.Lp), no15:b01(.tot < .ou+15), no20:b01(.tot < .ou+20), no25:b01(.tot < .ou+25), yo20:b01(.tot > .ou-20)})) as $G | [range(0;5) as $i | [20780,20788,20795,20802,20809,20820] as $s | ($G|map(select(.dayn<$s[$i])|.w)|sort) as $pw | ($pw[(($pw|length)*2/3)|floor]) as $cut | $G[] | select(.dayn>=$s[$i] and .dayn<$s[$i+1]) | . + {hi:b01(.w>=$cut)}] | {bad:$bad, kept:($G|length), n:length, n_hi:(map(select(.hi==1))|length), hi15:(map(select(.hi==1)|.no15)|mean|rd), lo15:(map(select(.hi==0)|.no15)|mean|rd), hi20:(map(select(.hi==1)|.no20)|mean|rd), lo20:(map(select(.hi==0)|.no20)|mean|rd), hi25:(map(select(.hi==1)|.no25)|mean|rd), lo25:(map(select(.hi==0)|.no25)|mean|rd), t15:scz(.hi;.no15), t20:scz(.hi;.no20), t25:scz(.hi;.no25), ty20:scz(.hi;.yo20)}
```

Output: kept 1,706 games; 1,259 test games, 458 flagged; +15 0.869 vs 0.810 (z 2.714); +20 0.917 vs 0.870 (z 2.706); +25 0.952 vs 0.918 (z 2.63); YES Over -20 z -1.447.

The as-of features were not rebuilt; this pass only removes the affected rows.
