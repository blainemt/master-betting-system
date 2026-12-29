# CLA-539 scripts: cross-sport transfer of the manager quick-hook index (MLB-04)

All work was done with inline `jq`, because this parallel runner blocks Python. Every program below ran as written, on one line, from `/workspace/master-betting`. Paths are absolute in the real calls. `R=research/claude_architect/reports` is used here only to shorten the text.

No SQLite database was opened. No sealed results from Dec 27, 2026 onward were used: the NHL table ends Dec 22, the NBA stints end Dec 26, NCAAB summaries end Dec 26, NFL rows are cut at 2026 week 15, and NCAAF rows dated Dec 27 or later (UTC) are dropped at analysis time.

## Inputs (all sibling extracts)

| File | Rows | Used for |
|---|---|---|
| `CLA-110_scripts/tg.jsonl` | 6,448 NHL team-games, 2024-10-04 to 2026-12-22 | starter goalie TOI, GA, SA, number of goalies used, total goals |
| `CLA-509_scripts/nhl_g.jsonl` | 6,448 | as-of goalie and team shot features, for the CLA-509 saves-floor model |
| `CLA-073_scripts/nfl.jsonl` | 7,504 NFL games, 1999–2026 | final score and closing spread (positive = home favoured) |
| `CLA-517_scripts/nfl_asof.jsonl` | 6,232 skill-player games, 2023 to 2026 wk 15 | QB snap share `op`, exit flag `ex`, as-of mean snap share `a.mo`, as-of mean yards `a.ms` |
| `CLA-061_scripts/feat.jsonl` | 2,233 lined NCAAB games, 2026-27 | DraftKings close spread `sp`, favourite margin `fm` |
| `CLA-509_scripts/ncaab_pg.jsonl` | 61,123 NCAAB player-games | starter flag `s`, minutes |
| `CLA-117_scripts/stints.jsonl` | 7,605 NBA player-games, 2026-27 | starter fourth-quarter seconds `q4`, final margin `fm` |
| `data/raw/cfb/summary/*[0-9].json` | 313 ESPN NCAAF summaries | passing box (C/ATT per passer), final score |

## Outputs

- `nhl539.jsonl`: 6,448 NHL starter rows with an as-of team quick-hook index `qh`. Fields: performance pull `pp` (two goalies used, starter TOI under 3,300 s, starter GA 3 or more), injury-type pull `inj` (same, GA under 3), trouble start `tr` (`pp` or starter GA 4 or more), and the prior same-season counts `an`, `atr`, `app`. `qh = (app + 10*lg)/(atr + 10)`, where `lg` is the expanding league pull share among trouble starts.
- `nfl_qb539.jsonl`: 1,133 NFL QB starts joined to the game result. `mg` is the team margin, `xm` the team-perspective expected margin (closing spread), `op` snap share, `yds` passing yards, `ams` as-of mean yards.
- `ncaab_tg539.jsonl`: 4,091 NCAAB team-games (40-minute games). Fields: mean starter minutes `sm`, top starter minutes `smax`, absolute margin `am`, absolute spread `as`.
- `ncaab_asof539.json`: the same rows plus the as-of hook index `idx` (mean starter minutes in prior blowouts minus prior close games with an even game id) and an independent baseline `base2` (prior close games with an odd game id), plus `r30` (as-of share of games with a 30-minute top starter).
- `cfb_qb539.jsonl`: 628 NCAAF team-games with total pass attempts `ta`, top passer attempts `top`, number of passers `nqb`, margin `mg`.

## Programs

### P1 NHL as-of hook table → `nhl539.jsonl`
```
jq -s -c 'map(. + {pp:(.ng >= 2 and .st_toi < 3300 and .st_ga >= 3), inj:(.ng >= 2 and .st_toi < 3300 and .st_ga < 3)} | . + {tr:(.pp or (.st_ga >= 4))}) | sort_by(.d, .gid) | group_by(.d) | reduce .[] as $day ({T:{}, L:{tr:0, pp:0}, out:[]}; . as $S | ($day | map(. as $r | (($r.s|tostring) + "|" + $r.t) as $k | ($S.T[$k] // {n:0, tr:0, pp:0, inj:0}) as $a | (($S.L.pp + 2) / ($S.L.tr + 10)) as $lg | {gid:$r.gid, s:$r.s, d:$r.d, t:$r.t, o:$r.o, hr:$r.hr, st:$r.st, tot:$r.tot, ot:$r.ot, sa:$r.st_sa, ga:$r.st_ga, gga:$r.gga, toi:$r.st_toi, xga:$r.xga, pp:$r.pp, inj:$r.inj, tr:$r.tr, an:$a.n, atr:$a.tr, app:$a.pp, ainj:$a.inj, lg:$lg, qh:(($a.pp + 10*$lg)/($a.tr + 10))})) as $rows | .out += $rows | reduce $day[] as $r (.; (($r.s|tostring) + "|" + $r.t) as $k | .T[$k] = ((.T[$k] // {n:0, tr:0, pp:0, inj:0}) | .n += 1 | .tr += (if $r.tr then 1 else 0 end) | .pp += (if $r.pp then 1 else 0 end) | .inj += (if $r.inj then 1 else 0 end)) | .L.tr += (if $r.tr then 1 else 0 end) | .L.pp += (if $r.pp then 1 else 0 end))) | .out[]' $R/CLA-110_scripts/tg.jsonl > $R/CLA-539_scripts/nhl539.jsonl
```

### P2 NHL persistence (split-half by game-id parity, year over year)
```
jq -s -c 'def corr($x; $y): ($x|length) as $n | ($x|add/$n) as $mx | ($y|add/$n) as $my | ([range(0;$n)] | map(($x[.]-$mx)*($y[.]-$my)) | add) / ((([$x[]|(.-$mx)*(.-$mx)]|add) * ([$y[]|(.-$my)*(.-$my)]|add))|sqrt); def rate(f): ((map(select(f and .pp))|length) / ([(map(select(f and .tr))|length),1]|max)); def trate: ((map(select(.pp))|length) / ([(map(select(.tr))|length),1]|max)); . as $A | {league:{starts:length, pp:(map(select(.pp))|length), tr:(map(select(.tr))|length), inj:(map(select(.inj))|length)}, split_half:([2024,2025,2026] | map(. as $s | ($A | map(select(.s == $s)) | group_by(.t) | map({a:rate(.gid % 2 == 0), b:rate(.gid % 2 == 1), ntr:(map(select(.tr))|length), qp:((map(select(.pp and .ga <= 4))|length)/length)})) as $T | {s:$s, teams:($T|length), mean_ntr:($T|map(.ntr)|add/length), r:corr($T|map(.a); $T|map(.b)), sd_rate:($T|map((.a+.b)/2)|(add/length) as $m|map((.-$m)*(.-$m))|add/length|sqrt)})), yoy:([[2024,2025],[2025,2026]] | map(. as $p | ($A|map(select(.s == $p[0]))|group_by(.t)|map({key:.[0].t, value:trate})|from_entries) as $y1 | ($A|map(select(.s == $p[1]))|group_by(.t)|map({key:.[0].t, value:trate})|from_entries) as $y2 | ($y1|keys|map(select($y2[.] != null))) as $K | {p:$p, n:($K|length), r:corr($K|map($y1[.]); $K|map($y2[.]))})), pull_by_ga_stay:(map(select(.tr))|group_by(.ga)|map({ga:.[0].ga, n:length, pulled:((map(select(.pp))|length)/length)}))}' $R/CLA-539_scripts/nhl539.jsonl
```

### P3 NHL as-of tercile outcomes (20+ prior team games)
```
jq -s -c '. as $A | map(select(.an >= 20)) | (map(.qh)|sort) as $q | ($q[(length/3|floor)]) as $c1 | ($q[(2*length/3|floor)]) as $c2 | map(. + {ter:(if .qh < $c1 then "1_long" elif .qh < $c2 then "2_mid" else "3_quick" end)}) | {n:length, cuts:[$c1,$c2], by:(group_by(.ter)|map({ter:.[0].ter, n:length, qh:(map(.qh)|add/length), pull_rate:((map(select(.pp))|length)/length), ntr:(map(select(.tr))|length), pull_given_tr:((map(select(.pp))|length)/(map(select(.tr))|length)), gga_given_tr:(map(select(.tr))|map(.gga)|add/length), gga_ge6:((map(select(.gga >= 6))|length)/length), tot_ge10:((map(select(.tot >= 10))|length)/length), tot_ge9:((map(select(.tot >= 9))|length)/length), tot_mean:(map(.tot)|add/length), sa_mean:(map(.sa)|add/length), st_saves_ge20:((map(select(.sa - .ga >= 20))|length)/length)}))}' $R/CLA-539_scripts/nhl539.jsonl
```

### P4 NHL saves floors at 85%+ (CLA-509 P8 model) by hook tercile
```
cat $R/CLA-539_scripts/nhl539.jsonl $R/CLA-509_scripts/nhl_g.jsonl | jq -n -c 'def Phi($x): ($x|fabs) as $a | (1/(1+0.2316419*$a)) as $t | (0.3989422804*((0 - $a*$a/2)|exp)) as $d | (1 - $d*$t*(0.31938153 + $t*(0 - 0.356563782 + $t*(1.781477937 + $t*(0 - 1.821255978 + $t*1.330274429))))) as $p | if $x >= 0 then $p else 1 - $p end; reduce inputs as $r ({Q:{}, G:[]}; if ($r|has("qh")) then .Q[($r.gid|tostring) + $r.t] = {qh:$r.qh, an:$r.an, pp:$r.pp} else .G += [$r] end) | .Q as $Q | [.G[] | select(.ng >= 10 and .nta >= 10 and .nsf >= 10 and .s >= 2025) | . + ($Q[(.gid|tostring) + .t] // {}) | select(.an != null and .an >= 20) | . + {sah:((.ta + .sfo)/2), sv:(.sa - .ga), svs:(((.gsa - .gga) + 1500*0.90083)/(.gsa + 1500))} | . as $r | [20,23,26,29,32] | map(. as $k | {qh:$r.qh, pp:$r.pp, y:(if $r.sv >= $k then 1 else 0 end), pV:Phi(($r.sah*$r.svs - $k + 0.5)/(($r.svs*$r.svs*47.98 + $r.sah*$r.svs*(1 - $r.svs))|sqrt))}) | .[] | select(.pV >= 0.85)] | (map(.qh)|sort) as $q | ($q[(length/3|floor)]) as $c1 | ($q[(2*length/3|floor)]) as $c2 | map(. + {ter:(if .qh < $c1 then "1_long" elif .qh < $c2 then "2_mid" else "3_quick" end)}) | {n:length, by:(group_by(.ter)|map({ter:.[0].ter, n:length, hit:(map(.y)|add/length), p:(map(.pV)|add/length), gap:((map(.y)|add/length) - (map(.pV)|add/length)), pulled_share:((map(select(.pp))|length)/length), miss_from_pull:((map(select(.pp and .y == 0))|length)/([(map(select(.y == 0))|length),1]|max))}))}'
```

### P5 NFL QB join → `nfl_qb539.jsonl`
```
cat $R/CLA-073_scripts/nfl.jsonl $R/CLA-517_scripts/nfl_asof.jsonl | jq -n -c 'reduce inputs as $r ({G:{}, Q:[]}; if ($r|has("hs")) then (if $r.s >= 2022 then .G[$r.g] = $r else . end) elif ($r.pos == "QB" and $r.reg) then .Q += [$r] else . end) | .G as $G | .Q[] | . as $q | $G[$q.g] as $g | select($g != null and $g.hs != null) | ($q.T == $g.h) as $home | {g:$q.g, y:$q.y, w:$q.w, nm:$q.nm, T:$q.T, O:$q.O, op:$q.op, os:$q.os, yds:$q.st, ex:$q.ex, an:$q.a.n, amo:$q.a.mo, ams:$q.a.ms, aer:$q.a.er, mg:(if $home then $g.hs - $g.as else $g.as - $g.hs end), xm:(if $home then $g.sp else (0 - $g.sp) end), tl:$g.tl}' > $R/CLA-539_scripts/nfl_qb539.jsonl
```

### P6 NFL hook by side and 60%/80%-of-mean yards floors
```
jq -s -c 'map(select(.ams > 0) | . + {hk:(.op < 0.85 and (.ex|not)), f60:(.yds >= 0.6*.ams), f80:(.yds >= 0.8*.ams)}) | . as $A | [["win17",17,100],["close",-16,17],["lose17",-100,-16]] | map(. as $b | ($A|map(select(.mg >= $b[1] and .mg < $b[2]))) | {b:$b[0], n:length, hook:((map(select(.hk))|length)/length), op:(map(.op)|add/length), f60:((map(select(.f60))|length)/length), f60_hooked:((map(select(.hk and .f60))|length)/([(map(select(.hk))|length),1]|max)), n_hooked:(map(select(.hk))|length), f80:((map(select(.f80))|length)/length)})' $R/CLA-539_scripts/nfl_qb539.jsonl
```
Favourites of 7+ (`xm >= 7`) and the team year-over-year correlation of the hook share in blowouts (17+ won or 21+ lost, at least 2 blowouts per team-season) were run with the same row definitions; see report §4.3.

### P7 NCAAB team-game table → `ncaab_tg539.jsonl`
```
cat $R/CLA-061_scripts/feat.jsonl $R/CLA-509_scripts/ncaab_pg.jsonl | jq -n -c 'reduce inputs as $r ({F:{}, P:{}}; if ($r|has("fm")) then .F[$r.id] = {d:$r.day, fm:$r.fm, sp:$r.sp, ou:$r.ou, tot:$r.tot, ot:$r.ot} elif ($r.s == true) then .P[$r.g + "|" + $r.t] = ((.P[$r.g + "|" + $r.t] // {g:$r.g, t:$r.t, o:$r.o, gm:$r.gm, m:[]}) | .m += [$r.min]) else . end) | .F as $F | .P[] | select($F[.g] != null and (.m|length) == 5) | . + $F[.g] | . + {sm:(.m|add/5), smax:(.m|max), am:(.fm|fabs), as:(.sp|fabs)} | del(.m)' > $R/CLA-539_scripts/ncaab_tg539.jsonl
```

### P8 NCAAB as-of index with an independent baseline → `ncaab_asof539.json`
```
jq -s -c 'def mean: if length > 0 then add/length else null end; map(select(.gm == 40)) | sort_by(.d) | group_by(.d) | reduce .[] as $day ({T:{}, out:[]}; . as $S | .out += ($day | map(. as $r | ($S.T[$r.t] // {b:[], ce:[], co:[], all:[], m30:[]}) as $h | $r + {nb:($h.b|length), idx:(if ($h.b|length) >= 2 and ($h.ce|length) >= 2 then ($h.b|mean) - ($h.ce|mean) else null end), base2:($h.co|mean), nall:($h.all|length), r30:(if ($h.m30|length) > 0 then ($h.m30|mean) else null end)})) | reduce $day[] as $r (.; .T[$r.t].all += [$r.sm] | .T[$r.t].m30 += [(if $r.smax >= 30 then 1 else 0 end)] | if $r.am >= 20 then .T[$r.t].b += [$r.sm] elif $r.am < 15 then (if ((($r.g|tonumber) % 2) == 0) then .T[$r.t].ce += [$r.sm] else .T[$r.t].co += [$r.sm] end) else . end)) | .out' $R/CLA-539_scripts/ncaab_tg539.jsonl > $R/CLA-539_scripts/ncaab_asof539.json
```
An earlier version used the same close-game baseline in both the index and the outcome. That shares a noise term and overstated the gradient (z −7.2). P8 splits the close games by game-id parity to remove the shared term.

### P9 NCAAB OLS with team-clustered sandwich (spread 12+)
The Gauss-Jordan `inv`, `mm` and `ols($X; $y; $cl)` defs are in the report appendix. Models: `sm ~ 1 + as + base2 + idx` and `1[smax >= 30] ~ 1 + as + r30 + idx`, clustered by team.

### P10 NCAAB walk-forward Brier (spread 8+; train before Dec 13, test Dec 13 to Dec 26)
Linear-probability fits of `1[smax >= 30]` on `[1, as, r30]` (base) and `[1, as, r30, idx]` (arm), with predictions clipped to [0.01, 0.99]. Paired Brier difference with a plain z.

### P11 NBA starter Q4 rest split-half (stints)
```
jq -s -c 'def corr(...) ...; map(select(.st)) | group_by(.g + .t) | map({g:.[0].g, t:.[0].t, d:.[0].d, fm:.[0].fm, am:(.[0].fm|fabs), q4:(map(.q4)|add/length), sec:(map(.sec)|add/length)}) | ... split by game-id parity, blowout (|fm| >= 20) minus close (|fm| < 15) starter Q4 seconds, teams with 2+ of each per half'
```

### P12 NCAAF passer share → `cfb_qb539.jsonl`, then by margin bucket and side
```
cat data/raw/cfb/summary/*[0-9].json | jq -c '(.header.competitions[0].competitors // []) as $C | (.header.competitions[0].date // "") as $dt | .boxscore.players[]? | . as $P | ($C|map(select(.id == $P.team.id))|.[0].score|tonumber? // null) as $ps | ($C|map(select(.id != $P.team.id))|.[0].score|tonumber? // null) as $os | (.statistics|map(select(.name == "passing"))|.[0].athletes // []) | map(.stats[0] | split("/") | {c:(.[0]|tonumber), a:(.[1]|tonumber)}) as $Q | ($Q|map(.a)|add // 0) as $ta | select($ta > 0) | {d:$dt[0:10], tm:$P.team.id, mg:($ps - $os), ta:$ta, top:($Q|map(.a)|max), nqb:($Q|length)}' > $R/CLA-539_scripts/cfb_qb539.jsonl
```
The analysis pass filters `.d < "2026-12-27"` (two rows dropped).

## Traps met
- In jq, `A / B as $x | body` parses as `A / (B as $x | body)`. Wrap the whole expression in parentheses before `as`.
- An object field `a:(expr) as $t | expr2` fails with "unexpected as". Move the binding into a def.
- NCAAB: an as-of index and an as-of outcome deviation that share one baseline correlate through the baseline's noise alone. Split the baseline sample.
- `cfb_qb539.jsonl` holds two rows dated 2026-12-27 UTC. Filter them before any analysis.
