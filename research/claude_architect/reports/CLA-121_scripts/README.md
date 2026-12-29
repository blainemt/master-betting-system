# CLA-121 scripts and extracts

Every number in the report came from inline single-line `jq` programs run from the repo root on 2026-12-26.
`python3`, `duckdb` and `jq -f` are refused in this runner, so the programs are recorded here as text and the
Python prototype (`cla121_mlb_tail_boosters_proto.py`) **has not been executed**.
`D` below stands for `research/claude_architect/reports/CLA-121_scripts`; type the path in full where shell variables are refused.

## Files

| File | Rows | One row per | Content |
|---|---|---|---|
| `ls.jsonl` | 7,303 (7,289 unique `pk`) | regular-season final game 2023–2025 | `pk`, `y`, `d`, `t`, `gn`, `v` venue id, `hid`/`aid` team ids, `hp`/`ap` probable pitchers, `hs`/`as`, `inn`, `h5`/`a5` runs in innings 1–5, `h1`/`a1` first-inning runs, `hh`/`ah` hits. Two 2024 games have no line score (`h5` null) |
| `feat.jsonl` | 6,352 | game with weather and a clean six-book close (2023–Aug 2025) | every field of `CLA-086_scripts/mlb_feat.jsonl` plus the strictly as-of fields below |
| `wf_ceiling.json` | 1 | — | walk-forward logistic for NO Over legs at offsets +6..+9 with feature groups (test 2024, 2025); includes per-leg predictions for `M0` and `ALL` |
| `wf_market.json` | 1 | — | walk-forward market-only models on 2021–Aug 2025 (test 2022–2025), exact-gap legs |
| `wf_floor.json` | 1 | — | walk-forward logistic for YES Over legs at offsets −5..−7 with feature groups |
| `wf_market_floor.json` | 1 | — | walk-forward market-only floor models on 2021–Aug 2025 (test 2022–2025), exact-gap legs 4.5..8 below the close; `full.F3` is the all-data fit; `gaps` and `gaps_band` are raw miss rates |
| `cla121_model_v1.json` | 1 | — | coefficients and thresholds of spec v1 (report §7) |
| `cla121_mlb_tail_boosters_proto.py` | — | — | prototype of the feature builder, probability model, flags, shadow writer and grader. Not executed |

## As-of fields added in `feat.jsonl`

All are built from games with an official date strictly before the game's date (a doubleheader's first game never feeds the second).

| Field | Definition |
|---|---|
| `l5`, `lL`, `lR` | League means to date: runs per team in innings 1–5, in innings 6+, and per game (cumulative from 2023-03-30; fixed priors 2.45 / 2.0 / 4.5 for the first 200 games) |
| `sxh`, `sxa`, `snh`, `sna` | Starter proxy for the home and away probable pitcher: opponent runs in innings 1–5 of his earlier starts, this season plus half weight on last season, shrunk with 10 starts at `l5`. `sn*` is the weighted start count |
| `offh`, `offa`, `bph`, `bpa`, `tgh`, `tga` | Team runs scored per game and runs allowed in innings 6+ per game, season to date, shrunk with 30 games at a prior that is half last season's team rate and half the league mean. `tg*` = games so far |
| `ra3h`, `ra3a`, `la3h`, `la3a`, `g3h`, `g3a`, `x1h`, `x1a` | Runs allowed, late runs allowed and games over the previous three days; `x1*` = the team played more than nine innings yesterday |
| `pf`, `pfn` | Shrunk log park factor: log of (runs per game at this venue with this home team) over (runs per game in this team's road games), all earlier games in the data, multiplied by n / (n + 243). Zero when either sample is under 20 games. `pfn` = home games counted |
| `vres`, `vrn`, `vb` | Venue mean of (total − close) to date shrunk with 100 games at zero; games counted; shrunk venue rate of total+8 busts |

## Programs

### 1. Line scores
```sh
cat research/freebuff_runs/fbq530_work/raw/sched_2023.json research/freebuff_runs/fbq530_work/raw/sched_2024.json research/freebuff_runs/fbq530_work/raw/sched_2025.json | jq -c '.dates[].games[] | select(.gameType=="R" and (.status.detailedState=="Final" or .status.detailedState=="Completed Early") and .teams.home.score != null) | {pk:.gamePk, y:(.season|tonumber), d:.officialDate, t:.gameDate, gn:.gameNumber, v:.venue.id, hid:.teams.home.team.id, aid:.teams.away.team.id, hp:(.teams.home.probablePitcher.id // null), ap:(.teams.away.probablePitcher.id // null), hs:.teams.home.score, as:.teams.away.score, inn:(.linescore.innings|length), h5:([.linescore.innings[0:5][] | (.home.runs // 0)]|add), a5:([.linescore.innings[0:5][] | (.away.runs // 0)]|add), h1:(.linescore.innings[0].home.runs // 0), a1:(.linescore.innings[0].away.runs // 0), hh:(.linescore.teams.home.hits // null), ah:(.linescore.teams.away.hits // null)}' > $D/ls.jsonl
```

### 2. As-of feature table
```sh
cat $D/ls.jsonl research/claude_architect/reports/CLA-086_scripts/mlb_feat.jsonl | jq -c -n 'def dt: (. + "T00:00:00Z") | fromdate; def st($S; $y; $p; $l5): if $p == null then {n:0, x:$l5} else (($S.P["\($y)|\($p)"] // {n:0,r:0}) as $c | ($S.P["\($y - 1)|\($p)"] // {n:0,r:0}) as $q | ($c.n + 0.5*$q.n) as $n | {n:$n, x:(($c.r + 0.5*$q.r + 10*$l5)/($n + 10))}) end; def tm($S; $y; $t; $lR; $lL): ($S.T["\($y)|\($t)"] // {g:0, rs:0, ra:0, la:0}) as $c | ($S.T["\($y - 1)|\($t)"] // null) as $q | (if $q != null and $q.g > 0 then {rs:(0.5*$q.rs/$q.g + 0.5*$lR), la:(0.5*$q.la/$q.g + 0.5*$lL)} else {rs:$lR, la:$lL} end) as $pr | {g:$c.g, off:(($c.rs + 30*$pr.rs)/($c.g + 30)), bp:(($c.la + 30*$pr.la)/($c.g + 30))}; def load($S; $t; $d): [($S.rec[$t|tostring] // [])[] | select((($d|dt) - (.d|dt))/86400 <= 3)] | {g3:length, ra3:((map(.ra)|add) // 0), la3:((map(.la)|add) // 0), x1:(map(select(.inn > 9 and ((($d|dt) - (.d|dt))/86400 <= 1)))|length)}; def pkf($S; $v; $h): ($S.V["\($v)|\($h)"] // {n:0,r:0}) as $a | ($S.R[$h|tostring] // {n:0,r:0}) as $b | if $a.n >= 20 and $b.n >= 20 then {n:$a.n, pf:(((($a.r/$a.n)/($b.r/$b.n))|log) * ($a.n/($a.n + 243)))} else {n:$a.n, pf:0} end; reduce inputs as $r ({g:[], f:{}}; if $r.hid != null then .g += [$r] else .f[$r.pk|tostring] = $r end) | .f as $F | (.g | unique_by(.pk) | group_by(.d)) as $D | reduce $D[] as $day ({P:{}, T:{}, V:{}, R:{}, VR:{}, L:{n:0,tot:0,r5:0,late:0}, rec:{}, out:[]}; . as $S | ($S.L) as $L | (if $L.n > 200 then $L.r5/(2*$L.n) else 2.45 end) as $l5 | (if $L.n > 200 then $L.late/(2*$L.n) else 2.0 end) as $lL | (if $L.n > 200 then $L.tot/(2*$L.n) else 4.5 end) as $lR | .out += [ $day[] | . as $g | $F[$g.pk|tostring] as $m | select($m != null) | st($S; $g.y; $g.hp; $l5) as $sh | st($S; $g.y; $g.ap; $l5) as $sa | tm($S; $g.y; $g.hid; $lR; $lL) as $th | tm($S; $g.y; $g.aid; $lR; $lL) as $ta | load($S; $g.hid; $g.d) as $lh | load($S; $g.aid; $g.d) as $la | pkf($S; $g.v; $g.hid) as $p | ($S.VR[$g.v|tostring] // {n:0,s:0,b:0}) as $vr | $m + {gn:$g.gn, h5:$g.h5, a5:$g.a5, h1:$g.h1, a1:$g.a1, l5:$l5, lR:$lR, lL:$lL, snh:$sh.n, sxh:$sh.x, sna:$sa.n, sxa:$sa.x, tgh:$th.g, offh:$th.off, bph:$th.bp, tga:$ta.g, offa:$ta.off, bpa:$ta.bp, ra3h:$lh.ra3, la3h:$lh.la3, g3h:$lh.g3, x1h:$lh.x1, ra3a:$la.ra3, la3a:$la.la3, g3a:$la.g3, x1a:$la.x1, pfn:$p.n, pf:$p.pf, vrn:$vr.n, vres:($vr.s/($vr.n + 100)), vb:(($vr.b + 5.3)/($vr.n + 100))} ] | reduce $day[] as $g (.; ($g.hs + $g.as) as $tot | ($g.as - ($g.a5 // 0)) as $aL | ($g.hs - ($g.h5 // 0)) as $hL | (if $g.hp != null then .P["\($g.y)|\($g.hp)"] |= {n:((.n // 0) + 1), r:((.r // 0) + ($g.a5 // 0))} else . end) | (if $g.ap != null then .P["\($g.y)|\($g.ap)"] |= {n:((.n // 0) + 1), r:((.r // 0) + ($g.h5 // 0))} else . end) | .T["\($g.y)|\($g.hid)"] |= {g:((.g // 0) + 1), rs:((.rs // 0) + $g.hs), ra:((.ra // 0) + $g.as), la:((.la // 0) + $aL)} | .T["\($g.y)|\($g.aid)"] |= {g:((.g // 0) + 1), rs:((.rs // 0) + $g.as), ra:((.ra // 0) + $g.hs), la:((.la // 0) + $hL)} | .rec[$g.hid|tostring] = (((.rec[$g.hid|tostring] // []) + [{d:$g.d, ra:$g.as, la:$aL, inn:$g.inn}])[-6:]) | .rec[$g.aid|tostring] = (((.rec[$g.aid|tostring] // []) + [{d:$g.d, ra:$g.hs, la:$hL, inn:$g.inn}])[-6:]) | .V["\($g.v)|\($g.hid)"] |= {n:((.n // 0) + 1), r:((.r // 0) + $tot)} | .R[$g.aid|tostring] |= {n:((.n // 0) + 1), r:((.r // 0) + $tot)} | .L |= {n:(.n + 1), tot:(.tot + $tot), r5:(.r5 + ($g.h5 // 0) + ($g.a5 // 0)), late:(.late + $aL + $hL)} | ($F[$g.pk|tostring]) as $m | (if $m != null then .VR[$g.v|tostring] |= {n:((.n // 0) + 1), s:((.s // 0) + $tot - $m.tl), b:((.b // 0) + (if $tot > (($m.tl + 8)|floor) then 1 else 0 end))} else . end))) | .out[]' > $D/feat.jsonl
```

### 3. Slopes within exact closing-total cells, date-clustered (report §4.2)
The prepared feature vector and the estimator; outcomes `res`, `b7`, `b8`, `b9`, `f6`, each on the full sample and on 2023–24 and 2025 separately.
```sh
jq -s -c 'def r4: .*10000|round/10000; def prep: map(. + {sx:(.sxh+.sxa-2*.l5), bp:(.bph+.bpa-2*.lL), off:(.offh+.offa-2*.lR), pf10:(.pf*10), T10:(if .roof or .T==null then 0 else (.T-72)/10 end), wo10:(if .roof then 0 else .wo/10 end), rf:(if .roof then 1 else 0 end), ra3:((.ra3h+.ra3a-23)/10), la3:((.la3h+.la3a-9)/10), x1e:(if (.x1h+.x1a) > 0 then 1 else 0 end), coors:(if .v==19 then 1 else 0 end), thin:(if (.snh < 3 or .sna < 3) then 1 else 0 end), res:(.tot-.tl), b7:(if .tot > ((.tl+7)|floor) then 1 else 0 end), b8:(if .tot > ((.tl+8)|floor) then 1 else 0 end), b9:(if .tot > ((.tl+9)|floor) then 1 else 0 end), f6:(if .tot <= ((.tl-6)|floor) then 1 else 0 end)}); def fe($x; $y; $g): (group_by(if $g then .tl else 0 end) | map(select(length >= 2) | ((map(.[$x])|add)/length) as $mx | ((map(.[$y])|add)/length) as $my | .[] | {d, a:(.[$x]-$mx), u0:(.[$y]-$my)})) as $r | ($r|map(.a*.a)|add) as $sxx | (($r|map(.a*.u0)|add)/$sxx) as $b | ($r | map(. + {u:(.u0 - $b*.a)}) | group_by(.d) | map((map(.a*.u)|add)) | map(.*.) | add | sqrt) as $s | "\($b|r4) (z \(($b/($s/$sxx))*10|round/10))"; prep as $A | ("sx","bp","off","pf10","vres","coors","T10","wo10","rf","ra3","la3","x1e","thin") as $x | {x:$x, tot_raw:($A|fe($x;"tot";false)), res:($A|fe($x;"res";true)), b8:($A|fe($x;"b8";true)), f6:($A|fe($x;"f6";true))}' $D/feat.jsonl
```

### 4. Walk-forward logistic (report §4.3, §6)
Newton steps with a ridge of 0.01, seven iterations, no pivoting. The core functions, shared by all three walk-forward programs:
```
def dot($a; $b): reduce range(0; $a|length) as $i (0; . + $a[$i]*$b[$i]);
def solve($A; $b): ($b|length) as $n | reduce range(0;$n) as $i ([range(0;$n) as $r | $A[$r] + [$b[$r]]]; . as $M | ($M[$i][$i]) as $pv | (.[$i] = [$M[$i][] / $pv]) | . as $M2 | reduce (range(0;$n) | select(. != $i)) as $r (.; ($M2[$r][$i]) as $f | .[$r] = [range(0;$n+1) as $c | $M2[$r][$c] - $f*$M2[$i][$c]])) | map(.[$n]);
def fit($rows; $p; $n0): reduce range(0;7) as $it ([range(0;$p) as $a | if $a < $n0 then (0 - 2.8) else 0 end]; . as $B | [$rows[] | dot(.x; $B) as $e | (1/(1 + ((0 - $e)|exp))) as $q | {x, g:(.y - $q), w:($q*(1-$q))}] as $R | [range(0;$p) as $a | (([$R[] | .g * .x[$a]] | add) - 0.01*$B[$a])] as $G | [range(0;$p) as $a | [range(0;$p) as $b | if $b < $a then 0 else ([$R[] | .w * .x[$a] * .x[$b]] | add) end]] as $U | [range(0;$p) as $a | [range(0;$p) as $b | (if $b < $a then $U[$b][$a] else $U[$a][$b] end) + (if $a == $b then 0.01 else 0 end)]] as $H | solve($H; $G) as $s | [range(0;$p) as $a | $B[$a] + $s[$a]]);
```
(They are shown on three lines for reading; the runner needs the whole program on one line.)

- **Ceilings with features** (`wf_ceiling.json`): legs `(6,7,8,9) as $k`, bust `tot > floor(tl + k)`; vector = four rung dummies, then `tl − 8.5`, half-run-close dummy, `(tp − 0.5) × 10`, Coors, `pf × 10`, `(T − 72)/10` (0 under a roof), signed wind out / 10 (0 under a roof), roof, `sx`, `bp`, `off`, `ra3`, `x1e`, `thin`. Models: `M0` = first 7 columns; `PW` adds columns 7–11; `SB` adds 12–17; `OFF` adds column 14; `ALL` = 18 columns. Folds: train 2023 → test 2024; train 2023–24 → test 2025.
- **Market only** (`wf_market.json`): legs are every rung `N + 0.5`, `N` = 13..21, with gap `g = N + 0.5 − tl` in 6.5..11; vector = 1, `g − 8.5`, `tl − 8.5`, whole-number-close dummy, `(tp − 0.5) × 10`, `(g − 8.5)²`. Models `L1` (3 columns), `L2` (+ whole), `L3` (+ price), `L4` (L2 + square); comparators `T0` (as-of rate by exact gap) and `TB` (as-of rate by `floor(g)` and five closing-total bands, the CLA-086 class definition, cells of 100+ legs). Expanding by season, test 2022–2025. `full` holds the all-data fits of `L2` and `L3`.
- **Floors with features** (`wf_floor.json`): legs `(5,6,7) as $k`, miss `tot <= floor(tl − k)`; three rung dummies then the same 14 game columns. Models `M0`, `PFX` (Coors, park factor), `WX` (temperature, wind, roof), `SB`, `SEL` (Coors, park factor, wind, extras yesterday, thin starter), `ALL`.

Brier differences are clustered by date: `group_by(.d) | map(map(.dv)|add) | map(.*.) | add | sqrt`, divided by the leg count.

## Traps met

- The CLA-086 offset `k` (`tot <= floor(total + k)`) mixes two gaps: at a half-run close the rung sits `k` above the close, at a whole-number close `k + 0.5` above. Key tables on the exact gap `rung − close` and on whether the close is a whole number.
- The six-book consensus over price at the main line (`tp`) carries information the posted number does not; a table keyed on the number alone is biased in opposite directions for over-juiced and under-juiced closes.
- `add` over an empty innings array returns null: two 2024 games have no line score. The feature builder counts those as zero runs.
- Timing: the 18-column ceiling fit took 3.0 minutes alone; the market-only fit and the floor fit ran at the same time and took 2.7 and 2.4 minutes; the market-only floor fit took under a minute. Three at once was not tried.
- **Market-only floors** (`wf_market_floor.json`): legs are rungs `N + 0.5`, `N` = 0..5, with gap `tl − N − 0.5` in 4.5..8, miss `t <= N`; vector = 1, `g − 6`, `tl − 8.5`, whole-number dummy, `(tp − 0.5) × 10`; models `F1` (3 columns), `F2`, `F3`; comparator `T0`.
- Flag test (report §4.4): `jq -s` over `wf_ceiling.json` then `feat.jsonl` (two file arguments), joining the `M0` predictions to features on `pk`; excess = mean of `y − p` over flagged legs, z = sum of `y − p` over the square root of the sum of squared per-date sums.
