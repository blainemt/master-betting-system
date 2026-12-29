# CLA-509 scripts — cross-sport transfer of rebound-chance conversion %

All programs are single-line inline `jq` run from the parallel runner (Python and DuckDB refused, `python3 -c` needs approval). No SQLite, parquet or network source was opened. Every extract filters games before 2026-12-27 (holdout sealed); the NHL and NFL inputs end before that date anyway.

## Files

| File | Rows | What |
|---|---|---|
| `ncaab_pg.jsonl` | 61,123 | NCAAB player-game box rows from `data/cbb/summaries/*.json` (date < 2026-12-27): minutes, REB/OREB/DREB, pro-rata on-floor chances `dch`/`och` |
| `ncaab_feat.jsonl` | 29,558 | strictly-prior features per player-game (≥5 earlier games): L20/L5 sums of rebounds, minutes, chances; L10 mean minutes; team and opponent L10 game rebound pool per 40; as-of league pool |
| `nhl_g.jsonl` | 6,448 | NHL starter goalie-games 2024 to 2026-12-22 from `CLA-110_scripts/tg.jsonl` with strictly-prior team shots-allowed L20, opponent shots-for L20, goalie last-60 / last-5 SA and GA, goalie L20 mean saves |
| `nfl_def.jsonl` | 72,236 | NFL defender-games (DL/LB/DB) 2020–2026 REG with tackles (solo + assists) and opponent offensive plays; plus team-game rows (plays, fumbles, fumbles lost) |
| `nhl_ou.jsonl` | 177 | ESPN DraftKings NHL totals Nov 27–Dec 29 UTC (only 5.5 and 6.5 lines; too thin to use) |
| `res_*.json` | — | outputs quoted in the report |

## Programs (exact bodies as run)

### P1 NCAAB extract (background, about 1 min)
```
cat /workspace/master-betting/data/cbb/summaries/*.json | jq -c 'select((.boxscore.players|length)==2) | (.header.competitions[0].date[0:10]) as $d | select($d < "2026-12-27") | (.header.id) as $g | [.boxscore.players[] | {t:.team.id, nm:(.statistics[0].names|join(",")), a:[.statistics[0].athletes[] | select((.stats|length)==13) | {p:.athlete.id, s:.starter, min:(.stats[0]|tonumber? // 0), reb:(.stats[5]|tonumber? // 0), oreb:(.stats[10]|tonumber? // 0), dreb:(.stats[11]|tonumber? // 0), pf:(.stats[12]|tonumber? // 0)} | select(.min > 0)]} | . + {M:([.a[].min]|add), O:([.a[].oreb]|add), D:([.a[].dreb]|add)}] as $T | select(($T|length)==2 and $T[0].M > 150 and $T[1].M > 150 and $T[0].nm=="MIN,PTS,FG,3PT,FT,REB,AST,TO,STL,BLK,OREB,DREB,PF") | range(0;2) as $i | $T[$i] as $me | $T[1-$i] as $op | $me.a[] | {g:$g, d:$d, t:$me.t, o:$op.t, p, s, min, reb, oreb, dreb, gm:($me.M/5), dch:(.min/($me.M/5)*($me.D+$op.O)), och:(.min/($me.M/5)*($me.O+$op.D))}' > ncaab_pg.jsonl
```

### P2 NCAAB as-of features
```
jq -s -c 'sort_by(.d) | group_by(.d) | reduce .[] as $day ({P:{}, T:{}, L:[0,0], out:[]}; . as $S | ($day | group_by(.g) | map({g:.[0].g, pool:(([.[].reb]|add) / .[0].gm * 40), teams:([.[].t]|unique)})) as $G | ($G | reduce .[] as $x ({}; .[$x.g] = $x.pool)) as $GP | ($day | map(. as $r | ($S.P[$r.p] // []) as $h | select(($h|length) >= 5) | ($S.T[$r.t] // []) as $ht | ($S.T[$r.o] // []) as $ho | {d:$r.d, g:$r.g, p:$r.p, t:$r.t, st:$r.s, min:$r.min, reb:$r.reb, ch:($r.dch+$r.och), gm:$r.gm, pool:$GP[$r.g], n:($h|length), r20:([$h[-20:][][0]]|add), m20:([$h[-20:][][1]]|add), c20:([$h[-20:][][2]]|add), r5:([$h[-5:][][0]]|add), m5:([$h[-5:][][1]]|add), c5:([$h[-5:][][2]]|add), mexp:([$h[-10:][][1]]|add/length), tp:(if ($ht|length) >= 3 then ($ht|add/length) else null end), op:(if ($ho|length) >= 3 then ($ho|add/length) else null end), lg:(if $S.L[1] > 0 then $S.L[0]/$S.L[1] else null end)})) as $rows | .out += $rows | reduce $day[] as $r (.; .P[$r.p] = ((.P[$r.p] // []) + [[$r.reb, $r.min, ($r.dch+$r.och)]])[-20:]) | reduce $G[] as $x (.; reduce $x.teams[] as $tm (.; .T[$tm] = ((.T[$tm] // []) + [$x.pool])[-10:]) | .L = [.L[0] + $x.pool, .L[1] + 1])) | .out[]' ncaab_pg.jsonl > ncaab_feat.jsonl
```

### P3 NCAAB ladder and mechanism → `res_ncaab_reb.json`
Models (Poisson tails, rungs 4/6/8/10/12; eligible rows n ≥ 8 earlier games, L10 minutes ≥ 20):
`A` raw rate = (r20/m20)·mexp; `B` = cs·mexp/40·ph with cs = (r20+12)/(c20+60) and ph = tp+op−lg; `B0` = B with ph = lg; `Bh` = B with ch5 = (r5+30·cs)/(c5+30).
```
jq -s -c 'def ptail($mu; $k): 1 - ([range(0; $k)] | map(. as $j | ((0 - $mu) + $j*($mu|log) - (($j+1)|lgamma)) | exp) | add); def corr(f; g): (map(f)|add/length) as $mx | (map(g)|add/length) as $my | (map((f - $mx)*(g - $my))|add) / (((map((f - $mx)|.*.)|add) * (map((g - $my)|.*.)|add))|sqrt); def pd(a; b): group_by(.d) | map({x:(map(((a - .y)|.*.) - ((b - .y)|.*.))|add), n:length}) | (map(.x)|add) as $sx | (map(.n)|add) as $sn | ($sx/$sn) as $m | {m:$m, se:((map((.x - $m*.n)|.*.)|add)|sqrt/$sn), dates:length}; map(select(.n >= 8 and .mexp >= 20 and .tp != null and .op != null and .lg != null and .c20 > 0 and .ch > 0)) | map(. + {cs:((.r20 + 12)/(.c20 + 60)), ph:(.tp + .op - .lg)} | . + {ch5:((.r5 + 30*.cs)/(.c5 + 30)), cn:(.reb/.ch), rate:(.r20/.m20)}) as $E | {n:($E|length), players:($E|map(.p)|unique|length), dates:($E|map(.d)|unique|length), dmin:($E|map(.d)|min), dmax:($E|map(.d)|max), chper40_sd_across_players:($E|map(.c20/.m20*40) as $v | ($v|add/length) as $m | ($v|map((. - $m)|.*.)|add/length|sqrt)), chper40_mean:($E|map(.c20/.m20*40)|add/length), r_conv_prior_next:($E|map(select(.ch >= 8))|corr(.cs; .cn)), r_conv_hot5:($E|map(select(.ch >= 8))|corr((.ch5 - .cs); (.cn - .cs))), r_rate_conv:($E|corr((.rate|log); (.cs|log))), r_pool_hat_actual:($E|corr(.ph; .pool)), sd_pool:($E|(map(.pool)|add/length) as $m | map((.pool - $m)|.*.)|add/length|sqrt), disp_reb:($E|map(select(.ch >= 8))|map(((.reb - .cs*.ch)|.*.)/(.ch*.cs*(1 - .cs)))|add/length), lad:($E | map(. as $r | [4,6,8,10,12] | map(. as $k | {d:$r.d, k:$k, y:(if $r.reb >= $k then 1 else 0 end), pA:ptail($r.rate*$r.mexp; $k), pB:ptail($r.cs*$r.mexp/40*$r.ph; $k), pB0:ptail($r.cs*$r.mexp/40*$r.lg; $k), pBh:ptail($r.ch5*$r.mexp/40*$r.ph; $k)})) | add | {N:length, brier:{A:(map((.pA - .y)|.*.)|add/length), B:(map((.pB - .y)|.*.)|add/length), B0:(map((.pB0 - .y)|.*.)|add/length), Bh:(map((.pBh - .y)|.*.)|add/length)}, dBA:pd(.pB; .pA), dBB0:pd(.pB; .pB0), dB0A:pd(.pB0; .pA), dBhB:pd(.pBh; .pB), floorsB:(map(select(.pB >= 0.85))|{n:length, hit:(map(.y)|add/length), p:(map(.pB)|add/length)}), floorsA:(map(select(.pA >= 0.85))|{n:length, hit:(map(.y)|add/length), p:(map(.pA)|add/length)}), ceilB:(map(select(.pB <= 0.15))|{n:length, hit:(map(.y)|add/length), p:(map(.pB)|add/length)}), ceilA:(map(select(.pA <= 0.15))|{n:length, hit:(map(.y)|add/length), p:(map(.pA)|add/length)})})}' ncaab_feat.jsonl
```

### P4 NCAAB opponent-pool adjustment on the raw rate → `res_ncaab_pool.json`
`A2` = A·(tp+op−lg)/tp; `A3` = A·op/lg. (The `floor_hi` field in the output is a grouping bug — the `ratio` field is not on the flattened rows — ignore it.)
```
jq -s -c 'def ptail($mu; $k): …same…; def pd(a; b): …same…; map(select(.n >= 8 and .mexp >= 20 and .tp != null and .op != null and .lg != null and .c20 > 0 and .ch > 0)) | map(. + {rate:(.r20/.m20), ratio:((.tp + .op - .lg)/.tp)}) | map(. as $r | [4,6,8,10,12] | map(. as $k | {d:$r.d, k:$k, y:(if $r.reb >= $k then 1 else 0 end), pA:ptail($r.rate*$r.mexp; $k), pA2:ptail($r.rate*$r.mexp*$r.ratio; $k), pA3:ptail($r.rate*$r.mexp*(($r.op)/$r.lg); $k)})) | add | {N:length, A:(map((.pA - .y)|.*.)|add/length), A2:(map((.pA2 - .y)|.*.)|add/length), A3:(map((.pA3 - .y)|.*.)|add/length), dA2A:pd(.pA2; .pA), dA3A:pd(.pA3; .pA), floorsA2:(map(select(.pA2 >= 0.85))|{n:length, hit:(map(.y)|add/length), p:(map(.pA2)|add/length)})}' ncaab_feat.jsonl
```

### P5 NHL goalie as-of features → `nhl_g.jsonl`
```
jq -s -c 'map(select(.st != null and .st_sa != null)) | sort_by(.d) | group_by(.d) | reduce .[] as $day ({ta:{}, sf:{}, g:{}, out:[]}; . as $S | ($day | map(. as $r | {d, s, gid, t, o, st, sa:.st_sa, ga:.st_ga, toi:.st_toi, tsa:.sa, ta20:($S.ta[$r.t] // []), sf20:($S.sf[$r.o] // []), gh:($S.g[($r.st|tostring)] // [])} | {d,s,gid,t,o,st,sa,ga,toi,tsa, nta:(.ta20|length), ta:(if (.ta20|length) > 0 then (.ta20|add/length) else null end), nsf:(.sf20|length), sfo:(if (.sf20|length) > 0 then (.sf20|add/length) else null end), ng:(.gh|length), gsa:([.gh[][0]]|add // 0), gga:([.gh[][1]]|add // 0), gsa5:([.gh[-5:][][0]]|add // 0), gga5:([.gh[-5:][][1]]|add // 0), gsv20:(if (.gh|length) > 0 then ([.gh[-20:][] | .[0]-.[1]]|add/length) else null end), gsa20:(if (.gh|length) > 0 then ([.gh[-20:][] | .[0]]|add/length) else null end)})) as $rows | .out += $rows | reduce $day[] as $r (.; .ta[$r.t] = ((.ta[$r.t] // []) + [$r.sa])[-20:] | .sf[$r.o] = ((.sf[$r.o] // []) + [$r.sa])[-20:] | .g[($r.st|tostring)] = ((.g[($r.st|tostring)] // []) + [[$r.st_sa, $r.st_ga]])[-60:])) | .out[]' ../CLA-110_scripts/tg.jsonl > nhl_g.jsonl
```

### P6 NHL saves ladder → `res_nhl_saves_ladder.json`
Constants fit on 2024 rows only (LG = league save %, SDSA = SD of SA around forecast, SDA = SD of saves around goalie L20 mean); scored on 2025 and 2026. Normal approximations with continuity correction, rungs 20/23/26/29/32. `A` raw saves (L20 mean); `V` = sah·svs with svs = (saves60 + 1500·LG)/(SA60 + 1500); `V0` league save %; `Vh` L5 save % shrunk with k = 300 toward svs. Body: see the run in the session log (same `Phi` as P8).

### P7 NHL mechanism → `res_nhl_mech.json`
Correlations (forecast vs actual SA; prior 60-start save % vs next-game save %; L5−L60 vs next−L60), cross-goalie SD, GA-given-SA dispersion, pulled share, variance of saves vs SA. (Its `floor26_by_pulled` field is unusable: three rows.)

### P8 NHL floor misses by pulled starter → `res_nhl_floor_misses.json`
```
jq -s -c 'def Phi($x): ($x|fabs) as $a | (1/(1+0.2316419*$a)) as $t | (0.3989422804*((0 - $a*$a/2)|exp)) as $d | (1 - $d*$t*(0.31938153 + $t*(0 - 0.356563782 + $t*(1.781477937 + $t*(0 - 1.821255978 + $t*1.330274429))))) as $p | if $x >= 0 then $p else 1 - $p end; map(select(.ng >= 10 and .nta >= 10 and .nsf >= 10 and .s >= 2025) | . + {sah:((.ta + .sfo)/2), sv:(.sa - .ga), pulled:(.toi < 3400)} | . + {svs:(((.gsa - .gga) + 1500*0.90083)/(.gsa + 1500))}) | map(. as $r | [20,23,26,29,32] | map(. as $k | {s:$r.s, k:$k, pulled:$r.pulled, y:(if $r.sv >= $k then 1 else 0 end), pV:Phi(($r.sah*$r.svs - $k + 0.5)/(($r.svs*$r.svs*47.98 + $r.sah*$r.svs*(1 - $r.svs))|sqrt))})) | add | map(select(.pV >= 0.85)) | {n:length, by_season:(group_by(.s)|map({s:.[0].s, n:length, miss:(map(select(.y == 0))|length), miss_pulled:(map(select(.y == 0 and .pulled))|length), hit_not_pulled:(map(select(.pulled|not))|map(.y)|add/length), p_not_pulled:(map(select(.pulled|not))|map(.pV)|add/length), hit_all:(map(.y)|add/length)})), by_rung:(group_by(.k)|map({k:.[0].k, n:length, hit:(map(.y)|add/length), p:(map(.pV)|add/length)}))}' nhl_g.jsonl
```
(47.98 = SDSA² from P6.)

### P9 NHL tail totals by goalie save % and by shot volume → `res_nhl_totals.json`
`cat nhl_g.jsonl ../CLA-110_scripts/tg.jsonl | jq -n -c 'reduce inputs as $r ({}; if ($r|has("tot")) …'` — pairs both starters per game, keeps games where both have ≥10 earlier starts, scores 2025 and 2026 games, tercile cuts from the test window's feature values only (no outcomes). The first run divided `length/length` inside the cell and printed 1.0 everywhere; the saved output is the corrected rerun.

### P10 NFL extract → `nfl_def.jsonl`
`grep -H "" nfl_week_2020..2025.csv nfl_week_2026.csv | jq -R -s …` — per-file header index, REG season only; defender rows tk = def_tackles_solo + def_tackle_assists, opl = opponent pass attempts + carries + sacks; team rows with fumbles_total and fumbles_lost_total.

### P11 NFL tackle ladder → `res_nfl_tackles.json`
Rows 2022–2026, ≥6 earlier games, L8 mean ≥ 2.5 tackles. `A` Poisson(L8 mean); `B` Poisson(shs·oh) with shs = (tk8 + 200·pos share)/(pl8 + 200), oh = mean of opponent offensive plays L8 and own defence plays faced L8; `B0` raw L8 share·oh; `Bh` L3 share shrunk with k = 60; `V` shs·own L8 plays faced. Rungs 3/5/7/9, week-clustered paired Brier SEs.

### P12 NFL fumble-recovery persistence → `res_nfl_fumbles.json`
Team-season odd-week vs even-week share of own fumbles lost (≥3 fumbles in each half), 2020–2026 (2026 weeks ≤ 16).
