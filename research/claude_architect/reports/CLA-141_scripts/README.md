# CLA-141 scripts — wide-open 3PA twin (NBA-04)

Built 2026-12-26 by Claude Architect Worker 5. Read-only on `data/`. Everything here was produced with inline, single-line `jq` (Python and DuckDB are refused in the parallel runner). `jq -f` is also refused, so each program below must be pasted inline between single quotes. None contains an apostrophe.

Report: `../cla-141_walk_forward_validation_wide_open_3pa_frequency_6_ft.md`.

## Files

| File | Rows | What it is |
|---|---|---|
| `sh.jsonl` | 344 | One row per 2026-27 game: `{id, sh: [[shooter_id, team_id, made, type_text, x, y, trans, kick, assisted, period, clock_s, feet], ...]}` for every three-point attempt (heaves included; filter on `type_text`) |
| `sh_2526.jsonl` | 1,237 | 2025-26: `{id, date, teams, ap (athlete ids seen in any play), sh: [[shooter_id, team_id, made, type_text, trans, kick], ...]}` |
| `pgx.jsonl` | 8,266 | `k:"p"` player-game rows (box line + `t3,m3,s3,s3m,o3,o3m,pu3,c3,tr3,k3`) and `k:"t"` team-game rows (`f` = own counts, `a` = allowed) |
| `f141.jsonl` | 2,927 | CLA-067 eligible player-games with as-of features `wosh,wost,push,wo36,o36,t36,fg3,das,dat,dao,dash,fos,fot`, baseline means `mu3,mup`, outcomes `y3,yp`, projected minutes `pm` |
| `f2526.jsonl` | 18,873 | 2025-26 as-of rows: `mu3,t3pg,s3pg,wosh,y3,dg,das,dat,dash` |
| `legs141.jsonl` | 6,890 | Real Kalshi threes (`mk:"3"`) and points (`mk:"p"`) legs with `ask,bid,cp,mp,hit,dt`, join counts `jn` (player prior games) and `on` (opponent prior games), and the as-of features |
| `wf_legs.jsonl` | 5,197 | Test A out-of-sample rows: `y` (YES outcome), `py` (mid, YES side), `p0` (recalibrated mid), `q[0..10]` (one arm per feature), `z[0..10]`, fold weights `w`, `dd` |
| `fold_tpm.json`, `fold_pts.json` | 6 folds | Test B: per fold `w0` (no volume), `w1` (with volume), `dd` (feature weights, both arms), `te` rows `{date,k,y,p0,p1,q0[],q1[],z[]}` |
| `fold_2526.json` | 6 folds | Test C: `w1`, `dd`, `te` rows `{date,k,y,p1,q1[],z[]}` |
| `res_box_tpm.json` | 1 | Test B aggregate by region |
| `res_box_pts.json` | 1 | Test B aggregate for points with guarded regions (floor ≥ 0.80 / 0.75, ceiling ≤ 0.20 / 0.15, mid); the first attempt with 0.90 regions divided by zero |
| `dab141.jsonl` | 235 | Dabble NBA threes/points legs with as-of features |
| `tot141.jsonl` | 341 | Game-level `gwo,g3,gsh` with `ou,sp,total,tres,mres`, prior-game counts `hn,an` |
| `cla141_wide_open_twin_shadow.py` | — | Prototype of the shadow writer. **Never executed.** Run `--selftest` first |

Feature order in `wf_legs.jsonl`, `fold_tpm.json`, `fold_pts.json` arrays:
`["wosh","wost","wo36","o36","push","das","dash","dao","dat","xwo","t36"]` (index 0–10).
Feature order in `fold_2526.json`: `["wosh","s3pg","das","dash","dat","xwo","t3pg"]` (index 0–6).

## Traps found while building

- ESPN `coordinate.y` runs from −5 to 88 with the baseline near 0. A corner test of `y >= 0 and y <= 10` silently drops attempts with negative y. Use `y <= 10`, or the play text distance (`<= 23` feet).
- ESPN's shot labels drift between seasons: set-jumper share of 3PA is 73.0% in 2025-26 and 65.4% in 2026-27 because "Running Jump Shot" style labels grew from 2.5% to 7.3%. Do not carry a fixed `wosh` threshold across seasons.
- The 2025-26 slim files have no box score. "Played" is taken as "appears in any play"; team is inferred from the player's own shots (this game, else his last earlier game with a shot).
- A Poisson-shape points ladder recalibrated on the logit has a slope near 0.5 and never reaches 90%; region filters at 0.90 return nothing and a bare mean then divides by zero.
- A tercile contrast with an empty tercile (for example low `t36` among 85%+ floors) divides by zero; guard it.
- `preplacement_gate.py:159` (`NBA3PT_NO_VETO_PRICE = 0.80`, BP-59) refuses every KXNBA3PT NO leg at 80c+, so a threes NO-ceiling veto has nothing to act on.

## Programs

Shared definitions used below (paste at the start of a program when needed):

```
def sm(f): map(f) | add // 0;
def sig: 1 / (1 + ((0 - .) | exp));
def lgt: (. / (1 - .)) | log;
def pge($mu; $k): 1 - (reduce range(0; $k) as $j ({s: 0, t: ((0 - $mu) | exp)}; .s += .t | .t = (.t * $mu / ($j + 1))) | .s);
def solve($A; $b): ($b | length) as $n | reduce range(0; $n) as $i ({A: $A, b: $b}; .A[$i][$i] as $piv | .A[$i] |= map(. / $piv) | .b[$i] = (.b[$i] / $piv) | reduce (range(0; $n) | select(. != $i)) as $r (.; .A[$r][$i] as $f | .A[$i] as $ri | .b[$i] as $bi | .A[$r] |= ([., $ri] | transpose | map(.[0] - $f * .[1])) | .b[$r] = (.b[$r] - $f * $bi))) | .b;
def fit3: . as $R | reduce range(0; 7) as $it ([0, 1, 0]; . as $w | ($R | reduce .[] as $r ({g: [0, 0, 0], H: [[0.000001, 0, 0], [0, 0.000001, 0], [0, 0, 0.000001]]}; [1, $r.x, $r.zt] as $x | (($w[0] + $w[1] * $r.x + $w[2] * $r.zt) | sig) as $p | ($p * (1 - $p)) as $v | .g = [.g[0] + ($r.y - $p), .g[1] + ($r.y - $p) * $r.x, .g[2] + ($r.y - $p) * $r.zt] | .H = [range(0; 3) as $a | [range(0; 3) as $c | .H[$a][$c] + $v * $x[$a] * $x[$c]]])) as $gh | solve($gh.H; $gh.g) as $d | [$w[0] + $d[0], $w[1] + $d[1], $w[2] + $d[2]]);
def fit1($j; ok): . as $R | reduce range(0; 7) as $it (0; . as $d | ($R | reduce .[] as $r ({g: 0, h: 0.000001}; $r.z[$j] as $zz | (($r | ok) + $d * $zz | sig) as $p | .g += ($r.y - $p) * $zz | .h += $p * (1 - $p) * $zz * $zz)) as $gh | $d + $gh.g / $gh.h);
def cl: length as $N | (sm(.d) / $N) as $m | (group_by(.date) | map(sm(.d) - length * $m)) as $D | ($D | length) as $G | {d: $m, se: ((($D | map(. * .) | add) * $G / ($G - 1) | sqrt) / $N)};
```

`fit3` is a 3-weight logistic (intercept, logit of the baseline, one control) by Newton steps; setting `zt = 0` gives the 2-weight fit. `fit1` fits one extra weight as an offset on a stored linear predictor. `cl` returns a mean per-leg difference and its date-clustered standard error (use `.dt` instead of `.date` on real-leg rows).

### P1. Shot extract, 2026-27 (`sh.jsonl`)

```
cat data/raw/nba_v2/summary/*.json | jq -c 'def cs: (.clock.displayValue // "0") | if test(":") then (split(":") | (.[0] | tonumber) * 60 + (.[1] | tonumber)) else (tonumber? // 0) end; (.plays // []) as $P | {id: .header.id, sh: [range(0; $P | length) as $i | $P[$i] | select(.shootingPlay == true and .pointsAttempted == 3 and (.participants[0].athlete.id != null)) | . as $s | (if $i > 0 then $P[$i - 1] else null end) as $q | ($s | cs) as $t | (if $q != null and ($q.period.number == $s.period.number) then (($q | cs) - $t) else 99 end) as $dt | ($q.type.text // "") as $qt | [$s.participants[0].athlete.id, $s.team.id, (if $s.scoringPlay then 1 else 0 end), ($s.type.text // ""), ($s.coordinate.x // -1), ($s.coordinate.y // -1), (if ($qt | test("Defensive Rebound")) and $q.team.id == $s.team.id and $dt <= 7 then 1 elif ($qt | test("Turnover")) and $q.team.id != $s.team.id and $dt <= 7 then 1 else 0 end), (if ($qt | test("Offensive Rebound")) and $q.team.id == $s.team.id and $dt <= 5 then 1 else 0 end), (if (($s.text // "") | test("assists\\)")) then 1 else 0 end), $s.period.number, $t, ((($s.text // "") | capture("(?<f>[0-9]+)-foot")? | .f | tonumber) // 0)]]}' > sh.jsonl
```

### P2. Player-game and team-game rows (`pgx.jsonl`)

```
cat ../CLA-067_scripts/pg.jsonl sh.jsonl | jq -n -c 'def agg: {t3: length, m3: (map(.m) | add // 0), s3: (map(select(.set)) | length), s3m: (map(select(.set) | .m) | add // 0), o3: (map(select(.set and (.c or .tr or .k))) | length), o3m: (map(select(.set and (.c or .tr or .k)) | .m) | add // 0), pu3: (map(select(.pu)) | length), c3: (map(select(.set and .c)) | length), tr3: (map(select(.set and .tr)) | length), k3: (map(select(.set and .k)) | length)}; reduce inputs as $r ({}; if $r.sh then .[$r.id].sh = $r.sh else .[$r.id].g = $r end) | to_entries[] | .value | select(.g != null and .sh != null) | .g as $g | [.sh[] | select(.[3] | test("Heave|No Shot") | not) | {id: .[0], tm: .[1], m: .[2], set: (.[3] == "Jump Shot" or .[3] == "Jump Shot Bank"), pu: (.[3] | test("Pullup|Step Back")), c: (.[5] <= 10), tr: (.[6] == 1), k: (.[7] == 1)}] as $S | ($S | group_by(.id) | map({key: .[0].id, value: agg}) | from_entries) as $PS | ($S | group_by(.tm) | map({key: .[0].tm, value: agg}) | from_entries) as $TS | {t3:0,m3:0,s3:0,s3m:0,o3:0,o3m:0,pu3:0,c3:0,tr3:0,k3:0} as $Z | ($g.teams[0]) as $t0 | ($g.teams[1]) as $t1 | (($g.players[] | select(.min > 0) | . as $p | {k: "p", gid: $g.id, date: $g.date, id: .id, n: .n, t: .t, o: (if $t0.a == $p.t then $t1.a else $t0.a end), min: .min, pts: .pts, tpm: .tpm, tpa: .tpa, fga: .fga, st: .s} + ($PS[$p.id] // $Z)), ($t0, $t1 | . as $t | (if $t0.a == $t.a then $t1 else $t0 end) as $o | {k: "t", gid: $g.id, date: $g.date, t: $t.a, o: $o.a, ha: $t.ha, pts: $t.s, opts: $o.s, f: ($TS[$t.tid] // $Z), a: ($TS[$o.tid] // $Z)}))' > pgx.jsonl
```

### P3. As-of feature functions (used for `f141.jsonl`, `legs141.jsonl`, `dab141.jsonl`)

`pf` runs on a player's prior-game rows with league sums `$L = {min,t3,s3,o3,pu3,m3}`; `tf` runs on a team's prior team-game rows with league sums `$T = {g,as3,at3,ao3}`. Both sets of league sums are taken over rows with `date < slate date`.

```
def pf($L): ($L.s3 / $L.t3) as $lsh | ($L.o3 / $L.t3) as $lst | ($L.pu3 / $L.t3) as $lpu | ($L.s3 / $L.min) as $ls | ($L.o3 / $L.min) as $lo | ($L.t3 / $L.min) as $lt | sm(.min) as $m | sm(.t3) as $t | sm(.s3) as $s | sm(.o3) as $o | sm(.pu3) as $pu | {hg: length, pmin: $m, pt3: $t, wosh: (($s + 10 * $lsh) / ($t + 10)), wost: (($o + 10 * $lst) / ($t + 10)), push: (($pu + 10 * $lpu) / ($t + 10)), wo36: (36 * ($s + 100 * $ls) / ($m + 100)), o36: (36 * ($o + 100 * $lo) / ($m + 100)), t36: (36 * ($t + 100 * $lt) / ($m + 100)), fg3: ((sm(.m3) + 30 * ($L.m3 / $L.t3)) / ($t + 30))};
def tf($T): ($T.as3 / $T.g) as $ls | ($T.at3 / $T.g) as $lt | ($T.ao3 / $T.g) as $lo | ($T.as3 / $T.at3) as $lsh | length as $n | {dg: $n, das: ((sm(.a.s3) + 5 * $ls) / ($n + 5) / $ls - 1), dat: ((sm(.a.t3) + 5 * $lt) / ($n + 5) / $lt - 1), dao: ((sm(.a.o3) + 5 * $lo) / ($n + 5) / $lo - 1), dash: ((sm(.a.s3) + 100 * $lsh) / (sm(.a.t3) + 100) - $lsh), fos: ((sm(.f.s3) + 5 * $ls) / ($n + 5) / $ls - 1), fot: ((sm(.f.t3) + 5 * $lt) / ($n + 5) / $lt - 1)};
```

Join pattern (real legs; the Dabble and CLA-067 joins differ only in the key and date field):

```
cat pgx.jsonl ../CLA-053_scripts/nba_panel_box.jsonl | jq -n -c '<sm, nk, pf, tf>; def nk: ascii_downcase | gsub("[^a-z]"; ""); [inputs] as $A | ($A | map(select(.k == "p"))) as $P | ($A | map(select(.k == "t"))) as $T | ($A | map(select(.k == null and (.market == "player_threes" or .market == "player_points")))) as $F | ($P | group_by(.n | nk) | map({key: (.[0].n | nk), value: sort_by(.date)}) | from_entries) as $BY | ($T | group_by(.t) | map({key: .[0].t, value: sort_by(.date)}) | from_entries) as $BT | <per-date league sums $LD, $LT; dictionary $LG keyed by leg date with sums over d < date> | $F[] | . as $r | $LG[$r.dt] as $lg | (.teams | split("@")) as $tt | (if $tt[0] == .team then $tt[1] else $tt[0] end) as $opp | ($BY[.player | nk] // [] | map(select(.date < $r.dt))) as $g | ($BT[$opp] // [] | map(select(.date < $r.dt))) as $og | {mk: (if .market == "player_threes" then "3" else "p" end), thr, side, ask, bid, cp, mp, hit, dt, gid, player, team, opp: $opp, jn: ($g | length), on: ($og | length)} + ($g | pf($lg.L)) + ($og | tf($lg.T))' > legs141.jsonl
```

### P4. Test A: real legs against the mid (`wf_legs.jsonl`)

```
jq -s -c '<sig, lgt, sm, solve, fit3, fit1>; ["wosh","wost","wo36","o36","push","das","dash","dao","dat","xwo","t36"] as $FN | [.[] | select(.jn >= 5 and (.ask - .bid) < 0.045) | . + {xwo: (.wo36 * .das), mid: ((.ask + .bid) / 2)} | . + {py: (if .side == "yes" then .mid else 1 - .mid end), y: (if .side == "yes" then .hit else 1 - .hit end)} | . + {x: (.py | if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end | lgt), zt: 0}] as $D | ($D | map(.dt) | unique) as $dates | ("3", "p") as $m | ($D | map(select(.mk == $m))) as $M | range(6; $dates | length) as $i | $dates[$i] as $d0 | ($M | map(select(.dt < $d0))) as $trp | ($M | map(select(.dt == $d0))) as $tep | ($FN | map(. as $fn | {key: $fn, value: ($trp | (sm(.[$fn]) / length) as $mm | {m: $mm, s: (sm((.[$fn] - $mm) * (.[$fn] - $mm)) / length | sqrt)})}) | from_entries) as $Z | ($trp | map(. as $r | . + {z: ($FN | map(. as $fn | (($r[$fn] - $Z[$fn].m) / $Z[$fn].s)))})) as $tr | ($tep | map(. as $r | . + {z: ($FN | map(. as $fn | (($r[$fn] - $Z[$fn].m) / $Z[$fn].s)))})) as $te | ($tr | fit3) as $w | ($tr | map(. + {o0: ($w[0] + $w[1] * .x)})) as $tr2 | [range(0; 11) as $j | ($tr2 | fit1($j; .o0))] as $dd | $te[] | . as $r | ($w[0] + $w[1] * .x) as $o | {mk, side, dt, thr, player, hit, y, mid, ask, cp, mp, py, p0: ($o | sig), q: [range(0; 11) as $j | ($o + $dd[$j] * $r.z[$j] | sig)], z: .z, w: $w, dd: $dd}' legs141.jsonl > wf_legs.jsonl
```

Scoring: Brier difference per leg is `(q[j] - y)^2 - (p0 - y)^2`, aggregated with `cl` grouped on `.dt`. Region filters: `side == "yes" and mid >= 0.90`, and so on. Tercile cells use `z[j] <= -0.43`, `(-0.43, 0.43]`, `> 0.43` and report `hit - mid`.

### P5. Test B: box rungs, 2026-27 (`fold_tpm.json`)

Rungs 1–6 with `pge(mu3; k)` in [0.02, 0.98]; `zt` is z-scored `t36`; 6 folds of 4 dates after 11 burn-in dates. For points replace the rung loop with `range(1; 8) as $kk | ($kk * 5) as $k`, `mu3` with `mup`, `y3` with `yp`.

```
jq -s -c '<sig, lgt, sm, pge, solve, fit3, fit1>; def ex($Z; $FN): [.[] | . as $r | range(1; 7) as $k | pge($r.mu3; $k) as $P | select($P >= 0.02 and $P <= 0.98) | {date: $r.date, k: $k, x: ($P | lgt), y: (if $r.y3 >= $k then 1 else 0 end), zt: (($r.t36 - $Z.t36.m) / $Z.t36.s), z: ($FN | map(. as $fn | (($r[$fn] - $Z[$fn].m) / $Z[$fn].s)))}]; ["wosh","wost","wo36","o36","push","das","dash","dao","dat","xwo","t36"] as $FN | [.[] | . + {xwo: (.wo36 * .das)}] as $D | ($D | map(.date) | unique) as $dates | [range(0; 6) as $f | $dates[(11 + $f * 4)] as $d0 | (if $f == 5 then "9999" else $dates[(15 + $f * 4)] end) as $d1 | ($D | map(select(.date < $d0))) as $trp | ($D | map(select(.date >= $d0 and .date < $d1))) as $tep | ($FN | map(. as $fn | {key: $fn, value: ($trp | (sm(.[$fn]) / length) as $m | {m: $m, s: (sm((.[$fn] - $m) * (.[$fn] - $m)) / length | sqrt)})}) | from_entries) as $Z | ($trp | ex($Z; $FN)) as $tr | ($tep | ex($Z; $FN)) as $te | ($tr | map(.zt = 0) | fit3) as $w0 | ($tr | fit3) as $w1 | ($tr | map(. + {o0: ($w0[0] + $w0[1] * .x), o1: ($w1[0] + $w1[1] * .x + $w1[2] * .zt)})) as $tr2 | [range(0; $FN | length) as $j | [($tr2 | fit1($j; .o0)), ($tr2 | fit1($j; .o1))]] as $dd | {fold: $f, d0: $d0, ntr: ($tr | length), nte: ($te | length), w0: $w0, w1: $w1, dd: $dd, te: ($te | map(. as $r | ($w0[0] + $w0[1] * .x) as $o0 | ($w1[0] + $w1[1] * .x + $w1[2] * .zt) as $o1 | {date, k, y, p0: ($o0 | sig), p1: ($o1 | sig), q0: [range(0; $FN | length) as $j | ($o0 + $dd[$j][0] * $r.z[$j] | sig)], q1: [range(0; $FN | length) as $j | ($o1 + $dd[$j][1] * $r.z[$j] | sig)], z: .z}))}]' f141.jsonl > fold_tpm.json
```

### P6. Tercile contrast with date-clustered error (ceilings, floors, mid)

`$j` is the feature index; the residual is `y - p1`; the result is `[n_hi, rate_hi, pred_hi, n_lo, rate_lo, pred_lo, hi_minus_lo, se]`. Guard against an empty tercile.

```
def con($j): . as $S | ($S | map(select(.z[$j] > 0.43))) as $H | ($S | map(select(.z[$j] <= -0.43))) as $L | if ($H | length) == 0 or ($L | length) == 0 then null else (($H | sm(.y - .p1) / length) as $mh | ($L | sm(.y - .p1) / length) as $ml | ($S | map(select(.z[$j] > 0.43 or .z[$j] <= -0.43) | {date, d: (if .z[$j] > 0.43 then (.y - .p1 - $mh) / ($H | length) else (0 - (.y - .p1 - $ml)) / ($L | length) end)}) | group_by(.date) | map(sm(.d))) as $D | ($D | length) as $G | [($H | length), ($H | sm(.y) / length), ($H | sm(.p1) / length), ($L | length), ($L | sm(.y) / length), ($L | sm(.p1) / length), ($mh - $ml), ((($D | map(. * .) | add) * $G / ($G - 1)) | sqrt)]) end;
```

Usage: `jq -s -c '<sm, con>; .[0] as $F | ([$F[] | .te[]]) as $T | ($T | map(select(.p1 <= 0.1))) | con(5)' fold_tpm.json` (index 5 is `das` in 2026-27; index 2 in `fold_2526.json`).

### P7. 2025-26 extract, features and fit

Extract: same idea as P1 on the slim layout (`.plays[]` has `p` period, `c` clock, `t` type, `x` text, `tm` team, `ath` athlete ids); three-point attempts are plays whose text contains `three point` and whose type is not a free throw; made is `text` containing ` makes `.

Features: per player sorted by date, `range(8; length)` so each row has at least 8 earlier games; `mu3 = (prior makes + 3 × league makes per player-game) / (prior games + 3)`; `t3pg`, `s3pg` likewise; opponent `das`, `dat`, `dash` as in P3 with shrinkage 5 team-games; keep rows with prior 3PA per game ≥ 1 and league team-games ≥ 100. Fit: as P5 with features `["wosh","s3pg","das","dash","dat","xwo","t3pg"]`, `zt` = z-scored `t3pg`, `xwo = s3pg × das`, folds `40 + f × (n_dates − 40) / 6`.

Both programs ran as one chained background command (about three minutes).

### P8. Totals (`tot141.jsonl`)

`cat pgx.jsonl ../CLA-085_scripts/nba_feat.jsonl | jq -n -c '...'`: for each game take both teams' rows with `date <` the game date, compute `tf` (with `fsh = (Σf.s3 + 100·lsh)/(Σf.t3 + 100) − lsh` added), then `gwo = (H.fos + A.das + A.fos + H.das) / 2`, `g3` with `fot`/`dat`, `gsh` with `fsh`/`dash`. Analysis keeps games with `hn >= 5 and an >= 5` (266).

## Timing

About 20 minutes of wall clock and roughly 35 tool turns. The four heavy fits ran as background commands (1–3 minutes each).
