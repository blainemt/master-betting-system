# CLA-390 scripts — Leg-Selection Rules: "Top 120 scored threads"

Written 2026-12-27 (PT) by Claude Architect Worker 6. Research only. All programs ran as inline `jq` from
`research/claude_architect/reports/` (Python was not available to this runner, so `cla390_leg_rules.py` has
**not been executed**). Input panel: `CLA-292_scripts/fl_all.jsonl` (26,899 tracked Kalshi legs, games
Dec 3–26 2026, first and last pre-game quote, production `cal_p` as `c`, result `y`). No game from Dec 27
onward was opened. No SQLite database was opened.

Field names in `fl_all.jsonl`: `l` ticker:side, `sp` sport, `d` game date, `g` game id, `fam` market family,
`sd` side, `fa`/`fm` first ask/mid, `ft` first quote time, `la`/`lm` last ask/mid, `lt` last quote time,
`tip` start, `c` model probability, `y` result.

Helper used in several programs (game-clustered standard error of mean(y − lm)):

```
def gse: (length) as $n | ((map(.y-.lm)|add)/$n) as $m | ((group_by(.g) | map((map(.y-.lm-$m)|add)) | map(.*.)|add|sqrt)/$n);
```

## P1 — momentum / slump rows (`t1_momentum_rows.jsonl`, 5,586 rows)

Entity = third ticker segment (player code). For each player × family × date: `cold` = some rung with
YES-probability ≥ 0.80 missed; `hot` = some rung with YES-probability ≤ 0.25 hit. Each leg at
mid 0.85–0.985 gets the flag of the player's most recent **earlier** date in the same family.

```
cat CLA-292_scripts/fl_all.jsonl | jq -s -c '[ .[] | select(.sp=="nba" or .sp=="nhl") | (.l|split(":")[0]|split("-")) as $p | . + {ent:$p[2], pY:(if .sd=="yes" then .lm else 1-.lm end), yY:(if .sd=="yes" then .y else 1-.y end)} ] as $L | ($L | group_by(.ent+"|"+.fam+"|"+.d) | map({k:(.[0].ent+"|"+.[0].fam), d:.[0].d, cold:(any(.[]; .pY>=0.80 and .yY==0)), hot:(any(.[]; .pY<=0.25 and .yY==1))}) | group_by(.k) | map(sort_by(.d) | . as $a | [range(1;length) as $i | {k:$a[$i].k, d:$a[$i].d, pcold:$a[$i-1].cold, phot:$a[$i-1].hot, pd:$a[$i-1].d}]) | add | map({key:(.k+"|"+.d), value:.}) | from_entries) as $F | $L[] | select(.lm>=0.85 and .lm<=0.985) | ($F[.ent+"|"+.fam+"|"+.d]) as $f | select($f!=null) | {l, sp, d, g, fam, sd, ent, lm, la, c, y, pd:$f.pd, flag:(if $f.pcold and $f.phot then "both" elif $f.pcold then "cold" elif $f.phot then "hot" else "neutral" end), dir:(if .sd=="yes" then "floor" else "ceiling" end)}' > CLA-390_scripts/t1_momentum_rows.jsonl
```

Summary by sport × direction × flag (check value: `nba|floor|hot` n 238, gap −3.4, se 2.2):

```
cat CLA-390_scripts/t1_momentum_rows.jsonl | jq -s -c 'def gse: ...; group_by(.sp+"|"+.dir+"|"+.flag) | map({c:(.[0].sp+"|"+.[0].dir+"|"+.[0].flag), n:length, games:(map(.g)|unique|length), hit:((map(.y)|add)/length*1000|round/10), mid:((map(.lm)|add)/length*1000|round/10), gap:(((map(.y-.lm)|add)/length)*1000|round/10), se:(gse*1000|round/10)})[]'
```

By window: same with `def w: if .d<="2026-12-14" then "W1" elif .d<="2026-12-25" then "W2" else "D26" end;` added to the group key.

## P2 — momentum walk-forward (one-parameter offset logit)

Model: logit(p) = logit(mid) + b·hot. b refitted on all dates before each test date (Dec 10–26), 12 Newton steps.
Check values: n 1,364, 12 test dates, Brier mid 0.09161, Brier with flag 0.09181; hot legs 217 at 86.6% vs mid 89.5%.

```
jq -s -c 'def sig(z): 1/(1+((-z)|exp)); def lg(p): (p/(1-p))|log; def fit(t): reduce range(0;12) as $i (0; . as $b | (t | map((lg(.lm)+$b*.x) as $z | sig($z) as $s | [((.y-$s)*.x), ($s*(1-$s)*.x*.x)]) | [ (map(.[0])|add), (map(.[1])|add)]) as $gh | (if $gh[1]>0 then $b + $gh[0]/$gh[1] else $b end)); [.[] | select(.sp=="nba" and .dir=="floor") | . + {x:(if .flag=="hot" then 1 else 0 end)}] as $S | [range(10;27) as $dd | ("2026-12-"+($dd|tostring)) as $D | fit([$S[]|select(.d<$D)]) as $b | $S[] | select(.d==$D) | . + {b:$b, ph:sig(lg(.lm)+$b*.x)}] as $T | {n:($T|length), dates:($T|map(.d)|unique|length), brier_mid:(($T|map(pow(.y-.lm;2))|add)/($T|length)), brier_hot:(($T|map(pow(.y-.ph;2))|add)/($T|length))}' CLA-390_scripts/t1_momentum_rows.jsonl
```

## P3 — price drift since first quote, table

drift `dr` = round(100·(last mid − first mid)), legs at last mid 0.85–0.985 with first quote earlier than last.
Check value: `ncaab|1 <=-3c` n 233, hit 84.5, mid 88.1.

```
cat CLA-292_scripts/fl_all.jsonl | jq -s -c 'def gse: ...; def db: if .dr<= -3 then "1 <=-3c" elif .dr< -1 then "2 -3..-1" elif .dr<=1 then "3 -1..+1" elif .dr<3 then "4 +1..+3" else "5 >=+3c" end; [.[] | select(.lm>=0.85 and .lm<=0.985 and .ft<.lt) | . + {dr:((.lm-.fm)*100|round)}] | (group_by(.sp+"|"+db) | map({c:(.[0].sp+"|"+(.[0]|db)), n:length, hit:((map(.y)|add)/length*1000|round/10), mid:((map(.lm)|add)/length*1000|round/10), first_ask:((map(.fa)|add)/length*1000|round/10), gap_last_mid:(((map(.y-.lm)|add)/length)*1000|round/10), se:(gse*1000|round/10), gap_first_ask:(((map(.y-.fa)|add)/length)*1000|round/10)})[])'
```

## P4 — drift walk-forward

Two forms: continuous x = clip(dr, −6, 6)/10 and indicator x = [dr ≤ −3]; rolling origin, test dates Dec 15–26,
by sport and NBA+NHL pooled. Program = P2's `fit` with `$S` built from P3's rows and
`x:(if $form=="cont" then ([([.dr,-6]|max),6]|min)/10 else (if .dr<=-3 then 1 else 0 end) end)`.
Check values (NBA+NHL, n 3,505): Brier mid 0.07756, continuous 0.07757, indicator 0.07758.

## P5 — calibration by price band

```
cat CLA-292_scripts/fl_all.jsonl | jq -s -c 'def gse: ...; def band: if .lm<0.90 then "a85-90" elif .lm<0.95 then "b90-95" elif .lm<0.97 then "c95-97" elif .lm<=0.985 then "d97-98.5" else "e98.5+" end; [.[] | select(.lm>=0.85)] | group_by(.sp+"|"+band) | map({c:(.[0].sp+"|"+(.[0]|band)), n:length, games:(map(.g)|unique|length), hit:((map(.y)|add)/length*1000|round/10), mid:((map(.lm)|add)/length*1000|round/10), ask:((map(.la)|add)/length*1000|round/10), gap_mid:(((map(.y-.lm)|add)/length)*1000|round/10), se:(gse*1000|round/10), gap_ask:(((map(.y-.la)|add)/length)*1000|round/10), brier_mid:((map(pow(.y-.lm;2))|add)/length), brier_model:((map(pow(.y-.c;2))|add)/length), brier_min:((map(pow(.y-([.c,.lm]|min);2))|add)/length)})[]'
```

Check value: `nba|d97-98.5` n 189, hit 95.8, mid 97.4, gap −1.6, se 1.4.

## P6 — Dabble 16-leg replay (greedy by mid, one leg per entity, ≤ cap legs per game, mid ≤ hi)

NBA + NHL only (NCAAB is excluded from live slips). Entity = game + player code.

```
jq -s -c '[ .[] | select((.sp=="nba" or .sp=="nhl") and .lm>=0.85 and .lm<=0.985) | (.l|split(":")[0]|split("-")) as $p | . + {ent:(.g+"|"+$p[2])} ] as $A | def pick(hi): sort_by(-.lm) | map(select(.lm<=hi)) | reduce .[] as $r ({k:[], e:{}, gm:{}}; if (.k|length)>=16 then . elif (.e[$r.ent]//0)>0 then . elif (.gm[$r.g]//0)>=2 then . else .k += [$r] | .e[$r.ent]=1 | .gm[$r.g]=((.gm[$r.g]//0)+1) end) | .k; (0.985,0.97,0.96) as $hi | [$A | group_by(.d)[] | pick($hi) | select(length==16)] as $S | {hi:$hi, slips:($S|length), legs_hit:($S|map(map(.y)|add)|add), legs_exp:($S|map(map(.lm)|add)|add), perfect:($S|map(select((map(.y)|add)==16))|length), perfect_exp:($S|map(reduce .[] as $r (1; .*$r.lm))|add)}' CLA-292_scripts/fl_all.jsonl
```

Check values: hi 0.985 → 198 hits / 200.4 expected, 4 perfect / 7.27; hi 0.96 → 203 / 198.3, 8 / 6.11.
Per-game cap variant (cap 1/2/3 at hi 0.985): 4 / 13 / 14 slips buildable; 1 / 4 / 5 perfect.

## P7 — Dabble cap chosen walk-forward

On each slip date from the 4th onward, choose hi ∈ {0.985, 0.97, 0.96} with the largest cumulative
(hits − expected) on earlier slip dates; apply it to that date. Check values: 10 test slips; chosen
0.97 ×4 then 0.96 ×6; 156 hits vs 153.1 expected, 6 perfect; fixed 0.985 → 152 vs 154.5, 3 perfect.
Full program:

```
jq -s -c '[ .[] | select((.sp=="nba" or .sp=="nhl") and .lm>=0.85 and .lm<=0.985) | (.l|split(":")[0]|split("-")) as $p | . + {ent:(.g+"|"+$p[2])} ] as $A | def pick(hi): sort_by(-.lm) | map(select(.lm<=hi)) | reduce .[] as $r ({k:[], e:{}, gm:{}}; if (.k|length)>=16 then . elif (.e[$r.ent]//0)>0 then . elif (.gm[$r.g]//0)>=2 then . else .k += [$r] | .e[$r.ent]=1 | .gm[$r.g]=((.gm[$r.g]//0)+1) end) | .k; [$A | group_by(.d)[] | . as $day | {d:.[0].d, r:([0.985,0.97,0.96] | map(. as $h | ($day|pick($h)) | {h:$h, n:length, hit:(map(.y)|add), ex:(map(.lm)|add)}))} | select(all(.r[]; .n==16))] as $D | [range(3; $D|length) as $i | ($D[:$i] | map(.r) | transpose | map({h:.[0].h, cum:(map(.hit-.ex)|add)}) | max_by(.cum) | .h) as $hs | ($D[$i].r | map(select(.h==$hs))[0]) + {d:$D[$i].d, chosen:$hs}] | {test_slips:length, chosen:(map(.chosen|tostring)|join(",")), hits:(map(.hit)|add), exp:(map(.ex)|add), perfect:(map(select(.hit==16))|length)}' CLA-292_scripts/fl_all.jsonl
```

Note: jq `max_by` returns the **last** maximal element on ties, so ties actually go to 0.96, not 0.985.
On these data no tie occurred after the first test date (cumulative values are non-integer).

## Multiple-testing ledger entries added by this brief

| id | test | variants counted |
|---|---|---|
| CLA390-T1 | prior-game hot/cold flag on floors and ceilings | 2 flags × 2 directions × 2 sports = 8 cells, 1 walk-forward fit |
| CLA390-T2 | drift since first quote | 5 buckets × 3 sports, 2 walk-forward forms × 4 sport sets = 8 fits |
| CLA390-T3 | price band calibration | descriptive, 0 rules fitted |
| CLA390-T4 | Dabble top-price cap | 3 caps × 3 per-game caps = 9 in-sample variants, 1 walk-forward selector |
