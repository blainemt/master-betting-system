# CLA-959 scripts: picks-site features, walk-forward pass 4

Written 2026-12-30 by the packaging fork of the CLA-959 session. Every program below is a single-line inline `jq` call and was run exactly as shown. `python3` was refused in this runner, so `cla959_prl_shadow.py` has never been executed. Paths are absolute; the `R/` and `S/` shorthands of earlier READMEs are not used. No SQLite database was opened and no result for a game on or after Dec 27 was read (panel dates end Dec 26; `pg927.jsonl` ends Dec 25).

In this file `REP` stands for `/workspace/master-betting/research/claude_architect/reports` in prose only. The code blocks keep the full path.

## Files

| File | Rows | Contents |
|---|---:|---|
| `prl959.jsonl` | 23,319 | Tight tracker legs (width ≤ 5c) with a player or team token, Dec 3–26: mid, ask, result, side sign and the unit's as-of history (`ps` prior sum of game residuals, `pn` prior games) |
| `ge959.jsonl` | 8,865 | One row per unit and game: `E` = mean of sign × (y − mid) over unique tight tickers; `k` = sport\|family\|unit |
| `tot959.jsonl` | 6,707 | Tight NCAAB total legs, Dec 3–23, with both teams' as-of totals history (`psA`, `pnA`, `psB`, `pnB`) |
| `lightmap959.jsonl` | 247 | Fixed-ladder light cells: `k` = season\|side\|stat\|h10\|h20, `n`, `h` (A = 2025-26, B = 2026-27 through Dec 25) |
| `multiple_testing_ledger.jsonl` | 11 | One line per test family (97 tests in all) |
| `cla959_prl_shadow.py` | | Prototype port with `--selftest`; never executed |

## Inputs

| Input | Rows | Used for |
|---|---:|---|
| `REP/CLA-781_scripts/g781.jsonl` | 32,100 | Tracker universe (NBA and NHL props, NCAAB moneyline, spread, total), Dec 3–26 |
| `REP/CLA-657_scripts/j657a.jsonl` | 14,186 | Tracked NBA legs with L5/L10/L20 counts and colour, Dec 3–26 |
| `REP/CLA-657_scripts/j657b.jsonl` | 2,116 | Placed NBA legs with light counts and class, Dec 1–25 |
| `REP/CLA-685_scripts/pl685.jsonl` | 4,453 | Placed ticket-legs |
| `REP/CLA-685_scripts/tickets.jsonl` | 263 | Ticket stake and payout |
| `REP/CLA-927_scripts/pg927.jsonl` | 34,281 | Two-season NBA player-game table (points, rebounds, assists) |

## Definitions

- **Tight:** ask − bid ≤ 5c (`.w < 5.01` in g781, `(.a1 - .b1) < 0.0501` in j657a).
- **Unit:** ticker token 3 for props, with family = series token 1. For NCAAB moneyline and spread legs the unit is token 3 with digits removed and family `TEAM`.
- **Game residual E:** mean over the unit's unique tight tickers in one game of sign × (y − mid); sign is +1 for YES and −1 for NO, so E is YES-oriented.
- **Price-relative light x:** side sign × (sum of prior E) ÷ (prior games + 5), defined when the unit has 3 or more prior games.
- **Buckets:** `NH` under 3 prior games; `PG` x > 0.0299; `PR` x < −0.0299; `PN` otherwise. The walk-forward programs code `NH` as x = 0.

## Programs, in run order

### 1. Dec 26 colour holdout (j657a)

Check: Dec 26 NO green 66 legs 90.9% (mid 94.1); NO red 26 legs 100%; YES green 22 legs 86.4% (mid 93.0). Dec 3–25 NO green 932 legs 95.1% (mid 94.1).

```
jq -s -c 'map(select(.a1 != null and .b1 != null and (.a1 - .b1) < 0.0501 and .y != null and .light != null) | . + {m: ((.a1 + .b1) / 2), sd: (if (.l | endswith(":yes")) then "YES" else "NO" end), per: (if .d == "2026-12-26" then "D26" else "D03_25" end)}) | map(select(.m > 0.8999)) | group_by(.per + "|" + .sd + "|" + .light) | map({k: (.[0].per + "|" + .[0].sd + "|" + .[0].light), n: length, hit: ((map(.y) | add) / length * 1000 | round / 10), mid: ((map(.m) | add) / length * 1000 | round / 10), ask: ((map(.a1) | add) / length * 1000 | round / 10)})[]' /workspace/master-betting/research/claude_architect/reports/CLA-657_scripts/j657a.jsonl
```

### 2. Panel build → `prl959.jsonl`

Check: 23,319 rows, all `l` unique; NBA NO 9,385, NBA YES 5,168, NHL NO 2,298, NCAAB spread NO 4,994.

```
jq -s -c 'def tk: (.l | split(":")[0]); def toks: (tk | split("-")); map(select(.y != null and .w < 5.01 and .m != null)) | map(. + {sg: (if .side == "yes" then 1 else -1 end), u: (if .prop then (toks[2]) elif (.cls == "ml" or .cls == "spread_no" or .cls == "spread_yes") then (toks[2] | gsub("[0-9]"; "")) else null end), fam: (if .prop then (toks[0]) elif (.cls == "ml" or .cls == "spread_no" or .cls == "spread_yes") then "TEAM" else null end)}) as $L | ($L | map(select(.u != null)) | group_by(.s + "|" + .fam + "|" + .u + "|" + .g) | map((unique_by(tk)) as $q | {k: (.[0].s + "|" + .[0].fam + "|" + .[0].u), g: .[0].g, d: .[0].d, E: (($q | map(.sg * (.y - .m)) | add) / ($q | length)), nr: ($q | length)})) as $G | ($G | group_by(.k) | map(sort_by(.d) | . as $a | reduce range(0; length) as $i ({sum: 0, n: 0, out: []}; .out += [{k: ($a[$i].k + "|" + $a[$i].g), ps: .sum, pn: .n}] | .sum += $a[$i].E | .n += 1) | .out) | add | reduce .[] as $r ({}; .[$r.k] = [$r.ps, $r.pn])) as $T | $L[] | select(.u != null) | ($T[(.s + "|" + .fam + "|" + .u + "|" + .g)]) as $p | {l, s, cls, d, g, u, fam, side, m, a: .a1, w, y, sg, ps: $p[0], pn: $p[1], cp: .cp1, V}' /workspace/master-betting/research/claude_architect/reports/CLA-781_scripts/g781.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/prl959.jsonl
```

### 3. Game residual table → `ge959.jsonl`

Check: 8,865 rows, 1,834 units, no unit with two games on one date.

```
jq -s -c 'def tk: (.l | split(":")[0]); def toks: (tk | split("-")); map(select(.y != null and .w < 5.01 and .m != null)) | map(. + {sg: (if .side == "yes" then 1 else -1 end), u: (if .prop then (toks[2]) elif (.cls == "ml" or .cls == "spread_no" or .cls == "spread_yes") then (toks[2] | gsub("[0-9]"; "")) else null end), fam: (if .prop then (toks[0]) elif (.cls == "ml" or .cls == "spread_no" or .cls == "spread_yes") then "TEAM" else null end)}) | map(select(.u != null)) | group_by(.s + "|" + .fam + "|" + .u + "|" + .g) | map((unique_by(tk)) as $q | {s: .[0].s, fam: .[0].fam, k: (.[0].s + "|" + .[0].fam + "|" + .[0].u), g: .[0].g, d: .[0].d, E: (($q | map(.sg * (.y - .m)) | add) / ($q | length)), nr: ($q | length), mm: (($q | map(if .sg == 1 then .m else (1 - .m) end) | add) / ($q | length))}) | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-781_scripts/g781.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/ge959.jsonl
```

### 4. Residual persistence (ge959)

Check: NBA props calendar-half r 0.002 (451 units), parity r 0.108 (176); NHL 0.093 (38) and 0.019 (64); NCAAB team 3–4 units. `sdE` is a root mean square (0.282 NBA, 0.350 NHL).

```
jq -s -c 'def cr: . as $P | length as $n | ((map(.x) | add) / $n) as $mx | ((map(.y) | add) / $n) as $my | {units: $n, r: (((map((.x - $mx) * (.y - $my)) | add) / (((map((.x - $mx) * (.x - $mx)) | add) * (map((.y - $my) * (.y - $my)) | add)) | sqrt)) * 1000 | round / 1000)}; def pc(f): group_by(.k) | map({o: map(select(f) | .E), e: map(select(f | not) | .E)} | select((.o | length) > 2 and (.e | length) > 2) | {x: ((.o | add) / (.o | length)), y: ((.e | add) / (.e | length))}) | cr; (map(.d) | unique) as $D | ($D | to_entries | reduce .[] as $e ({}; .[$e.value] = $e.key)) as $ix | map(. + {h: ($ix[.d] % 2), c: (if (($D | length) / 2) > $ix[.d] then 1 else 0 end), grp: (.s + "|" + (if .fam == "TEAM" then "team" else "prop" end))}) | group_by(.grp) | map({grp: .[0].grp, games: length, units_all: (map(.k) | unique | length), parity: pc(.h == 1), calendar: pc(.c == 1), sdE: (((map(.E * .E) | add) / length) | sqrt | . * 1000 | round / 1000), meanE: (((map(.E) | add) / length) * 1000 | round / 1000), dates: ($D | length)})[]' /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/ge959.jsonl
```

### 5. Bucket cells at mid ≥ 0.90 (prl959)

Check: NBA NO ceiling PR 399 legs 96.0% vs mid 93.6 (+2.4, SE 0.8); NBA YES floor PR 151 legs 89.4% vs 92.4 (−3.0, SE 2.2); NHL NO PG 104 legs +3.1 (1.8).

```
jq -s -c 'map(. + {grp: (.s + "|" + .cls), x: (if .pn > 2 then (.sg * .ps / (.pn + 5)) else null end)} | . + {bk: (if .x == null then "NH" elif .x > 0.0299 then "PG" elif (0 - 0.0299) > .x then "PR" else "PN" end)}) | map(select(.m > 0.8999)) | group_by(.grp + "|" + .bk) | map(. as $R | length as $n | ((map(.y) | add) / $n) as $h | ((map(.m) | add) / $n) as $mm | (group_by(.d) | map({n: length, e: (map(.y - .m) | add)})) as $dd | ($dd | length) as $G | {k: (.[0].grp + "|" + .[0].bk), n: $n, hit: ($h * 1000 | round / 10), mid: ($mm * 1000 | round / 10), ask: (((map(.a) | add) / $n) * 1000 | round / 10), gap: (($h - $mm) * 1000 | round / 10), se: ((($dd | map((.e - ($h - $mm) * .n) | . * .) | add) | sqrt) / $n * (if $G > 1 then (($G / ($G - 1)) | sqrt) else 1 end) * 1000 | round / 10), dates: $G})[]' /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/prl959.jsonl
```

### 6. Walk-forward, signed arm, with intercept-only control (prl959)

Model: log-odds(p) = log-odds(mid) + a + b·x, two-parameter Newton fit on all earlier dates (legs at mid 0.80–0.995), scored on the next date. A fold runs only when the training set holds more than 300 legs with x ≠ 0. `fit` is the two-parameter model, `icpt` the intercept alone, `light_only` their difference; each is [ΔBrier × 10⁴, date-clustered SE × 10⁴] against the mid.

Check at 90c+ (`light_only`): NBA NO +0.45 (0.86), 7 folds; NBA YES +1.65 (1.51); NCAAB team −2.34 (1.41), 3 folds; NHL NO +1.58 (0.88), 5 folds, where the intercept alone is −11.42 (1.39).

An earlier run of the same program without `fit1` printed the fitted slopes: NBA NO b mean −1.77 (−2.89 to −0.48), NBA YES −1.81 (−3.30 to −0.37), NCAAB team +4.27 (3.14 to 5.50), NHL NO +1.12 (0.77 to 1.65). The first attempt, without the determinant guard and the 300-leg rule, stopped on a zero divisor and produced no output.

```
jq -s -c 'def sig: 1 / (1 + ((0 - .) | exp)); def lg: ((. / (1 - .)) | log); def fit($R): reduce range(0; 8) as $it ([0, 0]; . as $th | ($R | reduce .[] as $r ([0,0,0,0,0]; (($r.z + $th[0] + $th[1] * $r.x) | sig) as $p | ($p * (1 - $p)) as $w | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $r.x, .[2] + $w, .[3] + $w * $r.x, .[4] + $w * $r.x * $r.x])) as $s | (($s[2] * $s[4]) - ($s[3] * $s[3])) as $det | if ($det | fabs) > 0.000001 then [$th[0] + (($s[4] * $s[0]) - ($s[3] * $s[1])) / $det, $th[1] + (($s[2] * $s[1]) - ($s[3] * $s[0])) / $det] else $th end); def fit1($R): reduce range(0; 8) as $it (0; . as $a | ($R | reduce .[] as $r ([0, 0]; (($r.z + $a) | sig) as $p | [.[0] + ($r.y - $p), .[1] + $p * (1 - $p)])) as $s | $a + $s[0] / $s[1]); def cell(f; $th; $a1): map(select(f)) | {n: length, dx: (map((((.z + $th[0] + $th[1] * .x) | sig) - .y) as $e1 | (.m - .y) as $e0 | ($e1 * $e1 - $e0 * $e0)) | add // 0), d0: (map((((.z + $a1) | sig) - .y) as $e1 | (.m - .y) as $e0 | ($e1 * $e1 - $e0 * $e0)) | add // 0)}; map(select(.m > 0.7999 and 0.9951 > .m) | {d, y, m, z: (.m | lg), x: (if .pn > 2 then (.sg * .ps / (.pn + 5)) else 0 end), grp: (.s + "|" + (if .fam == "TEAM" then "team" elif .side == "yes" then "yes_floor" else "no_ceiling" end))}) | group_by(.grp) | map(. as $R | ($R | map(.d) | unique) as $D | [range(5; $D | length) as $i | $D[$i] as $dt | ($R | map(select($dt > .d))) as $tr | select(($tr | map(select(.x != 0)) | length) > 300) | fit($tr) as $th | fit1($tr) as $a1 | ($R | map(select(.d == $dt))) as $te | {d: $dt, c85: ($te | cell(.m > 0.8499; $th; $a1)), c90: ($te | cell(.m > 0.8999; $th; $a1))}] as $F | def summ(f): ($F | map(f)) as $c | ($c | map(.n) | add) as $n | ($c | length) as $G | def one(h): (($c | map(h) | add) / $n) as $mu | [($mu * 1000000 | round / 100), (((($c | map((h - $mu * .n) | . * .) | add) | sqrt) / $n * (($G / ($G - 1)) | sqrt)) * 1000000 | round / 100)]; {n: $n, fit: one(.dx), icpt: one(.d0), light_only: one(.dx - .d0)}; if ($F | length) > 1 then {arm: "x1_signed", grp: $R[0].grp, folds: ($F | length), c85: summ(.c85), c90: summ(.c90)} else empty end)[]' /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/prl959.jsonl
```

### 7. Walk-forward, post hoc absolute arm, props pooled by sport (prl959)

x = side sign × |shrunk history|. This arm was chosen after reading the cells in program 5.

Check at 90c+ (`light_only`): NBA −0.19 (0.26), 1,748 legs, 7 folds; NHL −1.14 (1.59), 162 legs, 5 folds. Uncontrolled run: NBA b mean −0.35 (−0.84 to +0.10); NHL −2.93 (−4.46 to −1.93), with Dec 26 carrying most of the NHL sum (77 legs).

```
jq -s -c 'def sig: 1 / (1 + ((0 - .) | exp)); def lg: ((. / (1 - .)) | log); def fit($R): reduce range(0; 8) as $it ([0, 0]; . as $th | ($R | reduce .[] as $r ([0,0,0,0,0]; (($r.z + $th[0] + $th[1] * $r.x) | sig) as $p | ($p * (1 - $p)) as $w | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $r.x, .[2] + $w, .[3] + $w * $r.x, .[4] + $w * $r.x * $r.x])) as $s | (($s[2] * $s[4]) - ($s[3] * $s[3])) as $det | if ($det | fabs) > 0.000001 then [$th[0] + (($s[4] * $s[0]) - ($s[3] * $s[1])) / $det, $th[1] + (($s[2] * $s[1]) - ($s[3] * $s[0])) / $det] else $th end); def fit1($R): reduce range(0; 8) as $it (0; . as $a | ($R | reduce .[] as $r ([0, 0]; (($r.z + $a) | sig) as $p | [.[0] + ($r.y - $p), .[1] + $p * (1 - $p)])) as $s | $a + $s[0] / $s[1]); def cell(f; $th; $a1): map(select(f)) | {n: length, dx: (map((((.z + $th[0] + $th[1] * .x) | sig) - .y) as $e1 | (.m - .y) as $e0 | ($e1 * $e1 - $e0 * $e0)) | add // 0), d0: (map((((.z + $a1) | sig) - .y) as $e1 | (.m - .y) as $e0 | ($e1 * $e1 - $e0 * $e0)) | add // 0)}; map(select(.m > 0.7999 and 0.9951 > .m and .fam != "TEAM") | {d, y, m, z: (.m | lg), x: (if .pn > 2 then (.sg * ((.ps / (.pn + 5)) | fabs)) else 0 end), grp: (.s + "|prop_pooled")}) | group_by(.grp) | map(. as $R | ($R | map(.d) | unique) as $D | [range(5; $D | length) as $i | $D[$i] as $dt | ($R | map(select($dt > .d))) as $tr | select(($tr | map(select(.x != 0)) | length) > 300) | fit($tr) as $th | fit1($tr) as $a1 | ($R | map(select(.d == $dt))) as $te | {d: $dt, c85: ($te | cell(.m > 0.8499; $th; $a1)), c90: ($te | cell(.m > 0.8999; $th; $a1))}] as $F | def summ(f): ($F | map(f)) as $c | ($c | map(.n) | add) as $n | ($c | length) as $G | def one(h): (($c | map(h) | add) / $n) as $mu | [($mu * 1000000 | round / 100), (((($c | map((h - $mu * .n) | . * .) | add) | sqrt) / $n * (($G / ($G - 1)) | sqrt)) * 1000000 | round / 100)]; {n: $n, fit: one(.dx), icpt: one(.d0), light_only: one(.dx - .d0)}; if ($F | length) > 1 then {arm: "x2_abs_posthoc", grp: $R[0].grp, folds: ($F | length), c85: summ(.c85), c90: summ(.c90)} else empty end)[]' /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/prl959.jsonl
```

### 8. Ticket efficiency against green share

Efficiency = payout ÷ stake × product of leg asks. Check: 32 tickets; r(green share, log efficiency) +0.457; r(red share) −0.411; r(leg count) −0.023; terciles of green share 0.00 / 0.11 / 0.26 give efficiency 0.43 / 0.42 / 0.76.

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-657_scripts/j657b.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-685_scripts/pl685.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-685_scripts/tickets.jsonl | jq -n -c 'reduce inputs as $r ({L: {}, P: [], T: {}}; if ($r | has("h10")) then .L[($r.t + ":" + $r.sd)] = (if $r.n10 > 9 then (if ($r.h5 == 5 and $r.h10 == 10 and ($r.h20 / $r.n20) > 0.9499) then 2 elif (9 > $r.h10 or 4 > $r.h5) then 0 else 1 end) else null end) elif ($r | has("mnow")) then .P += [$r] elif ($r | has("stake")) then .T[$r.tk] = $r else . end) | . as $S | [$S.P | group_by(.tk)[] | . as $g | $S.T[$g[0].tk] as $t | select($t != null and $t.stake > 0 and $t.pay > 0) | ($g | map(select(.a != null and .a > 0))) as $q | ($q | map($S.L[(.m + ":" + .s)]) | map(select(. != null))) as $lt | select(($lt | length) > 4 and ($q | length) == $t.nl) | {tk: $g[0].tk, d: $g[0].d, nl: ($q | length), lt: ($lt | length), gs: (($lt | map(select(. == 2)) | length) / ($lt | length)), rs: (($lt | map(select(. == 0)) | length) / ($lt | length)), le: ((($t.pay / $t.stake) | log) + ($q | map(.a | log) | add)), lm: (($t.pay / $t.stake) | log)}] | def cr(f; g): . as $P | length as $n | ((map(f) | add) / $n) as $mx | ((map(g) | add) / $n) as $my | (((map((f - $mx) * (g - $my)) | add) / (((map((f - $mx) * (f - $mx)) | add) * (map((g - $my) * (g - $my)) | add)) | sqrt)) * 1000 | round / 1000); {tickets: length, r_green_eff: cr(.gs; .le), r_red_eff: cr(.rs; .le), r_nl_eff: cr(.nl; .le), r_green_nl: cr(.gs; .nl), mean_gs: ((map(.gs) | add) / length), mean_le: ((map(.le) | add) / length), terc: (sort_by(.gs) | . as $s | ((length / 3) | floor) as $k | [$s[0:$k], $s[$k:(2 * $k)], $s[(2 * $k):]] | map({n: length, gs: ((map(.gs) | add) / length * 100 | round / 100), le: ((map(.le) | add) / length * 100 | round / 100), nl: ((map(.nl) | add) / length | round), eff: (((map(.le) | add) / length) | exp | . * 100 | round / 100)}))}'
```

By date (same join). Check: 21 of the 32 tickets are from Dec 3 (green share 0.07, efficiency 0.42); Dec 8, 10, 12 and 16 give 0.73–0.97; no ticket has an in-play leg. A variant that correlated within in-play and pregame subsets stopped on a zero divisor and gave no output.

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-657_scripts/j657b.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-685_scripts/pl685.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-685_scripts/tickets.jsonl | jq -n -c 'reduce inputs as $r ({L: {}, P: [], T: {}}; if ($r | has("h10")) then .L[($r.t + ":" + $r.sd)] = (if $r.n10 > 9 then (if ($r.h5 == 5 and $r.h10 == 10 and ($r.h20 / $r.n20) > 0.9499) then 2 elif (9 > $r.h10 or 4 > $r.h5) then 0 else 1 end) else null end) elif ($r | has("mnow")) then .P += [$r] elif ($r | has("stake")) then .T[$r.tk] = $r else . end) | . as $S | [$S.P | group_by(.tk)[] | . as $g | $S.T[$g[0].tk] as $t | select($t != null and $t.stake > 0 and $t.pay > 0) | ($g | map(select(.a != null and .a > 0))) as $q | ($q | map($S.L[(.m + ":" + .s)]) | map(select(. != null))) as $lt | select(($lt | length) > 4 and ($q | length) == $t.nl) | {d: $g[0].d, nl: ($q | length), ls: (($q | map(select(.live == true)) | length) / ($q | length)), gs: (($lt | map(select(. == 2)) | length) / ($lt | length)), le: ((($t.pay / $t.stake) | log) + ($q | map(.a | log) | add))}] | {tickets: length, live_tickets: (map(select(.ls > 0)) | length), by_date: (group_by(.d) | map({d: .[0].d, n: length, gs: ((map(.gs) | add) / length * 100 | round / 100), live: ((map(.ls) | add) / length * 100 | round / 100), nl: ((map(.nl) | add) / length | round), eff: (((map(.le) | add) / length) | exp | . * 100 | round / 100)}))}'
```

Filter audit (fork). Check: 205 tickets have priced legs and a payout; 56 have a complete leg list; 102 have 5 or more lit legs; 32 pass both. Of 103 tickets dated after Dec 16, 3 have a complete leg list and none passes.

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-657_scripts/j657b.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-685_scripts/pl685.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-685_scripts/tickets.jsonl | jq -n -c 'reduce inputs as $r ({L: {}, P: [], T: {}}; if ($r | has("h10")) then .L[($r.t + ":" + $r.sd)] = (if $r.n10 > 9 then 1 else null end) elif ($r | has("mnow")) then .P += [$r] elif ($r | has("stake")) then .T[$r.tk] = $r else . end) | . as $S | [$S.P | group_by(.tk)[] | . as $g | $S.T[$g[0].tk] as $t | {d: $g[0].d, pay_ok: ($t != null and $t.stake > 0 and $t.pay > 0), full: ($t != null and (($g | map(select(.a != null and .a > 0)) | length) == $t.nl)), lit: (($g | map(select($S.L[(.m + ":" + .s)] != null)) | length) > 4)}] | {tickets: length, pay_ok: (map(select(.pay_ok)) | length), full: (map(select(.full)) | length), lit5: (map(select(.lit)) | length), kept: (map(select(.full and .lit and .pay_ok)) | length), late: (map(select(.d > "2026-12-16")) | {n: length, pay_ok: (map(select(.pay_ok)) | length), full: (map(select(.full)) | length), lit5: (map(select(.lit)) | length), full_lit: (map(select(.full and .lit)) | length)})}'
```

### 9. Sixteen-leg replay by mid, by light key and by green tie-break (j657a)

Greedy pick per slate: sort by the key, descending; one leg per player; at most three per game; stop at 16.

Check: 18 slates, 219 picks. Mid 209 hits (10 perfect slates); light key 213 (14); green first 213 (14). Dec 26: 14 of 16 for all three. Dec 3–16: 117 / 120 / 120 of 122. Dec 17–25: 78 / 79 / 79 of 81.

```
jq -s -c 'def pick(k): sort_by(k) | reverse | reduce .[] as $r ({sel: [], pl: {}, gm: {}}; if ((.sel | length) > 15 or .pl[$r.unit] != null or ((.gm[$r.g] // 0) > 2)) then . else (.sel += [$r] | .pl[$r.unit] = 1 | .gm[$r.g] = ((.gm[$r.g] // 0) + 1)) end) | .sel; def rt(a): (if a != null and a[1] > 0 then (a[0] / a[1]) else -1 end); def sm: {n: length, h: (map(.y) | add), mm: (map(.m) | add)}; def tot(f): {n: (map(f | .n) | add), h: (map(f | .h) | add), perfect: (map(select((f | .h) == (f | .n))) | length), mm: ((map(f | .mm) | add) / (map(f | .n) | add) * 1000 | round / 1000)}; map(select(.a1 != null and .b1 != null and (.a1 - .b1) < 0.0501 and .y != null and .unit != null) | . + {m: ((.a1 + .b1) / 2)}) | group_by(.d) | map({d: .[0].d, mid: (pick([.m, .a1]) | sm), s1: (pick([rt(.l20), rt(.l10), rt(.l5), .m]) | sm), grn: (pick([(if .light == "green" then 1 else 0 end), .m]) | sm)}) | {slates: length, all: {mid: tot(.mid), s1: tot(.s1), grn: tot(.grn)}, d26: (map(select(.d == "2026-12-26")) | {mid: tot(.mid), s1: tot(.s1), grn: tot(.grn)}), d03_16: (map(select("2026-12-17" > .d)) | {slates: length, mid: tot(.mid), s1: tot(.s1), grn: tot(.grn)}), d17_25: (map(select(.d > "2026-12-16" and "2026-12-26" > .d)) | {slates: length, mid: tot(.mid), s1: tot(.s1), grn: tot(.grn)})}' /workspace/master-betting/research/claude_architect/reports/CLA-657_scripts/j657a.jsonl
```

Short-history check (fork; see defect 1). Check: 401 of 13,587 tight legs carry light counts but fewer than 10 prior games; the light key above picked 10 of them (9 hit). With the 10-game rule the light key scores 214 of 219, 15 perfect slates; Dec 3–16 121 of 122; Dec 17–25 79 of 81; Dec 26 14 of 16.

```
jq -s -c 'def pick(k): sort_by(k) | reverse | reduce .[] as $r ({sel: [], pl: {}, gm: {}}; if ((.sel | length) > 15 or .pl[$r.unit] != null or ((.gm[$r.g] // 0) > 2)) then . else (.sel += [$r] | .pl[$r.unit] = 1 | .gm[$r.g] = ((.gm[$r.g] // 0) + 1)) end) | .sel; def rt(a): (if a != null and a[1] > 0 then (a[0] / a[1]) else -1 end); def ok: (.l10 != null and .l10[1] > 9); def rt2(a): (if ok and a != null and a[1] > 0 then (a[0] / a[1]) else -1 end); map(select(.a1 != null and .b1 != null and (.a1 - .b1) < 0.0501 and .y != null and .unit != null) | . + {m: ((.a1 + .b1) / 2)}) | {tight: length, short_hist: (map(select(.l20 != null and (ok | not))) | length), no_l20: (map(select(.l20 == null)) | length), light_null_with_l20: (map(select(.light == null and .l20 != null)) | length), s1_orig: (group_by(.d) | map(pick([rt(.l20), rt(.l10), rt(.l5), .m])) | {n: (map(length) | add), h: (map(map(.y) | add) | add), short_picked: (map(map(select(ok | not)) | length) | add), short_hits: (map(map(select(ok | not) | .y) | add // 0) | add)}), s1_min10: (group_by(.d) | map(pick([rt2(.l20), rt2(.l10), rt2(.l5), .m])) | {n: (map(length) | add), h: (map(map(.y) | add) | add), perfect: (map(select((map(.y) | add) == length)) | length), d26: (map(select(.[0].d == "2026-12-26")) | map([length, (map(.y) | add)])), early: (map(select("2026-12-17" > .[0].d)) | [(map(length) | add), (map(map(.y) | add) | add)]), late: (map(select(.[0].d > "2026-12-16" and "2026-12-26" > .[0].d)) | [(map(length) | add), (map(map(.y) | add) | add)])})}' /workspace/master-betting/research/claude_architect/reports/CLA-657_scripts/j657a.jsonl
```

### 10. Sixteen-leg replay with the price-relative light (prl959, NBA, from Dec 12)

Check: 10 slates, 145 picks. Mid 138; drop PR 137; PG first 139 (mean mid 0.953); PR first 138 (0.952).

```
jq -s -c 'def pick(k): sort_by(k) | reverse | reduce .[] as $r ({sel: [], pl: {}, gm: {}}; if ((.sel | length) > 15 or .pl[$r.u] != null or ((.gm[$r.g] // 0) > 2)) then . else (.sel += [$r] | .pl[$r.u] = 1 | .gm[$r.g] = ((.gm[$r.g] // 0) + 1)) end) | .sel; def sm: {n: length, h: (map(.y) | add), mm: (map(.m) | add)}; def tot(f): {n: (map(f | .n) | add), h: (map(f | .h) | add), perfect: (map(select((f | .h) == (f | .n))) | length), mm: ((map(f | .mm) | add) / (map(f | .n) | add) * 1000 | round / 1000)}; map(select(.s == "nba") | . + {x: (if .pn > 2 then (.sg * .ps / (.pn + 5)) else null end)} | . + {bk: (if .x == null then "NH" elif .x > 0.0299 then "PG" elif (0 - 0.0299) > .x then "PR" else "PN" end)}) | map(select(.d > "2026-12-11")) | group_by(.d) | map({d: .[0].d, mid: (pick([.m, .a]) | sm), nopr: (pick([(if .bk == "PR" then 0 else 1 end), .m, .a]) | sm), pgfirst: (pick([(if .bk == "PG" then 1 else 0 end), .m, .a]) | sm), prfirst: (pick([(if .bk == "PR" then 1 else 0 end), .m, .a]) | sm)}) | {slates: length, first: .[0].d, mid: tot(.mid), nopr: tot(.nopr), pgfirst: tot(.pgfirst), prfirst: tot(.prfirst)}' /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/prl959.jsonl
```

### 11. Tie-break sensitivity of the mid control (j657a)

Eight orders for legs tied on the mid. Check [picks, hits, perfect slates]: higher ask 219/209/10; lower ask 209/10; ticker 209/10; ticker reversed 210/11; name 212/12; name reversed 211/11; model 211/11; quote time 210/10. Range 209–212.

```
jq -s -c 'def pick(k): sort_by(k) | reverse | reduce .[] as $r ({sel: [], pl: {}, gm: {}}; if ((.sel | length) > 15 or .pl[$r.unit] != null or ((.gm[$r.g] // 0) > 2)) then . else (.sel += [$r] | .pl[$r.unit] = 1 | .gm[$r.g] = ((.gm[$r.g] // 0) + 1)) end) | .sel; def sm: {n: length, h: (map(.y) | add)}; def tot(f): [(map(f | .n) | add), (map(f | .h) | add), (map(select((f | .h) == (f | .n))) | length)]; map(select(.a1 != null and .b1 != null and (.a1 - .b1) < 0.0501 and .y != null and .unit != null) | . + {m: ((.a1 + .b1) / 2)}) | group_by(.d) | map({k1: (pick([.m, .a1]) | sm), k2: (pick([.m, (0 - .a1)]) | sm), k3: (pick([.m, .l]) | sm), k4: (pick([.m, (.l | explode | reverse | implode)]) | sm), k5: (pick([.m, .unit]) | sm), k6: (pick([.m, (.unit | explode | reverse | implode)]) | sm), k7: (pick([.m, .mp1]) | sm), k8: (pick([.m, (0 - .t1)]) | sm)}) | {mid_then_ask_hi: tot(.k1), mid_then_ask_lo: tot(.k2), mid_then_ticker: tot(.k3), mid_then_ticker_rev: tot(.k4), mid_then_name: tot(.k5), mid_then_name_rev: tot(.k6), mid_then_model: tot(.k7), mid_then_quote_time: tot(.k8)}' /workspace/master-betting/research/claude_architect/reports/CLA-657_scripts/j657a.jsonl
```

### 12. NCAAB totals panel → `tot959.jsonl`

Team pairs come from the game code (characters after the 7-character date) and the moneyline or spread team tokens seen for that game. Each game's over-oriented residual is credited to both teams.

Check: 6,707 rows, 691 games, 372 team labels; 4 of 695 total games have no team token and are dropped (5 legs); no game gives two different splits; `tA + tB` equals the game code on every row. History coverage: both teams 993 rows, one team 1,167, neither 4,547.

```
jq -s -c 'def tk: (.l | split(":")[0]); def toks: (tk | split("-")); map(select(.y != null and .w < 5.01 and .m != null and .s == "ncaab")) as $A | ($A | map(select(.cls == "ml" or .cls == "spread_no" or .cls == "spread_yes")) | reduce .[] as $r ({}; .[$r.g] = ((.[$r.g] // []) + [($r | toks[2] | gsub("[0-9]"; ""))] | unique))) as $TM | ($A | map(select(.cls == "total_no" or .cls == "total_yes") | . as $r | ($r.g[7:]) as $gs | ($TM[$r.g] // []) as $c | ([$c[] | select(. as $t | $gs | startswith($t)) | [., $gs[(. | length):]]] + [$c[] | select(. as $t | $gs | endswith($t)) | [$gs[0:(($gs | length) - (. | length))], .]]) as $pairs | select(($pairs | length) > 0) | $r + {tA: $pairs[0][0], tB: $pairs[0][1], sg: (if $r.side == "yes" then 1 else -1 end)})) as $L | ($L | group_by(.g) | map((unique_by(tk)) as $q | {g: .[0].g, d: .[0].d, tA: .[0].tA, tB: .[0].tB, E: (($q | map(.sg * (.y - .m)) | add) / ($q | length))})) as $G | ([$G[] | {t: .tA, g, d, E}, {t: .tB, g, d, E}] | group_by(.t) | map(sort_by(.d) | . as $a | reduce range(0; length) as $i ({sum: 0, n: 0, out: []}; .out += [{k: ($a[$i].t + "|" + $a[$i].g), ps: .sum, pn: .n}] | .sum += $a[$i].E | .n += 1) | .out) | add | reduce .[] as $r ({}; .[$r.k] = [$r.ps, $r.pn])) as $T | $L[] | ($T[(.tA + "|" + .g)]) as $pa | ($T[(.tB + "|" + .g)]) as $pb | {l, cls, d, g, side, tA, tB, m, a: .a1, y, sg, psA: $pa[0], pnA: $pa[1], psB: $pb[0], pnB: $pb[1]}' /workspace/master-betting/research/claude_architect/reports/CLA-781_scripts/g781.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/tot959.jsonl
```

### 13. Totals bucket cells at mid ≥ 0.90 (tot959)

x = side sign × mean of the available team histories. Check: total NO PG 95 legs 96.8% vs 93.0 (+3.8, SE 3.6); PN −1.8 (3.0); PR −0.4 (3.7); total YES PG +0.2 (2.7); PR +0.5 (2.7).

```
jq -s -c 'map(. + {pa: (if .pnA > 2 then (.psA / (.pnA + 5)) else null end), pb: (if .pnB > 2 then (.psB / (.pnB + 5)) else null end)} | . + {x: (if .pa != null and .pb != null then (.sg * (.pa + .pb) / 2) elif .pa != null then (.sg * .pa) elif .pb != null then (.sg * .pb) else null end)} | . + {bk: (if .x == null then "NH" elif .x > 0.0299 then "PG" elif (0 - 0.0299) > .x then "PR" else "PN" end)}) | {rows: length, games: (map(.g) | unique | length), dates: (map(.d) | unique | length), cells: (map(select(.m > 0.8999)) | group_by(.cls + "|" + .bk) | map(. as $R | length as $n | ((map(.y) | add) / $n) as $h | ((map(.m) | add) / $n) as $mm | (group_by(.d) | map({n: length, e: (map(.y - .m) | add)})) as $dd | ($dd | length) as $G | {k: (.[0].cls + "|" + .[0].bk), n: $n, hit: ($h * 1000 | round / 10), mid: ($mm * 1000 | round / 10), gap: (($h - $mm) * 1000 | round / 10), se: ((($dd | map((.e - ($h - $mm) * .n) | . * .) | add) | sqrt) / $n * (if $G > 1 then (($G / ($G - 1)) | sqrt) else 1 end) * 1000 | round / 10), dates: $G}))}' /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/tot959.jsonl
```

### 14. Totals walk-forward with intercept-only control (tot959)

Check at 90c+ (`light_only`): all totals +2.41 (2.43), 614 legs, 5 folds from Dec 18; total NO −2.06 (2.81), 2 folds; total YES +1.76 (1.71), 3 folds. Slopes: all totals 9.81, 4.90, 3.71, 3.28, 4.65.

```
jq -s -c 'def sig: 1 / (1 + ((0 - .) | exp)); def lg: ((. / (1 - .)) | log); def fit($R): reduce range(0; 8) as $it ([0, 0]; . as $th | ($R | reduce .[] as $r ([0,0,0,0,0]; (($r.z + $th[0] + $th[1] * $r.x) | sig) as $p | ($p * (1 - $p)) as $w | [.[0] + ($r.y - $p), .[1] + ($r.y - $p) * $r.x, .[2] + $w, .[3] + $w * $r.x, .[4] + $w * $r.x * $r.x])) as $s | (($s[2] * $s[4]) - ($s[3] * $s[3])) as $det | if ($det | fabs) > 0.000001 then [$th[0] + (($s[4] * $s[0]) - ($s[3] * $s[1])) / $det, $th[1] + (($s[2] * $s[1]) - ($s[3] * $s[0])) / $det] else $th end); def fit1($R): reduce range(0; 8) as $it (0; . as $a | ($R | reduce .[] as $r ([0, 0]; (($r.z + $a) | sig) as $p | [.[0] + ($r.y - $p), .[1] + $p * (1 - $p)])) as $s | $a + $s[0] / $s[1]); def cell(f; $th; $a1): map(select(f)) | {n: length, dx: (map((((.z + $th[0] + $th[1] * .x) | sig) - .y) as $e1 | (.m - .y) as $e0 | ($e1 * $e1 - $e0 * $e0)) | add // 0), d0: (map((((.z + $a1) | sig) - .y) as $e1 | (.m - .y) as $e0 | ($e1 * $e1 - $e0 * $e0)) | add // 0)}; map(select(.m > 0.7999 and 0.9951 > .m) | . + {pa: (if .pnA > 2 then (.psA / (.pnA + 5)) else null end), pb: (if .pnB > 2 then (.psB / (.pnB + 5)) else null end)} | {d, y, m, cls, z: (.m | lg), x: (if .pa != null and .pb != null then (.sg * (.pa + .pb) / 2) elif .pa != null then (.sg * .pa) elif .pb != null then (.sg * .pb) else 0 end)} | (. + {grp: .cls}), (. + {grp: "total_all"})) | group_by(.grp) | map(. as $R | ($R | map(.d) | unique) as $D | [range(5; $D | length) as $i | $D[$i] as $dt | ($R | map(select($dt > .d))) as $tr | select(($tr | map(select(.x != 0)) | length) > 300) | fit($tr) as $th | fit1($tr) as $a1 | ($R | map(select(.d == $dt))) as $te | {d: $dt, b: $th[1], c85: ($te | cell(.m > 0.8499; $th; $a1)), c90: ($te | cell(.m > 0.8999; $th; $a1))}] as $F | def summ(f): ($F | map(f)) as $c | ($c | map(.n) | add) as $n | ($c | length) as $G | def one(h): (($c | map(h) | add) / $n) as $mu | [($mu * 1000000 | round / 100), (((($c | map((h - $mu * .n) | . * .) | add) | sqrt) / $n * (($G / ($G - 1)) | sqrt)) * 1000000 | round / 100)]; {n: $n, fit: one(.dx), icpt: one(.d0), light_only: one(.dx - .d0)}; if ($F | length) > 1 then {grp: $R[0].grp, folds: ($F | length), first: $F[0].d, b: ($F | map(.b * 100 | round / 100)), c85: summ(.c85), c90: summ(.c90)} else {grp: $R[0].grp, folds: ($F | length)} end)[]' /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/tot959.jsonl
```

### 15. Placed protected floors by bucket (ge959 + j657b)

History key: `nba|` + series token with `PROT` removed + `|` + player token, summed over games dated before the placement date. Phase rule from the CLA-657 README: `inp` false = unstamped; `inp` true and `hz < 0` = in game; otherwise pregame. A first version split on `inp` alone, which is the unstamped flag and not the phase; its pregame row is void.

Check: 346 legs on Dec 21, 22 and 25 (252 pregame, 38 in game, 56 unstamped). All phases: NH 48 of 64 (75.0%, ask 85.9c); PG 82 of 103 (79.6%, 86.9c); PN 86 of 101 (85.1%, 88.1c); PR 71 of 78 (91.0%, 86.9c). Pregame: PG 61 of 81 (75.3%); PR 55 of 59 (93.2%). Pregame at 90c+: PG 28 of 33; PN 33 of 37; PR 18 of 19; NH 9 of 12. By date, PG and PR: Dec 21 62 of 82 and 55 of 59; Dec 22 7 of 7 and 4 of 4; Dec 25 13 of 14 and 12 of 15.

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/ge959.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-657_scripts/j657b.jsonl | jq -n -c 'reduce inputs as $r ({G: {}, P: []}; if ($r | has("E")) then .G[$r.k] = ((.G[$r.k] // []) + [[$r.d, $r.E]]) elif ($r.pcls == "PROT_YES") then .P += [$r] else . end) | . as $S | [$S.P[] | . as $r | ($r.t | split("-")) as $tk | ("nba|" + ($tk[0] | gsub("PROT"; "")) + "|" + $tk[2]) as $k | ([($S.G[$k] // [])[] | select($r.d > .[0]) | .[1]]) as $h | $r + {pn: ($h | length), x: (if ($h | length) > 2 then (($h | add) / (($h | length) + 5)) else null end), ph: (if ($r.inp | not) then "unstamped" elif 0 > $r.hz then "ingame" else "pregame" end)}] | map(. + {bk: (if .x == null then "NH" elif .x > 0.0299 then "PG" elif (0 - 0.0299) > .x then "PR" else "PN" end)}) | def cells: group_by(.bk) | map({bk: .[0].bk, n: length, h: (map(.y) | add), hit: ((map(.y) | add) / length * 1000 | round / 10), ask: ((map(.a) | add) / length * 1000 | round / 10), games: (map(.gk) | unique | length)}); {phase: (group_by(.ph) | map([.[0].ph, length])), pregame_all: (map(select(.ph == "pregame")) | cells), pregame_a90: (map(select(.ph == "pregame" and .a > 0.8999)) | cells), all_games: cells, by_date_pg_pr: (map(select(.bk == "PG" or .bk == "PR")) | group_by(.d + .bk) | map([.[0].d, .[0].bk, length, (map(.y) | add)]))}'
```

### 16. Two-season light map → `lightmap959.jsonl`

Fixed ladder: points 5–40 by 5, rebounds 2–14 by 2, assists 2–12 by 2. For each player-game with 20 earlier games played in the same season, count YES hits in the last 20 and last 10. A YES cell is kept when 15 or more of 20 hit; a NO cell when 5 or fewer did. All-Star event ids 401838140–401838143 are excluded. Ran in the background.

Check: 247 cells; season A 287,276 leg-cells, season B 5,706; pg927 season A runs 2025-10-21 to 2026-04-12 and season B 2026-10-20 to 2026-12-25.

```
jq -s -c 'def rungs: {pts: [5,10,15,20,25,30,35,40], reb: [2,4,6,8,10,12,14], ast: [2,4,6,8,10,12]}; map(select(.nostat != true and .min > 0 and ((.g > "401838139" and "401838144" > .g) | not))) | group_by(.s + "|" + .id) | reduce .[] as $grp ({}; ($grp | sort_by(.ts)) as $a | reduce range(20; $a | length) as $i (.; reduce ("pts", "reb", "ast") as $st (.; reduce (rungs[$st][]) as $r (.; ([$a[($i - 20):$i][] | (if .[$st] > ($r - 0.5) then 1 else 0 end)]) as $w | ($w | add) as $h20 | ($w[10:] | add) as $h10 | (if $a[$i][$st] > ($r - 0.5) then 1 else 0 end) as $y | (if $h20 > 14 then (($a[0].s + "|Y|" + $st + "|" + ($h10 | tostring) + "|" + ($h20 | tostring)) as $k | .[$k] = [((.[$k][0] // 0) + 1), ((.[$k][1] // 0) + $y)]) else . end) | (if 6 > $h20 then (($a[0].s + "|N|" + $st + "|" + ((10 - $h10) | tostring) + "|" + ((20 - $h20) | tostring)) as $k | .[$k] = [((.[$k][0] // 0) + 1), ((.[$k][1] // 0) + (1 - $y))]) else . end))))) | to_entries | map({k: .key, n: .value[0], h: .value[1]})[]' /workspace/master-betting/research/claude_architect/reports/CLA-927_scripts/pg927.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/lightmap959.jsonl
```

### 17. Light map summary and prior-season scoring on season B

Check: 20 of 20 → season A NO 98.9% (160,361), YES 96.2% (11,257); season B NO 99.0% (2,911), YES 96.9% (295). By L20 count in season A, NO: 73.8, 78.7, 83.6, 88.4, 93.9, 98.9 for 15 to 20. Season B Brier: raw L20 0.05564, raw L10 0.05698, season A map 0.05557, own cells 0.05201. Map calibration on B: predicted 93.4 → 93.2 (946), 98.7 → 98.9 (3,154), 87.5 → 90.0 (562).

```
jq -s -c 'map((.k | split("|")) as $p | {s: $p[0], sd: $p[1], st: $p[2], h10: ($p[3] | tonumber), h20: ($p[4] | tonumber), n, h}) as $R | ($R | map(select(.s == "A")) | reduce .[] as $r ({}; .[($r.sd + "|" + $r.st + "|" + ($r.h10 | tostring) + "|" + ($r.h20 | tostring))] = (($r.h + 1) / ($r.n + 2)))) as $MA | def br(p): (map((.h * (1 - p) * (1 - p)) + ((.n - .h) * p * p)) | add) / (map(.n) | add); def rate: ((map(.h) | add) / (map(.n) | add) * 1000 | round / 10); {seasons: ($R | group_by(.s) | map([.[0].s, (map(.n) | add), rate])), by_h20: ($R | group_by(.s + .sd + (.h20 | tostring)) | map([.[0].s, .[0].sd, .[0].h20, (map(.n) | add), rate])), top: ($R | map(select(.h10 == 10 and .h20 == 20)) | group_by(.s + .sd) | map([.[0].s, .[0].sd, (map(.n) | add), rate])), top_by_stat: ($R | map(select(.h10 == 10 and .h20 == 20)) | map([.s, .sd, .st, .n, (.h / .n * 1000 | round / 10)])), oos_B: ($R | map(select(.s == "B") | . + {p: ($MA[(.sd + "|" + .st + "|" + (.h10 | tostring) + "|" + (.h20 | tostring))] // (.h20 / 20))}) | {n: (map(.n) | add), brier_raw20: (br(.h20 / 20) * 100000 | round / 100000), brier_raw10: (br(.h10 / 10) * 100000 | round / 100000), brier_mapA: (br(.p) * 100000 | round / 100000), brier_own_cells: (br(.h / .n) * 100000 | round / 100000), cal: (group_by((.p * 20) | floor) | map([(.[0].p * 20 | floor / 20), (map(.n) | add), ((map(.p * .n) | add) / (map(.n) | add) * 1000 | round / 10), rate]))})}' /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/lightmap959.jsonl
```

### 18. Season A map applied to quoted 2026-27 legs (lightmap959 + j657a)

Legs: tight quote, points, rebounds or assists, full L10 and L20 windows, 15 or more of 20 on the leg's side. Check: 6,475 legs, hit 85.4%, mid 84.6, map 85.8, raw L20 87.8; Brier mid 0.11967, map 0.12367, raw 0.12419. At mid ≥ 0.90: 1,997 legs, hit 93.9%, mid 93.3, map 91.4; Brier 0.05715 / 0.06085 / 0.06006. 20 of 20: 725 legs hit 91.9%, mid 92.0, map 97.9 (YES 217 legs 91.2%; NO 508 legs 92.1%). Map band 0.95+: 645 legs hit 91.5% against a map of 98.3 and a mid of 91.8.

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-959_scripts/lightmap959.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-657_scripts/j657a.jsonl | jq -n -c 'reduce inputs as $r ({M: {}, L: []}; if ($r | has("k")) then (if ($r.k | startswith("A|")) then .M[$r.k[2:]] = (($r.h + 1) / ($r.n + 2)) else . end) elif ($r | has("l20")) then .L += [$r] else . end) | . as $S | [$S.L[] | select(.a1 != null and .b1 != null and (.a1 - .b1) < 0.0501 and .y != null and .l20 != null and .l10 != null and .l20[1] == 20 and .l10[1] == 10 and .l20[0] > 14 and (.stat == "pts" or .stat == "reb" or .stat == "ast")) | ((if (.l | endswith(":yes")) then "Y" else "N" end) + "|" + .stat + "|" + (.l10[0] | tostring) + "|" + (.l20[0] | tostring)) as $k | select($S.M[$k] != null) | {d, y, m: ((.a1 + .b1) / 2), p: $S.M[$k], r: (.l20[0] / 20), sd: (if (.l | endswith(":yes")) then "Y" else "N" end), top: (.l20[0] == 20)}] | def sc: {n: length, hit: ((map(.y) | add) / length * 1000 | round / 10), mid: ((map(.m) | add) / length * 1000 | round / 10), map_prior: ((map(.p) | add) / length * 1000 | round / 10), raw20: ((map(.r) | add) / length * 1000 | round / 10), brier_mid: ((map((.m - .y) | . * .) | add) / length * 100000 | round / 100000), brier_map: ((map((.p - .y) | . * .) | add) / length * 100000 | round / 100000), brier_raw: ((map((.r - .y) | . * .) | add) / length * 100000 | round / 100000)}; {all: sc, m90: (map(select(.m > 0.8999)) | sc), top20: (map(select(.top)) | sc), top20_yes: (map(select(.top and .sd == "Y")) | sc), top20_no: (map(select(.top and .sd == "N")) | sc), by_map_band: (group_by((.p * 20) | floor) | map({lo: (.[0].p * 20 | floor / 20)} + sc))}'
```

## Desk-check results (fork)

Measured against the saved extracts with read-only inline jq.

1. **Light key ranks short-history legs.** Program 9's `rt` scores a leg with 3-for-3 as 100%, although the CLA-193 rule gives a light only after 10 prior games. 401 tight legs are affected and 10 were picked. With the rule applied the light key scores 214 of 219 instead of 213 (15 perfect slates instead of 14; Dec 3–16 121 of 122 instead of 120). Dec 26 and Dec 17–25 are unchanged.
2. **Ticket-efficiency sample is early December only.** The complete-leg-list filter keeps 56 of 205 tickets and 3 of the 103 dated after Dec 16; none of those 3 has 5 lit legs. All 32 scored tickets are from Dec 3–16, so the correlation says nothing about the `*PROT`-heavy tickets of Dec 21–26.
3. **Bucket cut is 0.0299, not 0.03.** At most 13 of 23,319 legs (all mids) sit between the two values. No cell changes by more than that.
4. **`NH` is coded x = 0 in the walk-forward fits,** so no-history legs share the intercept with `PN` legs. Not a defect in the numbers; the cells in program 5 keep them apart.
5. **Checked and clean:** every `l` in `prl959.jsonl` is unique and no ticker appears on both sides, so `unique_by` on the ticker changes nothing; no unit has two games on one date, so the string sort on `d` is a strict order; token counts are 4 for every prop and 3 for every NCAAB leg; no NCAAB moneyline team token holds a digit; the totals team split is unambiguous in all 691 games; `pg927.jsonl` has no row after Dec 25.

## Port

`cla959_prl_shadow.py` follows the definitions above. It adds `history_before` for legs whose own game is not settled, which the jq stages did not need. Run `python3 cla959_prl_shadow.py --selftest` first; the expected values in the self-test were worked by hand from the jq definitions.
