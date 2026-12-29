# CLA-139 reproduction notes

Run from the repo root. Read-only on `data/` and on other reports' extracts; writes only into this folder. No SQLite, parquet or network source was opened. `python3` and DuckDB are refused in the worker session, so every executed program is an inline single-line `jq` call. `cla139_reb_context_twin.py` was written but **not executed**; run `--selftest` first.

`R=research/claude_architect/reports`, `OUT=$R/CLA-139_scripts` (type the paths out; shell variables are refused in the runner).

## Files

| File | Rows | Content |
|---|---:|---|
| `rc139.jsonl` | 6,713 | One row per (game, player with at least one rebound): `g` (ESPN event id), `dt` (header UTC time), `id` (ESPN athlete id), `c` (context counts) |
| `f139.jsonl` | 3,965 | `CLA-109_scripts/f109.jsonl` rows (subset of fields) plus `day` (UTC day of the game), `tw` (as-of sums over earlier UTC days: `gms, n, O, D, cl, cd, df, d3, os, n10, cl10, nA, clA`) and `pm` (as-of position means `csh, orsh, cdsh`) |
| `wf139.jsonl` | 8 + 15,552 | Weight rows (`wrow: 1`, `rg`, `fold`, `ntr`, `nte`, `w0..w5`) then out-of-fold rung rows: `rg` (`up` ceilings / `fl` floors), `g, id, nm, pos, sd, b` (date block 0-4), `k` (rung), `mu0, m, pmin, sr, n, cz, oz, dz, raw, v` (rebounds), `min, y, z, p0..p5` |
| `legs139.jsonl` | 2,919 | Real Kalshi rebounds legs from `CLA-053_scripts/nba_panel_box.jsonl` joined on game id + name key: `tk, sd, g, id, nm, pos, side, k, ask, bid, cp, mp, hit, pm, inj, mu0, pmin, sr, reb, min, n, csh, cz, oz, dz, cshs` |
| `opp139.jsonl` | 3,965 | One row per panel row: `g, id, sd, t, opp, on` (opponent's earlier games), `oO` (opponent offensive rebounds per game), `oORB` (opponent offensive-rebound rate), `mDRB` (own team defensive-rebound rate), `lORB` (league rate on earlier dates) |
| `cla139_reb_context_twin.py` | - | Prototype classifier, as-of accumulators, flags, shadow row. Not executed |

Context keys in `c`: first letter `d` / `o` (defensive / offensive rebound), second letter the miss context: `3` three-point miss, `j` two-point miss from 10+ feet, `p` two-point miss inside 10 feet or a layup / dunk / tip / hook with no distance, `b` blocked shot, `f` free throw, `u` no miss found. `os` counts offensive rebounds of the player's own miss (also counted in its `o*` cell).

All `p*` values in `wf139.jsonl` are P(rebounds >= rung). Arms: `p0` base; `p1` + `cz`; `p2` + `cz`, `cz*z`; `p3` + `oz`; `p4` + `dz`; `p5` + `oz`, `dz`.

Frozen cuts (terciles over panel rows dated before 2026-12-03 with 15+ baseline minutes): `cz` -0.231 / 0.156; `oz` top 0.164; `dz` top 0.190; `oORB` 0.256 / 0.2936 (all panel rows before Dec 3).

## 1. Context extraction (`rc139.jsonl`)

```
cat data/raw/nba_v2/summary/*.json | jq -c '. as $s | ($s.header.id) as $g | ($s.header.competitions[0].date) as $dt | ($s.plays // []) as $p | (reduce range(0; ($p | length)) as $i ({m: null, out: {}}; $p[$i] as $e | ($e.type.text // "") as $tt | if ($e.shootingPlay == true and $e.scoringPlay != true) then .m = {ft: ($tt | test("Free Throw")), p3: ($e.pointsAttempted == 3), blk: (($e.text // "") | test("blocks")), d: ((($e.text // "") | capture("(?<d>[0-9]+)-foot") | .d | tonumber)? // null), rim: ($tt | test("Layup|Dunk|Tip|Hook|Finger Roll|Putback|Alley")), sh: ($e.participants[0].athlete.id // null)} elif (($tt | test("Rebound")) and ((($e.participants // []) | length) > 0)) then ($e.participants[0].athlete.id) as $id | .m as $m | (if ($tt | test("Defensive")) then "d" else "o" end) as $side | (if $m == null then "u" elif $m.ft then "f" elif $m.blk then "b" elif $m.p3 then "3" elif ($m.d != null and $m.d >= 10) then "j" elif ($m.d != null) then "p" elif $m.rim then "p" else "j" end) as $ctx | .out[$id][$side + $ctx] += 1 | (if ($side == "o" and $m != null and $m.sh == $id) then .out[$id].os += 1 else . end) | .m = null else . end) | .out) as $o | $o | to_entries[] | {g: $g, dt: $dt, id: .key, c: .value}' > $OUT/rc139.jsonl
```

Check run: joined to `CLA-067_scripts/pg.jsonl` (7,578 player-games), twin rebounds sum to 29,952 against 29,951 in the box; defensive counts match on 99.55% of player-games and offensive counts on 99.67%.

## 2. Feature table (`f139.jsonl`)

```
cat $OUT/rc139.jsonl $R/CLA-067_scripts/pg.jsonl $R/CLA-109_scripts/f109.jsonl | jq -s -c '(map(select(has("players"))) | reduce (.[] | .players[]) as $p ({}; .[$p.id] = $p.pos)) as $POS | (map(select(has("c"))) | map(.c as $c | {g, id, day: (.dt | .[0:10]), pos: ($POS[.id] // "F"), O: (($c.o3 // 0) + ($c.oj // 0) + ($c.op // 0) + ($c.ob // 0) + ($c.of // 0) + ($c.ou // 0)), D: (($c.d3 // 0) + ($c.dj // 0) + ($c.dp // 0) + ($c.db // 0) + ($c.df // 0) + ($c.du // 0)), cd: (($c.dp // 0) + ($c.db // 0)), df: ($c.df // 0), d3: ($c.d3 // 0), os: ($c.os // 0)} | . + {n: (.O + .D), cl: (.O + .cd)})) as $RC | ($RC | reduce .[] as $r ({}; .[$r.g] = $r.day)) as $GD | ($RC | group_by(.day) | reduce .[] as $grp ({acc: {}, m: {}}; .m[$grp[0].day] = .acc | reduce $grp[] as $r (.; .acc[$r.pos].n += $r.n | .acc[$r.pos].cl += $r.cl | .acc[$r.pos].O += $r.O | .acc[$r.pos].cd += $r.cd | .acc[$r.pos].D += $r.D)) | .m) as $PM | ($RC | group_by(.id) | reduce .[] as $grp ({}; .[$grp[0].id] = ($grp | sort_by(.day)))) as $BY | .[] | select(has("wr")) | . as $r | ($GD[$r.g] // ($r.dt | .[0:10])) as $day | (($BY[$r.id] // []) | map(select(.day < $day))) as $h | ($PM[$day][$r.pos]) as $pm | {g, sd, id, nm, t, opp, pos, s, min, reb, pmin, wr, wm, sr, tsp, tot, frb: (.v.frb // 0), day: $day, tw: {gms: ($h | length), n: ($h | map(.n) | add // 0), O: ($h | map(.O) | add // 0), D: ($h | map(.D) | add // 0), cl: ($h | map(.cl) | add // 0), cd: ($h | map(.cd) | add // 0), df: ($h | map(.df) | add // 0), d3: ($h | map(.d3) | add // 0), os: ($h | map(.os) | add // 0), n10: ($h[-10:] | map(.n) | add // 0), cl10: ($h[-10:] | map(.cl) | add // 0), nA: ($h[0:(($h | length) / 2 | floor)] | map(.n) | add // 0), clA: ($h[0:(($h | length) / 2 | floor)] | map(.cl) | add // 0)}, pm: (if $pm == null then null else {csh: ($pm.cl / $pm.n), orsh: ($pm.O / $pm.n), cdsh: ($pm.cd / $pm.D)} end)}' > $OUT/f139.jsonl
```

As-of rule: a row uses only games on earlier UTC days (`day < $day`), for the player sums and for the position means.

Derived features (used everywhere):

```
cz = (((.tw.cl + 40 * .pm.csh) / (.tw.n + 40)) - .pm.csh) * 10
oz = (((.tw.O  + 40 * .pm.orsh) / (.tw.n + 40)) - .pm.orsh) * 10
dz = (((.tw.cd + 30 * .pm.cdsh) / (.tw.D + 30)) - .pm.cdsh) * 10
```

## 3. Walk-forward ladders (`wf139.jsonl`)

`sig`, `mean`, `dot`, `solve`, `fit($rows; $K; $lam)` are copied unchanged from `CLA-082_scripts/README.md` section 2 (seven Newton steps, ridge on every weight except the intercept). Body after those definitions, input `$OUT/f139.jsonl` with `jq -s -c`:

```
def shp($k; $m; $c): (($k - 0.5 - $m) / (($m + 1) | sqrt)) as $z | [1, $z, ($z * $z), ((($m + 1) | log) - $c)]; map(select(.pmin >= 5 and .tw.n >= 1)) | (map(.sd) | unique) as $dates | ($dates | length) as $nd | (reduce range(0; $nd) as $i ({}; .[$dates[$i]] = (($i * 5 / $nd) | floor))) as $blk | [.[] | . as $r | ($r.wm | add) as $M | ($r.wr | mean) as $mu0 | (($r.wr | add) / $M * 36) as $r36 | ($r.wm[-3:] | mean) as $l3 | ([$l3, $r.pmin] | max) as $mhi | ([$l3, $r.pmin] | min) as $mlo | ((($r.tw.cl + 40 * $r.pm.csh) / ($r.tw.n + 40) - $r.pm.csh) * 10) as $cz | ((($r.tw.O + 40 * $r.pm.orsh) / ($r.tw.n + 40) - $r.pm.orsh) * 10) as $oz | ((($r.tw.cd + 30 * $r.pm.cdsh) / ($r.tw.D + 30) - $r.pm.cdsh) * 10) as $dz | (if $r.pos == "C" then 1 else 0 end) as $bp | ("up", "fl") as $RG | (if $RG == "up" then ($r36 * $mhi / 36) else ($r36 * $mlo / 36) end) as $m | (if $RG == "up" then (4, 6, 8, 10, 12, 14, 16) else (2, 4, 6, 8, 10) end) as $k | select(if $RG == "up" then ($k >= $mu0 + 2 and $k <= $mu0 + 9) else ($k <= $mu0 - 1) end) | shp($k; $m; 1.8) as $x | {rg: $RG, g: $r.g, id: $r.id, nm: $r.nm, pos: $r.pos, sd: $r.sd, b: $blk[$r.sd], k: $k, mu0: $mu0, m: $m, pmin: $r.pmin, sr: $r.sr, n: $r.tw.n, cz: $cz, oz: $oz, dz: $dz, raw: ($r.tw.cl / $r.tw.n), v: $r.reb, min: $r.min, y: (if $r.reb >= $k then 1 else 0 end), xb: ($x + [$bp]), z: $x[1]}] as $legs | ("up", "fl") as $RG | range(1; 5) as $F | ($legs | map(select(.rg == $RG and .b < $F))) as $tr | ($legs | map(select(.rg == $RG and .b == $F))) as $te | fit($tr | map({x: .xb, y}); 5; 0.5) as $w0 | fit($tr | map({x: (.xb + [.cz]), y}); 6; 0.5) as $w1 | fit($tr | map({x: (.xb + [.cz, (.cz * .z)]), y}); 7; 0.5) as $w2 | fit($tr | map({x: (.xb + [.oz]), y}); 6; 0.5) as $w3 | fit($tr | map({x: (.xb + [.dz]), y}); 6; 0.5) as $w4 | fit($tr | map({x: (.xb + [.oz, .dz]), y}); 7; 0.5) as $w5 | ({wrow: 1, rg: $RG, fold: $F, ntr: ($tr | length), nte: ($te | length), w0: $w0, w1: $w1, w2: $w2, w3: $w3, w4: $w4, w5: $w5}), ($te[] | . as $l | del(.xb) + {p0: (dot($w0; $l.xb) | sig), p1: (dot($w1; ($l.xb + [$l.cz])) | sig), p2: (dot($w2; ($l.xb + [$l.cz, ($l.cz * $l.z)])) | sig), p3: (dot($w3; ($l.xb + [$l.oz])) | sig), p4: (dot($w4; ($l.xb + [$l.dz])) | sig), p5: (dot($w5; ($l.xb + [$l.oz, $l.dz])) | sig)})
```

Ran as a background command in under three minutes (48 fits).

## 4. Real-leg join (`legs139.jsonl`)

`cat $OUT/f139.jsonl $R/CLA-053_scripts/nba_panel_box.jsonl | jq -s -c`, key `gid | name key`, legs filtered to `market == "player_rebounds"`, `j == "ok"`, `ask != null`. The name key `nk` is the function in `CLA-109_scripts/README.md` section 4. 2,919 of 3,744 legs join; tickers are unique.

## 5. Opponent table (`opp139.jsonl`)

```
cat $OUT/rc139.jsonl $R/CLA-067_scripts/pg.jsonl $OUT/f139.jsonl | jq -s -c '(map(select(has("players")))) as $G | ($G | reduce (.[] | . as $g | .players[] | {k: ($g.id + "|" + .id), t}) as $p ({}; .[$p.k] = $p.t)) as $T | ($G | reduce .[] as $g ({}; .[$g.id] = $g.date)) as $GD | (map(select(has("c"))) | map(.c as $c | {g, t: $T[.g + "|" + .id], O: (($c.o3 // 0) + ($c.oj // 0) + ($c.op // 0) + ($c.ob // 0) + ($c.of // 0)), D: (($c.d3 // 0) + ($c.dj // 0) + ($c.dp // 0) + ($c.db // 0) + ($c.df // 0))}) | map(select(.t != null)) | group_by(.g + "|" + .t) | map({g: .[0].g, t: .[0].t, d: $GD[.[0].g], O: (map(.O) | add), D: (map(.D) | add)})) as $TG0 | ($TG0 | group_by(.g) | map(select(length == 2) | (.[0] + {xD: .[1].D, xO: .[1].O}), (.[1] + {xD: .[0].D, xO: .[0].O}))) as $TG | ($TG | group_by(.t) | map(sort_by(.d) | . as $a | range(0; length) as $i | {key: ($a[$i].g + "|" + $a[$i].t), value: (if $i < 5 then null else ($a[0:$i] | {n: length, O: (map(.O) | add), xD: (map(.xD) | add), D: (map(.D) | add), xO: (map(.xO) | add)}) end)}) | from_entries) as $AS | ($TG | group_by(.d) | reduce .[] as $grp ({O: 0, xD: 0, m: {}}; .m[$grp[0].d] = (if (.O + .xD) == 0 then null else (.O / (.O + .xD)) end) | .O += ($grp | map(.O) | add) | .xD += ($grp | map(.xD) | add)) | .m) as $LG | .[] | select(has("tw")) | . as $r | $AS[$r.g + "|" + $r.opp] as $o | $AS[$r.g + "|" + $r.t] as $me | select($o != null) | {g, id, sd, t, opp, on: $o.n, oO: ($o.O / $o.n), oORB: ($o.O / ($o.O + $o.xD)), mDRB: (if $me == null then null else ($me.D / ($me.D + $me.xO)) end), lORB: $LG[$GD[$r.g]]}' > $OUT/opp139.jsonl
```

Team abbreviations in `t` / `opp` are ESPN's (`GS`, `NY`, `SA`, `UTAH`). The as-of window is each team's earlier games by slate date, minimum five.

## 6. Scoring helpers

Date-clustered mean and standard error:

```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.sd) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | [$m, ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];
```

Clustered difference of means between flagged and unflagged rows (`kf` is the cluster key: `.sd` date, `.id` player, `.g + "|" + .o.t` team-game, `.o.opp` opponent):

```
def dcsk(f; fl; kf): (map(select(fl)) | length) as $n1 | (map(select(fl | not)) | length) as $n0 | ((map(select(fl)) | map(f) | add) / $n1) as $m1 | ((map(select(fl | not)) | map(f) | add) / $n0) as $m0 | (group_by(kf) | map(map(if fl then ((f) - $m1) / $n1 else (0 - ((f) - $m0) / $n0) end) | add)) as $d | ($d | length) as $C | {n1: $n1, n0: $n0, m1: $m1, m0: $m0, diff: ($m1 - $m0), se: (($d | map(. * .) | add) * $C / ($C - 1) | sqrt), C: $C};
```

Logistic with an offset and a date-cluster sandwich (rows need `.x` feature array with a leading 1, `.off`, `.y`, `.sd`; uses `sig`, `dot`, `solve`):

```
def ofit: (.[0].x | length) as $K | . as $R | (reduce range(0; 8) as $it ([range(0; $K) | 0]; . as $w | ($R | reduce .[] as $r ({g: [range(0; $K) | 0], H: [range(0; $K) | [range(0; $K) | 0]]}; (($r.off + dot($w; $r.x)) | sig) as $p | .g as $g | .H as $H | {g: [range(0; $K) as $j | $g[$j] + ($r.y - $p) * $r.x[$j]], H: [range(0; $K) as $a | [range(0; $K) as $b | $H[$a][$b] + $p * (1 - $p) * $r.x[$a] * $r.x[$b]]]})) as $s | solve($s.H; $s.g) as $d | [range(0; $K) as $j | $w[$j] + $d[$j]])) as $w | ($R | reduce .[] as $r ([range(0; $K) | [range(0; $K) | 0]]; (($r.off + dot($w; $r.x)) | sig) as $p | . as $H | [range(0; $K) as $a | [range(0; $K) as $b | $H[$a][$b] + $p * (1 - $p) * $r.x[$a] * $r.x[$b]]])) as $H | ($R | group_by(.sd) | map(. as $grp | [range(0; $K) as $j | ($grp | map(((.off + dot($w; .x)) | sig) as $p | (.y - $p) * .x[$j]) | add)])) as $S | ($S | length) as $C | ([range(0; $K) as $j | solve($H; [range(0; $K) as $i | if $i == $j then 1 else 0 end])]) as $Hi | ([range(0; $K) as $j | (($S | map(dot($Hi[$j]; .)) | map(. * .) | add) * $C / ($C - 1) | sqrt)]) as $se | {n: ($R | length), w: $w, se: $se};
```

Expanding refits: for each date index 6..14 of the 15 leg dates, fit on legs with `.sd` before that date, score that date, and compare `(p - y)^2` with `(ask - y)^2` through `cs`. The binary opponent rule shifts flagged YES legs by `logit((hits + 2) / (n + 4)) - logit(mean ask)` computed on earlier flagged legs (zero until 20 earlier flagged legs exist).

## 7. Passes and their filters

| Report section | Input | Filter / grouping |
|---|---|---|
| 2.3 reliability | `rc139.jsonl` | per player, games sorted by time, odd vs even index; 40+ rebounds and 25+ defensive rebounds in each half |
| 4.1-4.4 | `wf139.jsonl` | `rg`, `p0 <= 0.1` (NO 90%+), `p0 >= 0.9` (YES 90%+), stars `pmin >= 28 and sr >= 0.8`; flags `cz >= 0.156`, `oz >= 0.164`, `dz >= 0.19` |
| 4.5 | `f139.jsonl` | `pmin >= 15`; residual `(reb - r36 * pmin / 36) / sqrt(mu + 1)` |
| 5.1-5.5 | `legs139.jsonl` | `d = hit - ask`; halves split at the ninth date (2026-12-12); narrow = `ask - bid < 0.05` |
| 5.6 PROT | `CLA-102_scripts/prot_yes_joined.jsonl` | `st == "reb"`, joined on slate date + first initial and surname key |
| 5.6 tail totals | `rc139`, `pg.jsonl`, `CLA-085_scripts/nba_wf_legs.jsonl` | team as-of sums (five earlier games), game feature = pooled share of both teams; terciles in sample; cluster on game id |
| 6 | `opp139.jsonl` joined on `g | id` | flag `oORB >= 0.2936`; box residual `reb - r36 * min / 36` |
| 6.5 holdout | `rc139`, `pg.jsonl`, `legs139.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl` | opponent taken from the panel `teams` field (`away@home`, minus the leg's `team`, after mapping UTA, GSW, NOP, NYK, SAS, WAS, PHO to ESPN codes); opponent rate from that team's on-disk games dated before the leg date (five or more); holdout = legs whose ticker is not in `legs139.jsonl`. All 3,744 rebounds legs match this way |

## Traps met

- A cut typed by hand at fewer decimals than the computed tercile moved 5 legs (0.294 vs 0.2936). Keep four decimals.
- `jq` definitions placed after `as $var |` bindings work (`... as $v | def q: ...; rest`).
- The background fit finished in under three minutes; light scoring passes ran beside it without stalling.
- ESPN position labels put several wings under `G`; position-centred features inherit that.
