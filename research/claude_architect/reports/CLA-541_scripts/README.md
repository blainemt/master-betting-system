# CLA-541 scripts — cross-sport transfer of umpire called-strike tendency (official "zone composition")

Run 2026-12-28 01:27–01:55 PT as Claude Architect Worker 8. All passes are inline `jq`; no Python was executed.
No SQLite database was opened. No result for any game dated 2026-12-27 or later was used.

## Concept

MLB-06 (umpire called-strike tendency) is a *composition* trait: given a pitch the batter did not swing at,
how often does this official call it the pitcher-friendly way. The volume of decisions (takes) is set by the
players. The cross-sport analog is therefore the share of an official's whistles that turn into the
scoring-relevant outcome, **after removing whistle volume**:

| Sport | Volume (removed) | Composition residual `c` |
|---|---|---|
| NBA | personal fouls per 48 | FTA per 48 − R_league × PF per 48 (shooting-foul / and-one boundary) |
| NCAAB | personal fouls | FTA − R_league × PF |
| NHL | power-play opportunities per 60 | PIM per 60 − R_league × PPO per 60 (non-PP minutes: coincidentals, majors, misconducts) |
| NFL | accepted penalties | penalty first downs ÷ penalties (drive-extending share), referee split-half only |
| NCAAF | — | no officials on disk |
| MLB | takes | called strikes above expected (native; seven earlier nulls, not re-run) |

`R_league` is the league FTA/PF (or PIM/PPO) ratio of strictly earlier dates of the current season once it has
100 games, otherwise the previous season's final ratio. Each official keeps running sums of `c` and the
volume residual `v` over strictly earlier dates (carried across seasons, no decay). Shrunk index
`sc / (n + 20)`; crew index = mean over the crew's officials; `nmin` = fewest earlier games among the crew.

## Files

| File | Rows | Content |
|---|---|---|
| `nba_g541.jsonl` | 4,006 | NBA games 2023-10-24 to 2026-12-25: per-48 PF/FTA/points, `c`, `v`, `p` (points − league mean), `e` (points − ESPN close, 2026-27 only), `ic`, `iv`, `nmin` |
| `ncaab_g541.jsonl` | 2,757 | NCAAB 2026-27 (Nov 1 to Dec 24): same fields; `e` = points − DraftKings close (CLA-044 table) |
| `nhl_g541.jsonl` | 4,535 | NHL 2023-24 to 2026-12-22: per-60 PPO/PIM, goals from CLA-148 `nhl_g.jsonl` (to Nov 28 2026) |
| `nfl_ref541.jsonl` | 81 | ESPN graded NFL games: game id, date, referee (crew chief) |
| `legs541_nba.jsonl` | 10,685 | Real Kalshi NBA legs Dec 3–25 (CLA-148 `nba_legs_crew.jsonl`) with as-of centred composition z `zc` and volume z `zv`; schema `cla541.crew_zone_comp.leg.v1` |

Inputs: `CLA-148_scripts/{nba_hist,nba_2026,ncaab_g,nhl_g,nba_legs_crew}.jsonl`, `CLA-527_scripts/{nba_half,h_nfl}.jsonl`,
`CLA-246_scripts/games_all.jsonl`, `CLA-044_scripts/analysis_2027.jsonl`, `CLA-518_scripts/nfl_g518.jsonl`,
`CLA-055_scripts/legs_graded.jsonl`, `data/raw/grading/espn_nfl_*.json`.

## Programs (exact bodies as run; paths abbreviated: `R=research/claude_architect/reports`)

### P1 NBA builder
```
cat R/CLA-148_scripts/nba_hist.jsonl R/CLA-148_scripts/nba_2026.jsonl R/CLA-527_scripts/nba_half.jsonl | jq -s -c '(map(select(.sp == "nba" and (.refs|length) > 1 and .mins > 0))|sort_by(.d)) as $G | (map(select(has("ou")))|reduce .[] as $r ({}; .[$r.gid] = $r.ou)) as $OU | (reduce ($G|group_by(.d)|.[]) as $day ({R:{},L:{},out:[]}; . as $st | ($st.L[($day[0].s|tostring)]) as $cur | ($st.L[(($day[0].s - 1)|tostring)]) as $prv | (if ($cur != null and $cur.n > 99) then $cur elif $prv != null then $prv elif ($cur != null and $cur.n > 0) then $cur else null end) as $lg | ($day|map(. as $g | ($g.pf*48/$g.mins) as $pf | ($g.fta*48/$g.mins) as $fta | ($g.pts*48/$g.mins) as $pts | (if $lg == null then null else {c: ($fta - $pf*$lg.fta/$lg.pf), v: ($pf - $lg.pf/$lg.n), p: ($pts - $lg.pts/$lg.n)} end) as $res | ($g.refs|map($st.R[.] // {n:0,sc:0,sv:0})) as $rs | {gid:$g.gid,d:$g.d,s:$g.s,refs:$g.refs,pf:$pf,fta:$fta,pts:$pts,c:$res.c,v:$res.v,p:$res.p,e:(if $OU[$g.gid] == null then null else ($g.pts - $OU[$g.gid]) end),ic:(($rs|map(.sc/(.n+20))|add)/($rs|length)),iv:(($rs|map(.sv/(.n+20))|add)/($rs|length)),nmin:($rs|map(.n)|min)})) as $rows | .out += $rows | (reduce $rows[] as $x (.; if $x.c == null then . else reduce $x.refs[] as $r (.; .R[$r] = {n: ((.R[$r].n // 0) + 1), sc: ((.R[$r].sc // 0) + $x.c), sv: ((.R[$r].sv // 0) + $x.v)}) end)) | (reduce $rows[] as $x (.; .L[($x.s|tostring)] = {n: ((.L[($x.s|tostring)].n // 0) + 1), pf: ((.L[($x.s|tostring)].pf // 0) + $x.pf), fta: ((.L[($x.s|tostring)].fta // 0) + $x.fta), pts: ((.L[($x.s|tostring)].pts // 0) + $x.pts)})))) | .out[]' > R/CLA-541_scripts/nba_g541.jsonl
```

### P2 NCAAB builder
Same reduce as P1 with: input `ncaab_g.jsonl` + `CLA-044_scripts/analysis_2027.jsonl`; rows mapped to
`{gid,d,s,refs,vol:.pf,out:.fta,pts,e:(pts − OU[gid])}`; no per-minute scaling; league state is one season
(`L = {n,vol,out,pts}`, used once `n > 99`).

### P3 NHL builder
Same reduce as P1 with: input `CLA-148_scripts/nhl_g.jsonl` (goals `t`) + `CLA-246_scripts/games_all.jsonl` (`src == "game"`);
rows `{vol: ppo*60/mins, out: pim*60/mins, pts: T[gid]}`. Missing goals add 0 to the league goal sum
(only rows after Nov 28 2026, whose own `p` is null).

### P4 persistence / link (used on all three game files)
```
def corr($x; $y): ($x|length) as $n | (($x|add)/$n) as $mx | (($y|add)/$n) as $my | ([range(0;$n)] | map(($x[.] - $mx)*($y[.] - $my))|add) as $sxy | ($x|map((. - $mx)*(. - $mx))|add) as $sxx | ($y|map((. - $my)*(. - $my))|add) as $syy | ($sxy/(($sxx*$syy)|sqrt)) as $r | {r: ($r*1000|round/1000), z: ($r*($n|sqrt)*100|round/100), b: (($sxy/$sxx)*100|round/100), n: $n};
map(select(.c != null and .nmin > 29)) as $A | {ic_c: corr($A|map(.ic); $A|map(.c)), iv_v: corr($A|map(.iv); $A|map(.v)), ic_p: corr($A|map(.ic); $A|map(.p)), ...}
```
NCAAB used `nmin > 4` and `nmin > 9`.

### P5 NBA leg join (writes `legs541_nba.jsonl`)
As-of centring: for each 2026-27 game, mean and SD of `ic` (and `iv`) over 2026-27 rated games (`nmin > 29`)
with an earlier date if there are at least 30 of them, else over 2025-26 rated games.
`zc = (ic − m)/sd`; legs keep `mid = (ask + bid)/2` (side prices), `sgn = +1` YES, −1 NO.

### P6 leg slope (date-clustered sandwich)
```
def ols($R): ($R|length) as $n | (($R|map(.x)|add)/$n) as $mx | (($R|map(.y)|add)/$n) as $my | ($R|map((.x - $mx)*(.x - $mx))|add) as $sxx | (($R|map((.x - $mx)*(.y - $my))|add)/$sxx) as $b | ($R|group_by(.d)|map(map((.x - $mx)*((.y - $my) - $b*(.x - $mx)))|add|. * .)|add) as $meat | {n: $n, gap: ($my*1000|round/10), b_pp_per_sd: ($b*1000|round/10), se: ((($meat|sqrt)/$sxx)*1000|round/10)};
x = sgn*zc, y = hit − mid
```

### P7 walk-forward offset logit (train Dec 3–14, test Dec 15–25)
```
def lg($p): (($p/(1 - $p))|log); def sg($x): 1/(1 + ((0 - $x)|exp)); def fit($R; f): reduce range(0;25) as $i (0; . as $b | ($R|map((f) as $x | sg(lg(.m) + $b*$x) as $p | {g: ((.hit - $p)*$x), h: ($p*(1 - $p)*$x*$x)})) as $u | $b + (($u|map(.g)|add)/(($u|map(.h)|add) + 0.000001))); def brier($R; $b; f): ($R|map((f) as $x | sg(lg(.m) + $b*$x) as $p | (.hit - $p)*(.hit - $p))|add/length);
m = clamp(mid, 0.01, 0.99); terms sgn*zc (composition) and sgn*zv (volume)
```

### P8 cyclic-shift placebo
Unique game ids sorted; shift k = 1..40 assigns game i the `zc` of game (i + k) mod n; re-run P6 on YES points 85c+.

### P9 NFL referee share
`nfl_ref541.jsonl` + `nfl_g518.jsonl` + `h_nfl.jsonl`; games before 2026-12-27 only; per referee with ≥ 4 games,
mean share over odd vs even games in date order; correlation across referees.

### P10 Dabble join
`CLA-055_scripts/legs_graded.jsonl` NBA rows joined on ESPN `event_id` = NBA `gid`; z centred on 2025-26 rated
games (not as-of: documented weakness); x = (+1 more / −1 less) × z, y = hit − p.

## Golden values (for anyone re-running)
- NBA pooled `ic_c` r 0.049, z 2.62, n 2,825; `iv_v` r 0.086; `ic_p` r 0.015; `e2026_ic` r −0.070 (n 284).
- NCAAB (nmin > 4) `ic_c` r 0.173 n 1,233; `e_ic` r 0.026 n 1,154.
- NHL `ic_c` r 0.015 n 3,598; Over 9.5 by composition tercile 7.5 / 7.7 / 6.0 %.
- NBA legs points 85c+ slope +0.6 ± 0.9 pp/SD (n 1,075); WF points 85c+ Brier 0.09155 → 0.09142 (n 495).
- Placebo SD 2.43 pp/SD; 11 of 40 shifts with |b| ≥ 2.6.
