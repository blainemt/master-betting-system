# CLA-074 helper notes

Run from the repo root. Everything is read-only on `data/` and on other reports' extracts, and writes only into this folder. No SQLite file, parquet file or network resource was opened.

Python and DuckDB were refused in the worker session, so every program is an inline single-line `jq` call with no apostrophes and no `#`. Negative constants are written `(0 - x)`. Each command below was run by hand on 2026-12-26 PT; this file was not executed as a script.

`R=research/claude_architect/reports` and `OUT=$R/CLA-074_scripts`

## 1. Extracts

### 1.1 `nba_pg.jsonl` (3,965 rows)

Inputs: `$R/CLA-067_scripts/pg.jsonl` (344 ESPN box scores of 2026-27, with 3PM/3PA) and `$R/CLA-058_scripts/pg2.jsonl` (baseline minutes, starts, absences, margin, overtime). One row per player-game played with at least 8 earlier games played; window = previous 20 played.

```
cat $R/CLA-067_scripts/pg.jsonl $R/CLA-058_scripts/pg2.jsonl | jq -s -c 'def mean: if length == 0 then null else (add / length) end; (map(select(.players == null)) | reduce .[] as $r ({}; .[$r.g + "|" + $r.id] = $r)) as $X | [.[] | select(.players != null) | . as $g | .players[] | select(.min > 0) | . + {g: $g.id, date: $g.date, tot: ($g.teams | map(.s) | add)}] | group_by(.id) | map(sort_by(.date) | . as $a | range(8; length) as $i | $a[$i] as $c | ($a[0:$i] | .[-20:]) as $w | ($w | map(.min) | add) as $M | select($M > 0) | ($X[$c.g + "|" + $c.id]) as $x | {g: $c.g, date: $c.date, id: $c.id, nm: $c.n, t: $c.t, pos: $c.pos, s: $c.s, n: $i, min: $c.min, pts: $c.pts, reb: $c.reb, ast: $c.ast, tpm: $c.tpm, tot: $c.tot, pmin: ($M / ($w | length)), p36: (($w | map(.pts) | add) / $M * 36), r36: (($w | map(.reb) | add) / $M * 36), a36: (($w | map(.ast) | add) / $M * 36), ta36: (($w | map(.tpa) | add) / $M * 36), mp: ($w | map(.pts) | mean), mr: ($w | map(.reb) | mean), ma: ($w | map(.ast) | mean), mt: ($w | map(.tpm) | mean), xp: ($w | map(.pts) | max), xr: ($w | map(.reb) | max), xa: ($w | map(.ast) | max), xt: ($w | map(.tpm) | max), xpra: ($w | map(.pts + .reb + .ast) | max), mpra: ($w | map(.pts + .reb + .ast) | mean), sr: ($w | map(if .s then 1 else 0 end) | mean), x: (if $x == null then null else ($x | {b10, sd10, sr10, sl, gap, newteam, trest, em, mar, q3m, ot, vnew, vout, vret, nnew}) end)}) | .[]' > $OUT/nba_pg.jsonl
```

Fields: outcome `min, pts, reb, ast, tpm`, `s` started tonight, `tot` game total; prior-window `pmin` mean minutes, `p36, r36, a36, ta36` per-36 rates (points, rebounds, assists, 3-point attempts), `mp, mr, ma, mt, mpra` means, `xp, xr, xa, xt, xpra` window maxima, `sr` share started, `n` earlier games played; `x` = CLA-058 context (`mar` final margin, `q3m` margin after three quarters, `ot`, `vnew` baseline minutes of teammates who played the previous game and sat tonight, `em` prior-margin proxy for the expected margin, `trest` rest days, `sd10` SD of the last 10 minutes).

Point-in-time guard: every window is `$a[0:$i]`, which excludes game `$i`. The fields `s`, `x.vnew`, `x.mar`, `x.q3m`, `x.ot` and `tot` are realized values for the scored game and are used only as conditions, never as role features.

### 1.2 `nhl_sg.jsonl` (9,996 rows)

Inputs: `$R/CLA-060_scripts/games.jsonl` and `sg.jsonl`. The season-to-date fields already in `sg.jsonl` (`gp, sppg, r1, r2, r3, atoi, asog, tier`) include the game being scored and are not used; prior features are rebuilt here. Window = previous 25 games (minimum 10).

```
cat $R/CLA-060_scripts/games.jsonl $R/CLA-060_scripts/sg.jsonl | jq -s -c '(map(select(has("h"))) | reduce .[] as $g ({}; .[($g.id|tostring)] = {ot: ((([$g.a.gl[].m] | add) > 60.5) or (([$g.h.gl[].m] | add) > 60.5)), tot: ($g.a.score + $g.h.score)})) as $G | map(select(has("tier"))) | group_by(.id) | map(sort_by(.date) | . as $a | range(10; length) as $i | $a[$i] as $c | ($a[0:$i] | .[-25:]) as $w | ($w | length) as $n | {gid: $c.gid, date: $c.date, team: $c.team, opp: $c.opp, hm: $c.hm, id: $c.id, n: $c.n, d: $c.d, g: $c.g, a: $c.a, p: $c.p, s: $c.s, m: $c.m, ppg: $c.ppg, tg: $c.tg, tga: $c.tga, np: $i, ptoi: (($w | map(.m) | add) / $n), pg: (($w | map(.g) | add) / $n), pa: (($w | map(.a) | add) / $n), pp: (($w | map(.p) | add) / $n), ps: (($w | map(.s) | add) / $n), pppg: ($w | map(.ppg) | add), x2: ($w | map(select(.p >= 2)) | length), ot: $G[($c.gid|tostring)].ot, tot: $G[($c.gid|tostring)].tot}) | .[]' > $OUT/nhl_sg.jsonl
```

Fields: outcome `g, a, p, s, m` (goals, assists, points, shots, ice time), `tg, tga` team goals for and against; prior-window `ptoi` mean ice time, `pg, pa, pp, ps` per-game goals, assists, points, shots, `pppg` power-play goals, `x2` count of 2+ point games; `ot` = either side's goalies logged more than 60.5 minutes; `tot` = final score sum (a shootout adds one goal).

### 1.3 `nfl_pg.jsonl` (29,573 rows)

Input: `$R/CLA-066_scripts/pg.jsonl` (weekly player stats 2020–2026; rows exist only for games with an attempt, target or carry). Window = previous 8 such games no more than one season back (minimum 6).

```
jq -s -c 'def mean: if length == 0 then null else (add / length) end; map(. + {t: (.s * 100 + .w)}) as $R | ($R | group_by(.g + "|" + .tm) | map({g: .[0].g, tm: .[0].tm, opp: .[0].opp, t: .[0].t, py: (map(.py) | add), ry: (map(.ry) | add), att: (map(.att) | add), car: (map(.car) | add)})) as $TG | ($TG | group_by(.opp) | map({key: .[0].opp, value: sort_by(.t)}) | from_entries) as $DH | ($TG | group_by(.tm) | map({key: .[0].tm, value: sort_by(.t)}) | from_entries) as $OH | (reduce $TG[] as $x ({}; ($DH[$x.opp] | map(select(.t < $x.t)) | .[-8:]) as $d | ($OH[$x.tm] | map(select(.t < $x.t)) | .[-8:]) as $o | .[$x.g + "|" + $x.tm] = {dn: ($d | length), dpy: ($d | map(.py) | mean), dry: ($d | map(.ry) | mean), oatt: ($o | map(.att) | mean), ocar: ($o | map(.car) | mean)})) as $F | $R | group_by(.pid) | map(sort_by(.t) | . as $a | range(6; length) as $i | $a[$i] as $c | ($a[0:$i] | .[-8:] | map(select(($c.s - .s) <= 1))) as $w | select(($w | length) >= 6) | ($F[$c.g + "|" + $c.tm]) as $f | {pid: $c.pid, nm: $c.nm, pos: $c.pos, s: $c.s, w: $c.w, st: $c.st, g: $c.g, tm: $c.tm, opp: $c.opp, py: $c.py, att: $c.att, ry: $c.ry, car: $c.car, recy: $c.recy, tgt: $c.tgt, rec: $c.rec, nw: ($w | length), matt: ($w | map(.att) | mean), mpy: ($w | map(.py) | mean), xpy: ($w | map(.py) | max), mcar: ($w | map(.car) | mean), mry: ($w | map(.ry) | mean), xry: ($w | map(.ry) | max), mtgt: ($w | map(.tgt) | mean), mrecy: ($w | map(.recy) | mean), xrecy: ($w | map(.recy) | max), dn: $f.dn, dpy: $f.dpy, dry: $f.dry, oatt: $f.oatt, ocar: $f.ocar}) | .[]' $R/CLA-066_scripts/pg.jsonl > $OUT/nfl_pg.jsonl
```

Fields: outcome `py, att, ry, car, recy, tgt, rec`; prior-window means `matt, mpy, mcar, mry, mtgt, mrecy` and maxima `xpy, xry, xrecy`; opponent context from its previous 8 games `dpy, dry` (passing and rushing yards allowed per game, `dn` games available); own team `oatt, ocar` (pass attempts and carries per game). Analysis uses `s >= 2021` and `st == "REG"`.

## 2. Shared functions

Date-clustered standard error of a hit rate (rows carry `y` in {0,1} and a cluster key `date`):

```
def stat: length as $N | ((map(.y) | add) / $N) as $p | (group_by(.date) | map((map(.y) | add) - length * $p)) as $d | ($d | length) as $C | {n: $N, hit: $p, se: ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $N)};
```

For priced legs the same form is applied to `hit - ask` per leg, clustered on slate date.

Date-clustered test of a two-group contrast (rows carry a miss flag `m`, a group flag `a` in {0,1} and `date`); used for the test tables in report sections 4.6 and 5.2:

```
def ctr: . as $rows | ($rows | map(select(.a == 1))) as $H | ($rows | map(select(.a == 0))) as $O | (($H | map(.m) | add) / ($H | length)) as $mh | (($O | map(.m) | add) / ($O | length)) as $mo | ($rows | group_by(.date) | map(map(if .a == 1 then (.m - $mh) / ($H | length) else (0 - (.m - $mo) / ($O | length)) end) | add)) as $ci | ($ci | length) as $C | (($ci | map(. * .) | add) * $C / ($C - 1) | sqrt) as $se | {diff: ($mh - $mo), se: $se, z: (($mh - $mo) / $se)};
```

The ten core NBA legs used in report sections 4.5 and 4.6 (`grp` tight or safe; `m` = miss; `head` = rung above the window maximum):

```
def legs: . as $r | [ (if $r.a36 <= 2.5 then ({st:"ast",k:4,v:$r.ast,x:$r.xa,grp:"tight"}, {st:"ast",k:6,v:$r.ast,x:$r.xa,grp:"safe"}) else empty end), (if ($r.pos == "G" and $r.r36 <= 4.5) then ({st:"reb",k:6,v:$r.reb,x:$r.xr,grp:"tight"},{st:"reb",k:8,v:$r.reb,x:$r.xr,grp:"safe"}) else empty end), (if $r.ta36 <= 0.5 then {st:"tpm",k:1,v:$r.tpm,x:$r.xt,grp:"safe"} elif $r.ta36 <= 2.5 then {st:"tpm",k:2,v:$r.tpm,x:$r.xt,grp:"tight"} else empty end), (if $r.mp <= 8 then ({st:"pts",k:15,v:$r.pts,x:$r.xp,grp:"tight"},{st:"pts",k:20,v:$r.pts,x:$r.xp,grp:"safe"}) elif $r.mp <= 14 then {st:"pts",k:25,v:$r.pts,x:$r.xp,grp:"safe"} else empty end), (if $r.mpra <= 14 then {st:"pra",k:25,v:($r.pts+$r.reb+$r.ast),x:$r.xpra,grp:"tight"} else empty end) ] | map(. + {m: (if .v >= .k then 1 else 0 end), head: (.k > .x)});
```

Class function for real NBA legs (report section 4.3; `$m` market, `$t` rung, `$r` the `nba_pg` row):

```
def cls($m; $t; $r): if $m == "player_assists" then (if $r.a36 <= 2.5 then (if $t >= 6 then "A" elif $t >= 4 then "B" else "C" end) elif $r.a36 <= 5 then (if $t >= 8 then "A" else "C" end) else "C" end) elif $m == "player_rebounds" then (if ($r.pos != "C" and $r.r36 <= 4.5) then (if $t >= 8 then "A" elif $t >= 6 then "B" else "C" end) elif ($r.pos == "G" and $r.r36 <= 7) then (if $t >= 8 then "A" else "C" end) elif ($r.pos == "F" and $r.r36 <= 7) then (if $t >= 12 then "A" elif $t >= 10 then "B" else "C" end) else "C" end) elif $m == "player_threes" then (if $r.ta36 <= 0.5 then "A" elif $r.ta36 <= 2.5 then (if $t >= 3 then "A" elif $t >= 2 then "B" else "C" end) elif $r.ta36 <= 5.5 then (if $t >= 5 then "A" elif $t >= 4 then "B" else "C" end) else "C" end) else (if $r.mp <= 8 then (if $t >= 20 then "A" elif $t >= 15 then "B" else "C" end) elif $r.mp <= 14 then (if $t >= 25 then "A" elif $t >= 20 then "B" else "C" end) elif $r.mp <= 20 then (if $t >= 30 then "A" else "C" end) else "C" end) end;
```

Join of real legs to roles: `gid` plus the player name lower-cased with non-letters removed (`ascii_downcase | gsub("[^a-z]"; "")`). NHL legs join on the tip date plus first initial and surname in the same normal form (the box score names skaters as `N. Robertson`).

## 3. Analysis passes

| Report section | Input | What the pass does |
|---|---|---|
| 2.4 scratch table | `CLA-058_scripts/pg2.jsonl` | Rows with `gap == 0` on the same team; share with `min == 0` and with `0 < min < 10` by `b10` tier |
| 4.1 | `nba_pg` with `pmin >= 15` | For each stat, role from the per-36 rate (or mean for points and PRA) and position; NO hit of each rung; repeated on rows where the rung exceeds the window maximum |
| 4.2 | `nba_pg`; `CLA-033_scripts/rows.jsonl` | Ten core legs before and from 2026-12-01. Two-season replication: rows with `n0 >= 8` and `muP + muR + muA >= 8`, roles from `muA`, `muR`, `muP`, grouped by season `s` (A = 2025-26, B = 2026-27) |
| 4.3 | `nba_pg` + `CLA-053_scripts/nba_panel_box.jsonl` (`side == "no"`) | Hit, mean ask and their difference by role, by rung (cells with 25+ legs), by class and ask band |
| 4.5 | `nba_pg` | Ten core legs by realized condition (`min - pmin`, promotion `s and sr <= 0.3`, `x.vnew`, `x.ot`, `x.mar`, `x.q3m`, `tot`) and by pregame condition (`head`, `pmin`, `x.trest`, `x.em`, `x.sd10`); bench (`sr <= 0.3`) against the rest in blowouts; the same minutes split on real legs by class |
| 4.6 | `nba_pg`; panel | Veto = rung at or below the window maximum, or promoted, or `x.vnew >= 20`; pass and fail sets on outcomes and on real legs by class |
| 3.4, 7.3 pairs | `nba_pg`; `nhl_sg` | All pairs of core legs within a game, excluding the same player and stat; observed both-miss count against the sum of products of leg-type miss rates, by same player, teammates, opponents. NHL: NO 2+ points legs on the four depth roles |
| 4.7 | `nba_pg` + panel (`side == "no"`, rebounds and points); `research/live_snipe/preplacement_gate.py` read only | Rule 3 pass = `thr >= 16` (rebounds) or `thr >= 35` (points), and `ask >= 0.92`, and `cp >= 0.92`; hit, ask and difference by pass or block and class; the same by rung alone and by `mp > 20`; base rates of NO 35+, 40+, 45+ by `mp` tier and NO 16+ by `r36` tier on `pmin >= 15`; latest `nba_pg` row for the two legs named in the BP-87 comment |
| 5.1, 5.2 | `nhl_sg` | Role from `d`, `pp`, `ptoi`; NO hit by rung; conditions on `tg`, `tot`, `ot`, `m - ptoi`, `tg - tga`, `pppg`, `x2`; halves split at 2026-12-01; home and away |
| 5.3 | `nhl_sg` + `CLA-060_scripts/ft_legs.jsonl` + `ft_results.jsonl` | `sd == "no"` legs with a result and a last pre-tip ask above zero; hit, ask and difference by role and rung |
| 6.1 | `nfl_pg` | Role from `mtgt`, `mcar`, `mpy` (QB: `matt >= 22` and `att >= 10`); NO hit by rung with week-clustered errors; by season |
| 6.2, 6.3 | `nfl_pg` | Seven role legs; spike = `tgt >= mtgt + 4`, `car >= mcar + 8`, `att >= matt + 8`; splits on `dpy`, `dry` (with `dn >= 6`), `oatt`, week 15+; rung above or at-or-below the window maximum |
| 7.1 | `research/discovery/gb145_rfq_experiments/rfq_analysis.json` | Read directly: `marginal_mult_ratio` and `credit_vs_naive` per variant |
| 7.2 | none | `jq -n` arithmetic: multiplier `1.31 * credit / ask`, break-even `ask / credit`, powers of the per-leg probability |
| 9.2 | `nba_pg`, `nhl_sg` | Latest row per named player |

## 4. Pitfalls met

- `sg.jsonl` season fields include the scored game; do not use them as role features (see 1.2).
- Inside `jq`, `("a","b")[] as $x` fails; write `("a","b") as $x`.
- `rfq_analysis.json` is pretty-printed over many lines, so `cut -c` prints the whole file.
- The 2025-26 `data/nba_factors/summary_slim/*.json` files have no box score (keys: attendance, broadcasts, competitors, date, id, injuries, officials, plays, venue), so minutes, position and 3-point attempts are not available for that season without rebuilding them from substitutions.
- `examples.txt` quotes were captured at 5:00 PM PT on Dec 26 with early games in progress; some are in-game prices.
