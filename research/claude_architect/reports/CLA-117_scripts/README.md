# CLA-117 extracts and programs

Built 2026-12-26 with single-line `jq` only (Python and DuckDB were refused in the runner). Read-only on `data/` and on other reports' extracts. No SQLite, no network. Each command was run by hand from the repo root; this file was never executed as a script. `OUT` stands for `research/claude_architect/reports/CLA-117_scripts`; the real commands used the absolute path on the right of `>`.

## Files

| File | Rows | Content |
|---|---:|---|
| `ev.jsonl` | 344 | Per game: `teams` (`tid`, `a`, `ha`, `s`), `box` (`t` team id, `id`, `n`, `s` starter, `min`), `ev` = `[elapsed_s, period, homeScore, awayScore, team_id, kind, p0, p1]`. `kind`: 1 substitution (`p0` enters, `p1` leaves), 2 not evidence of being on the floor (technical, ejection, timeout, challenge, review, delay, end of period), 0 anything else |
| `stints.jsonl` | 7,605 | Per player-game: `sec` seconds on floor, `gs` of which garbage time, `q4` fourth-quarter seconds, `pm` non-garbage plus-minus; game fields `ngsec`, `gsec`, `tng` (team non-garbage margin), `gt0` (elapsed second garbage time began, null if never), `e0` (first score-eligible second), `esec`, `lead` (team margin at `gt0`), `fm` (final team margin) |
| `feat.jsonl` | 6,667 | One row per `CLA-058_scripts/pg2.jsonl` row. Carries its baselines (`b10`, `sd10`, `l3`, `last`, `sr10`, `sl`, `gap`, `newteam`, `trest`, `n`, `mp`/`mr`/`ma`), `tsp` (team closing spread, negative = favoured), `ou`, realised `x` (`sec`, `gs`, `q4`) and `G` (`gt0`, `e0`, `esec`, `gsec`, `lead`), and strictly-earlier features: `a` (player), `T` (team), `O` (opponent) |
| `oof_min.jsonl` | 12 + 7,332 | Fold-weight rows (`has("ntr")`), then out-of-fold rows per target `Y` in `s80`, `bb`, `sev`: `y`, `pc` constant, `p0` base, `p1` + spread, `p2` + spread + garbage, `p3` base + garbage |
| `oof_floor2.jsonl` | 4 + 9,636 | Second stage on `CLA-102_scripts/nba_floor_oof.jsonl`: `p` (CLA-102), `q0` recalibrated, `q1` + spread, `q2` + garbage; `gt`, `lead` realised |
| `legs_joined.jsonl` | 4,022 | `src` = `std` (3,646 standard Kalshi YES legs) or `prot` (376 placed *PROT legs) with `m` (matched to `feat`), twin features and `s80` / `bb` model probabilities |
| `cla117_garbage_twin.py` | | Python port of steps 1 to 3. Not executed |

`a` fields: `n` earlier games played, `ngm10` mean non-garbage minutes last 10, `tm10` mean minutes last 10, `gm10` mean garbage minutes last 10, `q4m10`, `gsh` garbage share of seconds, `q4sh`, `onmin`, `oo` on-minus-off per 48 non-garbage minutes, `nb` earlier garbage games, `bd` mean minutes in those minus mean minutes in other games, `nbl`/`bdl` and `nbt`/`bdt` the same split by team led / trailed.
`T`, `O` fields: `n` earlier games, `gtr` share with garbage time, `gtl` / `gtt` share with garbage time while leading / trailing at its start, `gsm` garbage minutes per game, `esm` score-eligible minutes per game, `prl` / `prt` pull ratio in games won / lost = (garbage s + 0.46 × 1500) / (eligible s + 1500).

## 1. `ev.jsonl`

```
cat data/raw/nba_v2/summary/*.json | jq -c 'def cs: (.clock.displayValue | if test(":") then (split(":") | (.[0]|tonumber)*60 + (.[1]|tonumber)) else tonumber end); def el: (.period.number) as $p | (cs) as $c | (if $p <= 4 then ($p - 1) * 720 + 720 - $c else 2880 + ($p - 5) * 300 + 300 - $c end); {id: .header.id, date: .header.competitions[0].date, teams: [.header.competitions[0].competitors[] | {tid: .team.id, a: .team.abbreviation, ha: .homeAway, s: ((.score // "0") | tonumber)}], box: [.boxscore.players[]? | .team.id as $t | .statistics[0] as $s | ($s.names | index("MIN")) as $im | $s.athletes[]? | {t: $t, id: .athlete.id, n: .athlete.displayName, s: .starter, min: ((.stats[$im] // "0") | tonumber? // 0)}], ev: [.plays[] | [(el), .period.number, .homeScore, .awayScore, (.team.id // null), (if .type.text == "Substitution" then 1 elif (.type.text | test("Technical|Ejection|Timeout|Challenge|Review|Delay|End Period|End Game|Flopping")) then 2 else 0 end), (.participants[0].athlete.id // null), (.participants[1].athlete.id // null)]]}' > OUT/ev.jsonl
```

## 2. `stints.jsonl` (lineups, seconds, garbage time)

```
jq -c 'def pend($p): if $p <= 4 then $p * 720 else 2880 + ($p - 4) * 300 end; . as $g | ($g.teams | map(select(.ha == "home"))[0]) as $H | ($g.teams | map(select(.ha == "away"))[0]) as $A | (reduce $g.box[] as $b ({}; .[$b.id] = $b.t)) as $TM | (reduce ($g.box[] | select(.s == true)) as $b ({}; .[$b.id] = 1)) as $ST | (reduce $g.ev[] as $e ({}; ($e[1] | tostring) as $p | if $e[5] == 1 then ((if $e[6] != null and .[$p][$e[6]] == null then .[$p][$e[6]] = "in" else . end) | (if $e[7] != null and .[$p][$e[7]] == null then .[$p][$e[7]] = "on" else . end)) elif $e[5] == 0 then ((if $e[6] != null and .[$p][$e[6]] == null then .[$p][$e[6]] = "on" else . end) | (if $e[7] != null and .[$p][$e[7]] == null then .[$p][$e[7]] = "on" else . end)) else . end)) as $FA | def credit($dt; $q): if $dt <= 0 then . else .g as $gb | (reduce (.on | keys[]) as $k (.; .sec[$k] += $dt | (if $gb then .gs[$k] += $dt else . end) | (if $q == 4 then .q4[$k] += $dt else . end))) | (if $gb then .gsec += $dt else .ngsec += $dt end) | (if .el then .esec += $dt else . end) end; (reduce $g.ev[] as $e ({p: 1, t: 0, hs: 0, as: 0, on: $ST, g: false, el: false, gt0: null, e0: null, gm: null, esec: 0, gsec: 0, ngsec: 0, nghm: 0, sec: {}, gs: {}, q4: {}, pm: {}}; (if $e[1] != .p then (credit(pend(.p) - .t; .p) | .t = pend(.p) | ($FA[($e[1] | tostring)] // {}) as $fa | (.on | keys) as $prev | ([$fa | to_entries[] | select(.value == "on") | .key]) as $s0 | (reduce ($H.tid, $A.tid) as $tid ($s0; ([.[] | select($TM[.] == $tid)] | length) as $n | if $n < 5 then . + ([$prev[] | select($TM[.] == $tid and $fa[.] == null)] | .[0:(5 - $n)]) else . end)) as $s1 | .on = (reduce $s1[] as $x ({}; .[$x] = 1)) | .p = $e[1] | (if $e[1] > 4 then (.g = false | .el = false) else . end)) else . end) | credit($e[0] - .t; .p) | (if $e[0] > .t then .t = $e[0] else . end) | .hs as $phs | .as as $pas | ($e[2] // $phs) as $nh | ($e[3] // $pas) as $na | ($nh - $phs) as $dh | ($na - $pas) as $da | (if ($dh != 0 or $da != 0) and (.g | not) then ((reduce (.on | keys[]) as $k (.; .pm[$k] += (if $TM[$k] == $H.tid then $dh - $da else $da - $dh end))) | .nghm += ($dh - $da)) else . end) | .hs = $nh | .as = $na | (if $e[5] == 1 then ((if $e[7] != null then del(.on[$e[7]]) else . end) | (if $e[6] != null then .on[$e[6]] = 1 else . end)) else . end) | (if .p == 4 then (2880 - .t) as $rem | ((.hs - .as) | fabs) as $m | (($rem > 540 and $m >= 25) or ($rem <= 540 and $rem > 360 and $m >= 20) or ($rem <= 360 and $m >= 10)) as $elg | .el = $elg | (if $elg and .e0 == null then .e0 = .t else . end) | (if (.g | not) and $elg and (([.on | keys[] | select($ST[.] != null)] | length) <= 2) then (.g = true | .gt0 = .t | .gm = (.hs - .as)) else . end) else . end))) as $S0 | ($S0 | credit(pend(.p) - .t; .p)) as $S | $g.box[] | select(.min > 0 or ($S.sec[.id] // 0) > 0) | . as $b | (if $b.t == $H.tid then 1 else (0 - 1) end) as $sg | {g: $g.id, d: $g.date, id: $b.id, n: $b.n, t: (if $b.t == $H.tid then $H.a else $A.a end), opp: (if $b.t == $H.tid then $A.a else $H.a end), st: $b.s, bmin: $b.min, sec: ($S.sec[$b.id] // 0), gs: ($S.gs[$b.id] // 0), q4: ($S.q4[$b.id] // 0), pm: ($S.pm[$b.id] // 0), ngsec: $S.ngsec, gsec: $S.gsec, tng: ($sg * $S.nghm), gt0: $S.gt0, e0: $S.e0, esec: $S.esec, lead: (if $S.gm == null then null else $sg * $S.gm end), fm: ($sg * ($H.s - $A.s))}' OUT/ev.jsonl > OUT/stints.jsonl
```

Checks: 7,542 of 7,578 player-games within one minute of the box; 686 of 688 team-games sum to five times the game length; 130 of 344 games enter garbage time; mean 1.90 garbage minutes per game.

## 3. `feat.jsonl` (strictly-earlier features)

```
cat OUT/stints.jsonl research/claude_architect/reports/CLA-058_scripts/pg2.jsonl research/claude_architect/reports/CLA-085_scripts/nba_feat.jsonl | jq -s -c 'def mean: if length == 0 then null else add / length end; (map(select(.bmin != null))) as $S | (map(select(.b10 != null))) as $P | (map(select(.H != null))) as $F | ($S | reduce .[] as $r ({}; .[$r.g] = $r.d)) as $GD | ($S | reduce .[] as $r ({}; .[$r.g + "|" + $r.id] = {sec: $r.sec, gs: $r.gs, q4: $r.q4})) as $SR | ($S | map(select(.sec > 0)) | group_by(.id) | reduce .[] as $a ({}; .[$a[0].id] = ($a | sort_by(.d)))) as $PS | ($S | group_by(.g + "|" + .t) | map(.[0] | {g, t, opp, d, gt0, e0, esec, gsec, lead, fm})) as $TGL | ($TGL | reduce .[] as $r ({}; .[$r.g + "|" + $r.t] = $r)) as $TG | ($TGL | group_by(.t) | reduce .[] as $a ({}; .[$a[0].t] = ($a | sort_by(.d)))) as $TS | ($F | reduce .[] as $r ({}; .[$r.id] = {sp: $r.sp, ou: $r.ou})) as $FG | def tfeat($t; $d): (($TS[$t] // []) | map(select(.d < $d))) as $h | ($h | length) as $n | if $n == 0 then {n: 0} else {n: $n, gtr: (($h | map(select(.gt0 != null)) | length) / $n), gtl: (($h | map(select(.gt0 != null and .lead > 0)) | length) / $n), gtt: (($h | map(select(.gt0 != null and .lead < 0)) | length) / $n), gsm: (($h | map(.gsec) | add) / $n / 60), esm: (($h | map(.esec) | add) / $n / 60), prl: (((($h | map(select(.fm > 0) | .gsec) | add) // 0) + 0.46 * 1500) / ((($h | map(select(.fm > 0) | .esec) | add) // 0) + 1500)), prt: (((($h | map(select(.fm < 0) | .gsec) | add) // 0) + 0.46 * 1500) / ((($h | map(select(.fm < 0) | .esec) | add) // 0) + 1500))} end; $P[] | . as $r | $GD[$r.g] as $d | select($d != null) | $TG[$r.g + "|" + $r.t] as $tg | select($tg != null) | (($PS[$r.id] // []) | map(select(.d < $d))) as $h | ($h | length) as $n | ($h[-10:]) as $l10 | (($h | map(.sec) | add) // 0) as $ss | (($h | map(.gs) | add) // 0) as $sg | (($h | map(.sec - .gs) | add) // 0) as $on | (($h | map(.ngsec - (.sec - .gs)) | add) // 0) as $off | (($h | map(.pm) | add) // 0) as $pmon | (($h | map(.tng - .pm) | add) // 0) as $pmoff | ($h | map(select(.gt0 != null))) as $hg | ($h | map(select(.gt0 == null))) as $hn | ($hg | map(select(.lead > 0))) as $hgl | ($hg | map(select(.lead < 0))) as $hgt | ($hn | map(.sec / 60) | mean) as $mn | {g: $r.g, sd: $r.sd, ts: $r.ts, t: $r.t, opp: $tg.opp, id: $r.id, nm: $r.nm, pos: $r.pos, st: $r.st, min: $r.min, pts: $r.pts, reb: $r.reb, ast: $r.ast, n: $r.n, b10: $r.b10, sd10: $r.sd10, l3: $r.l3, last: $r.last, mn10: $r.mn10, sr10: $r.sr10, sl: $r.sl, gap: $r.gap, newteam: $r.newteam, trest: $r.trest, ha: $r.ha, mar: $r.mar, q3m: $r.q3m, ot: $r.ot, em: $r.em, vprev: $r.vprev, mp: $r.mp, mr: $r.mr, ma: $r.ma, tsp: (($FG[$r.g].sp) as $sp | if $sp == null then null elif $r.ha == "home" then $sp else (0 - $sp) end), ou: $FG[$r.g].ou, x: ($SR[$r.g + "|" + $r.id] // null), G: {gt0: $tg.gt0, e0: $tg.e0, esec: $tg.esec, gsec: $tg.gsec, lead: $tg.lead}, a: {n: $n, ngm10: ($l10 | map((.sec - .gs) / 60) | mean), tm10: ($l10 | map(.sec / 60) | mean), gm10: ($l10 | map(.gs / 60) | mean), q4m10: ($l10 | map(.q4 / 60) | mean), gsh: (if $ss > 0 then $sg / $ss else null end), q4sh: (if $ss > 0 then (($h | map(.q4) | add) / $ss) else null end), onmin: ($on / 60), oo: (if $on > 0 and $off > 0 then ($pmon / $on * 2880 - $pmoff / $off * 2880) else null end), nb: ($hg | length), bd: (if ($hg | length) > 0 and $mn != null then (($hg | map(.sec / 60) | mean) - $mn) else null end), nbl: ($hgl | length), bdl: (if ($hgl | length) > 0 and $mn != null then (($hgl | map(.sec / 60) | mean) - $mn) else null end), nbt: ($hgt | length), bdt: (if ($hgt | length) > 0 and $mn != null then (($hgt | map(.sec / 60) | mean) - $mn) else null end)}, T: tfeat($r.t; $d), O: tfeat($tg.opp; $d)}' > OUT/feat.jsonl
```

`mar`, `q3m`, `ot`, `min`, `pts`, `reb`, `ast`, `st`, `x` and `G` are realised and must never be used as features.

## 4. Walk-forward minutes models (`oof_min.jsonl`)

Helpers (shared by steps 4 to 6; one line, no apostrophes):

```
def clip($a; $b): if . < $a then $a elif . > $b then $b else . end; def sig: 1 / (1 + ((0 - .) | exp)); def mean: add / length; def bool: if . then 1 else 0 end; def dot($w; $x): reduce range(0; ($w | length)) as $j (0; . + $w[$j] * $x[$j]); def solve($A; $b): ($b | length) as $n | reduce range(0; $n) as $i ({A: $A, b: $b}; .A[$i][$i] as $piv | .A[$i] = (.A[$i] | map(. / $piv)) | .b[$i] = (.b[$i] / $piv) | .A[$i] as $ri | .b[$i] as $bi | reduce (range(0; $n) | select(. != $i)) as $j (.; .A[$j][$i] as $f | .A[$j] as $rj | .A[$j] = [range(0; $n) as $c | $rj[$c] - $f * $ri[$c]] | .b[$j] = (.b[$j] - $f * $bi))) | .b; def fit($rows; $K; $lam): ($rows | map(. as $r | . + {q: [range(0; $K) as $a | range($a; $K) as $b | $r.x[$a] * $r.x[$b]]})) as $R | ($rows | map(.y) | mean) as $yb | reduce range(0; 7) as $it (([range(0; $K) | 0] | .[0] = (($yb / (1 - $yb)) | log)); . as $w | ($R | reduce .[] as $r ({g: [range(0; $K) | 0], h: [range(0; ($K * ($K + 1) / 2)) | 0]}; (dot($w; $r.x) | sig) as $p | ($p * (1 - $p)) as $v | ($r.y - $p) as $e | .g as $g | .h as $h | {g: [range(0; $K) as $j | $g[$j] + $e * $r.x[$j]], h: [range(0; ($h | length)) as $j | $h[$j] + $v * $r.q[$j]]})) as $s | ([range(0; $K) as $a | [range(0; $K) as $b | (if $a <= $b then ($a * $K - ($a * ($a - 1) / 2) + ($b - $a)) else ($b * $K - ($b * ($b - 1) / 2) + ($a - $b)) end) as $ix | $s.h[$ix] + (if $a == $b and $a > 0 then $lam else 0 end)]]) as $H | ([range(0; $K) as $j | $s.g[$j] - (if $j > 0 then $lam * $w[$j] else 0 end)]) as $gg | solve($H; $gg) as $d | [range(0; $K) as $j | $w[$j] + $d[$j]]);
```

Body (after the helpers, on `feat.jsonl` with `jq -s -c`):

```
map(select(.gap == 0 and (.newteam | not) and .min > 0 and .x != null and .b10 >= 20)) | (map(.sd) | unique) as $dates | ($dates | length) as $nd | (reduce range(0; $nd) as $i ({}; .[$dates[$i]] = (($i * 5 / $nd) | floor))) as $blk | map(. as $r | (((0 - $r.tsp) / 10) | clip(0; 2)) as $fav | (($r.tsp / 10) | clip(0; 2)) as $dog | ($r.a.nb) as $nb | {g: $r.g, id: $r.id, nm: $r.nm, sd: $r.sd, b: $blk[$r.sd], st: $r.st, sr10: $r.sr10, b10: $r.b10, min: $r.min, tsp: $r.tsp, gt: ($r.G.gt0 != null), lead: $r.G.lead, mar: $r.mar, ys: {s80: (($r.min < 0.8 * $r.b10) | bool), bb: (($r.min < 0.8 * $r.b10 and $r.G.gt0 != null) | bool), sev: (($r.min < 0.65 * $r.b10) | bool)}, x0: [1, (($r.b10 - 30) / 5), (($r.sd10 / 4) | clip(0; 3)), ((($r.b10 - $r.l3) / 4) | clip(0 - 2; 2)), ((($r.b10 - $r.last) / 6) | clip(0 - 2; 2)), (($r.sr10 >= 0.7 and ($r.sl | not)) | bool), (($r.sr10 < 0.3) | bool), (($r.trest < 1.5) | bool), (($r.n < 10) | bool)], xs: [$fav, $dog], xg: [((($r.a.gsh // 0) / 0.05) | clip(0; 3)), (((($r.a.bd // 0) * $nb / ($nb + 4)) / 4) | clip(0 - 3; 1)), (if $r.T.n > 0 then (($r.T.gtr - 0.4) / 0.15) else 0 end), (if $r.O.n > 0 then (($r.O.gtr - 0.4) / 0.15) else 0 end), (if $r.T.n > 0 then $fav * (($r.T.prl - 0.46) / 0.1) else 0 end), (if $r.T.n > 0 then $dog * (($r.T.prt - 0.46) / 0.1) else 0 end), ((($r.a.q4sh // 0.23) - 0.23) / 0.05 | clip(0 - 3; 3)), (((($r.a.oo // 0) * $r.a.onmin / ($r.a.onmin + 600)) / 5) | clip(0 - 2; 2))]}) as $rows | ("s80", "bb", "sev") as $Y | [range(1; 5) as $B | ($rows | map(select(.b < $B))) as $tr | ($rows | map(select(.b == $B))) as $te | fit($tr | map({x: .x0, y: .ys[$Y]}); 9; 2) as $w0 | fit($tr | map({x: (.x0 + .xs), y: .ys[$Y]}); 11; 2) as $w1 | fit($tr | map({x: (.x0 + .xs + .xg), y: .ys[$Y]}); 19; 2) as $w2 | fit($tr | map({x: (.x0 + .xg), y: .ys[$Y]}); 17; 2) as $w3 | ($tr | map(.ys[$Y]) | mean) as $pc | {B: $B, ntr: ($tr | length), nte: ($te | length), w0: $w0, w1: $w1, w2: $w2, w3: $w3, rows: ($te | map({g, id, nm, sd, b, st, sr10, b10, min, tsp, gt, lead, mar, y: .ys[$Y], pc: $pc, p0: (dot($w0; .x0) | sig), p1: (dot($w1; (.x0 + .xs)) | sig), p2: (dot($w2; (.x0 + .xs + .xg)) | sig), p3: (dot($w3; (.x0 + .xg)) | sig)}))}] as $res | ($res[] | {Y: $Y, B, ntr, nte, w1: (.w1 | map(. * 1000 | round / 1000)), w2: (.w2 | map(. * 1000 | round / 1000))}), ($res[] | .rows[] | . + {Y: $Y})
```

Runs in under a minute. Run one fit program at a time.

## 5. Scoring helpers

Paired Brier difference with a slate-date-clustered standard error (`f` and `h` are the two probability fields):

```
def cse(f; h): (length) as $N | (map(((f) - .y) * ((f) - .y) - ((h) - .y) * ((h) - .y)) | add / $N) as $db | (group_by(.sd) | map({n: length, d: (map(((f) - .y) * ((f) - .y) - ((h) - .y) * ((h) - .y)) | add)})) as $G | ($G | length) as $g | {d: $db, se: ((($g / ($g - 1)) * ($G | map((.d - .n * $db) * (.d - .n * $db)) | add) | sqrt) / $N)};
```

Flag gap on real legs (flagged minus unflagged mean of `hit - ask`), clustered on slate date:

```
def dz(c): (map(. + {f: (if (c) then 1 else 0 end), dv: (.hit - .ask)})) as $R | ($R | length) as $N | ($R | map(select(.f == 1))) as $A | ($R | map(select(.f == 0))) as $B | (($R | map(.f) | add) / $N) as $fb | ($A | map(.dv) | add / length) as $m1 | ($B | map(.dv) | add / length) as $m0 | ($R | map((.f - $fb) * (.f - $fb)) | add) as $sxx | ($R | group_by(.sd) | map(map((.f - $fb) * (.dv - (if .f == 1 then $m1 else $m0 end))) | add) | map(. * .) | add) as $ss | ($R | group_by(.sd) | length) as $g | {n1: ($A | length), n0: ($B | length), diff: ($m1 - $m0), se: (((($g / ($g - 1)) * $ss) | sqrt) / $sxx)};
```

Least squares with a slate-date-clustered sandwich (rows `{sd, y, x}`; needs `dot` and `solve`):

```
def ols($R; $K): ([range(0; $K) as $a | [range(0; $K) as $b | ($R | map(.x[$a] * .x[$b]) | add)]]) as $A | ([range(0; $K) as $a | ($R | map(.x[$a] * .y) | add)]) as $b | solve($A; $b) as $beta | ($R | group_by(.sd) | map(. as $grp | [range(0; $K) as $a | ($grp | map(.x[$a] * (.y - dot($beta; .x))) | add)])) as $S | ($S | length) as $G | [range(0; $K) as $j | (solve($A; [range(0; $K) as $c | if $c == $j then 1 else 0 end])) as $inv | {b: $beta[$j], se: ((($G / ($G - 1)) * ($S | map(dot($inv; .) | . * .) | add)) | sqrt)}];
```

## 6. Other passes

| Report section | Input | What the pass does |
|---|---|---|
| 3.3 | `stints.jsonl` | Twin seconds against box minutes; team-game sums; garbage incidence |
| 3.4 | `stints.jsonl` + `CLA-048_scripts/ctg_vs_box_players.jsonl` + vendor on/off CSV, read with `jq -R -s` | Per-player sums keyed by letters-only name + team; correlation and mean absolute gap against vendor `MPG` and `Diff` |
| 4.2 | `feat.jsonl`, one row per game | Garbage incidence by absolute closing spread |
| 4.3 | `feat.jsonl`, core rows | Role = starter (`sr10 >= 0.8 and b10 >= 28`), other starter (`sr10 >= 0.5`), rotation; state from `G` |
| 5.2 | `oof_min.jsonl` | Brier, log loss, area under the curve, `cse`, quintile calibration, top decile, by fold |
| 6 | `feat.jsonl` + `CLA-102_scripts/nba_floor_oof.jsonl` | Second stage `x0 = [1, logit(p)]`, `xs`, `xg` as in step 4 plus `dog * (T.gtt - 0.2) / 0.1`; ridge 0.5 / 2 / 2; five blocks over the floor panel's dates |
| 7.1, 7.2 | `feat.jsonl` + `oof_min.jsonl` + the two CLA-102 leg files | Standard legs join on game id + letters-only lower-case name; *PROT legs on slate date + first initial and surname in upper case. Then `dz` per flag |
| 7.3 | `legs_joined.jsonl`; `feat.jsonl` + `oof_floor2.jsonl` | Bands of `T.gtt`, date halves, spread groups, stats, `ols` with controls |
| 8.1 | `feat.jsonl`, one row per team-game with `T.n >= 5 and O.n >= 5` | Targets garbage-trailed / any garbage; spread model `[1, fav, dog, fav^2 + dog^2]`, ridge 1; plus eight team features, ridge 3 |
| 8.2 | `feat.jsonl` + `CLA-058_scripts/fcj.jsonl` | Outcomes by production blowout-probability bucket; minutes-forecast residual by garbage history |
| 8.3 | `feat.jsonl` | Starters who started with `abs(q3m) >= 15`; walk-forward least squares for `x.q4 / 60`; `ols` on the full sample |
| 8.4 | `stints.jsonl`, one row per game | Remaining time and lead at `gt0` against the production rule (six minutes, 20 points) |
| 9.1 | `stints.jsonl` + `feat.jsonl` | `c10` = mean minutes over the last 10 earlier games with `gt0 == null` (at least 3) |
| 9.2 | same | Season-total garbage share (all games) against the strictly-earlier share |
| 10.2 | `feat.jsonl`, core rows | Share with `min >= r * b10` for r in 0.5 to 0.9; Wilson lower bound; split at Dec 6 |

## Traps met

- The CtG folder has no lineup table and no garbage-time column, and it is a single snapshot. Use the twin for anything dated.
- ESPN logs most period-start lineup changes as substitutions, but not all. Infer each period's opening five from first appearances and fill from the previous period's closing five.
- A score-only garbage rule flags 4.1 minutes per game; the lineup-based rule 1.9. Starters play the difference normally.
- A flag with z = −3.5 on real legs fell to z = −0.7 under continuous controls. Run the `ols` check before reporting any cell contrast.
- `prot_yes_joined.jsonl` joins to only two slate dates here; its clustered standard errors mean nothing.
