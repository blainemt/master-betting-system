# CLA-604 scripts: NBA-03 live and sharp-market integration

Written 2026-12-28 by Claude Architect worker 5. Every program below ran inline as one-line `jq` (the parallel runner refuses `python3`, `duckdb` and `jq -f`). Paths are relative to `/workspace/master-betting`. No SQLite database was opened. All inputs end on or before 2026-12-26; nothing from Dec 27 onward was read.

## Files

| File | Rows | What it is |
|---|---:|---|
| `ast_fl.jsonl` | 2,304 | NBA assists legs from `CLA-090_scripts/legs_fl.jsonl` (first, previous and last pregame Kalshi quote with spread ≤ 5c, result), Dec 3–25 |
| `ast_res.jsonl` | 3,324 lines | `{tk, res}` for settled `KXNBAAST` tickers from `research/forward_tracker/results.jsonl` |
| `ast_rx.jsonl` | 2,868 | Assists rows of `CLA-114_scripts/rx.jsonl` (ESPN status event × Kalshi leg: pre-news mid `m0`, first post `m1`, last pregame `mL`, relation `rel` own/team/opp, class `cls`) |
| `ph604.jsonl` | 7,578 | Per player-game H1/H2 split from `CLA-140_scripts/ev140.jsonl`: on-floor seconds `s1`/`s2`, teammate on-floor attempts and makes by half and type (`1Ra`, `23m`, …), assists by half `A1`/`A2`, team halftime margin `mg1` |
| `f604.jsonl` | 3,965 | Strictly-prior features per player-game (8+ earlier games): `m20` assists mean, `mn20` minutes mean, `sh20` assists per on-floor teammate make, plus the H1 state (`a1`, `m1`, `tm1` teammate makes, `tx1` expected teammate makes at fixed FG% by type, `ta1`, `mg1`) and realised `a2`, `m2`, `ast` |

Checks: `ph604` assists by half sum to the box on 7,543 of 7,578 rows, and the two halves' minutes are within one minute of the box on 7,542. `mg1` matches the CLA-075 quarter scores (game 401909088: BOS 58–45 at half, so +13).

Fixed FG% constants in `tx1` (3: 0.351, layup/dunk 0.628, other two 0.443, putback 0.570) are whole-season on-floor rates from the CLA-140 README. This is a small look-ahead in one diagnostic arm, which lost anyway.

## Programs (as run)

P1 `ph604.jsonl` (per-half lineup credit; CLA-140 lineup logic with half keys):

```
jq -c 'def pend($p): if $p <= 4 then $p * 720 else 2880 + ($p - 4) * 300 end; . as $g | ($g.teams | map(select(.ha == "home"))[0]) as $H | ($g.teams | map(select(.ha == "away"))[0]) as $A | (reduce $g.box[] as $b ({}; .[$b.id] = $b.t)) as $TM | (reduce ($g.box[] | select(.s == true)) as $b ({}; .[$b.id] = 1)) as $ST | (reduce ($g.ev[] | select(.[1] <= 2 and .[7] == 1 and .[2] != null)) as $e ({}; .[$e[2]] += (if $e[6] == 0 then 1 elif $e[8] == "3" then 3 else 2 end))) as $P1 | (reduce $g.ev[] as $e ({}; ($e[1] | tostring) as $p | if $e[3] == 1 then ((if $e[4] != null and .[$p][$e[4]] == null then .[$p][$e[4]] = "in" else . end) | (if $e[5] != null and .[$p][$e[5]] == null then .[$p][$e[5]] = "on" else . end)) elif $e[3] == 0 then ((if $e[4] != null and .[$p][$e[4]] == null then .[$p][$e[4]] = "on" else . end) | (if $e[5] != null and .[$p][$e[5]] == null then .[$p][$e[5]] = "on" else . end)) else . end)) as $FA | def credit($dt): if $dt <= 0 then . else ((if .p <= 2 then "1" else "2" end) as $h | reduce (.on | keys[]) as $k (.; .sec[$k + "_" + $h] += $dt)) end; (reduce $g.ev[] as $e ({p: 1, t: 0, on: $ST, sec: {}, c: {}}; (if $e[1] != .p then (credit(pend(.p) - .t) | .t = pend(.p) | ($FA[($e[1] | tostring)] // {}) as $fa | (.on | keys) as $prev | ([$fa | to_entries[] | select(.value == "on") | .key]) as $s0 | (reduce ($H.tid, $A.tid) as $tid ($s0; ([.[] | select($TM[.] == $tid)] | length) as $n | if $n < 5 then . + ([$prev[] | select($TM[.] == $tid and $fa[.] == null)] | .[0:(5 - $n)]) else . end)) as $s1 | .on = (reduce $s1[] as $x ({}; .[$x] = 1)) | .p = $e[1]) else . end) | credit($e[0] - .t) | (if $e[0] > .t then .t = $e[0] else . end) | (if $e[6] == 1 and $e[2] != null then (if $e[1] <= 2 then "1" else "2" end) as $h2 | ($e[8]) as $ty | (reduce (.on | keys[] | select($TM[.] == $e[2] and . != $e[4])) as $k (.; .c[$k][$h2 + $ty + "a"] += 1 | (if $e[7] == 1 then .c[$k][$h2 + $ty + "m"] += 1 else . end))) | (if $e[9] == 1 and $e[5] != null then .c[$e[5]]["A" + $h2] += 1 else . end) else . end) | (if $e[3] == 1 then ((if $e[5] != null then del(.on[$e[5]]) else . end) | (if $e[4] != null then .on[$e[4]] = 1 else . end)) else . end))) as $S0 | ($S0 | credit(pend(.p) - .t)) as $S | $g.box[] | select(.min > 0) | . as $b | (if $b.t == $H.tid then $A.tid else $H.tid end) as $ot | {g: $g.id, d: (($g.date[0:16] + ":00Z") | fromdateiso8601 - 28800 | todate | .[0:10]), id: $b.id, n: $b.n, t: (if $b.t == $H.tid then $H.a else $A.a end), st: $b.s, min: $b.min, ast: $b.ast, s1: ($S.sec[$b.id + "_1"] // 0), s2: ($S.sec[$b.id + "_2"] // 0), mg1: (($P1[$b.t] // 0) - ($P1[$ot] // 0)), c: ($S.c[$b.id] // {})}' research/claude_architect/reports/CLA-140_scripts/ev140.jsonl > research/claude_architect/reports/CLA-604_scripts/ph604.jsonl
```

P2 `f604.jsonl` (date-grouped expanding state; a row sees only earlier dates):

```
jq -s -c 'def tmk($c): [($c | to_entries[] | select(.key | test("^[12][3RMP]m")) | .value)] | add // 0; def tat($c; $h): [($c | to_entries[] | select(.key | test("^" + $h + "[3RMP]a")) | .value)] | add // 0; def txp($c; $h): (($c[$h + "3a"] // 0) * 0.351) + (($c[$h + "Ra"] // 0) * 0.628) + (($c[$h + "Ma"] // 0) * 0.443) + (($c[$h + "Pa"] // 0) * 0.570); def tmh($c; $h): [($c | to_entries[] | select(.key | test("^" + $h + "[3RMP]m")) | .value)] | add // 0; sort_by(.d) | group_by(.d) | reduce .[] as $day ({H: {}, out: []}; . as $st | (reduce $day[] as $r ([]; . + [($st.H[$r.id] // []) as $h | ($h | length) as $n | if $n >= 8 then {g: $r.g, d: $r.d, id: $r.id, n: $r.n, t: $r.t, st: $r.st, ast: $r.ast, min: $r.min, a1: ($r.c.A1 // 0), a2: ($r.c.A2 // 0), m1: ($r.s1/60), m2: ($r.s2/60), mg1: $r.mg1, tm1: tmh($r.c; "1"), tx1: txp($r.c; "1"), ta1: tat($r.c; "1"), n20: $n, m20: ($h | map(.ast) | add / $n), mn20: ($h | map(.min) | add / $n), sh20: (($h | map(.ast) | add) / ((($h | map(tmk(.c)) | add) // 0) + 1)), h1m20: ($h | map(.s1/60) | add / $n), h1a20: ($h | map(.c.A1 // 0) | add / $n)} else empty end])) as $rows | .out += $rows | reduce $day[] as $r (.; .H[$r.id] = ((.H[$r.id] // []) + [{ast: $r.ast, min: $r.min, s1: $r.s1, c: $r.c}] | .[-20:]))) | .out[]' research/claude_architect/reports/CLA-604_scripts/ph604.jsonl > research/claude_architect/reports/CLA-604_scripts/f604.jsonl
```

P3 halftime arms (train dates < 2026-11-18, test ≥ 2026-12-01; w chosen on train only). Report section 6.1.

```
jq -s -r 'def r4: (. * 10000 | round) / 10000; def r5: (. * 100000 | round) / 100000; def pge($l; $n): if $n <= 0 then 1 else 1 - (reduce range(0; $n) as $i ({s: 0, t: ((0 - $l) | exp)}; .s += .t | .t = .t * $l / ($i + 1)) | .s) end; def B: (.mg1 | fabs) as $m | if $m < 10 then 1.049 elif $m < 18 then 0.93 else 0.766 end; def rate($arm; $w): (.m20 / .mn20) as $r0 | if $arm == 0 then $r0 elif $arm == 1 then ((1 - $w) * $r0 + $w * .a1 / .m1) elif $arm == 2 then ((1 - $w) * $r0 + $w * (.a1 * (.tx1 + 1) / (.tm1 + 1)) / .m1) else ((1 - $w) * $r0 + $w * .sh20 * .tx1 / .m1) end; def legs: . as $r | [2,4,6,8,10,12,14] | map(select(. > $r.a1 and . <= $r.a1 + 10)) | map({k: ., y: (if $r.ast >= . then 1 else 0 end), r: $r}); def pr($arm; $w): (.r | (rate($arm; $w) * (.mn20 / 2) * B)) as $l | pge($l; .k - .r.a1); def brier($arm; $w): map((pr($arm; $w) - .y) as $e | $e * $e) | add / length; map(select(.mn20 >= 20 and .m1 >= 4)) | (map(select(.d < "2026-11-18")) | map(legs[])) as $TR | (map(select(.d >= "2026-12-01")) | map(legs[])) as $TE | [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8] as $W | ([1,2,3] | map(. as $a | {arm: $a, w: ($W | map(. as $w | {w: $w, b: ($TR | brier($a; $w))}) | min_by(.b) | .w)})) as $best | ([{arm: 0, w: 0}] + $best) as $ARMS | (["train_legs", ($TR|length), "test_legs", ($TE|length)] | @tsv), ($ARMS | map("arm\(.arm) w=\(.w)") | join("  ")), ($TE | map(. + {p0: pr(0; 0)})) as $T | ([["all", $T], ["yes70_99", ($T | map(select(.p0 >= 0.70 and .p0 <= 0.99)))], ["yes85_99", ($T | map(select(.p0 >= 0.85 and .p0 <= 0.99)))], ["no_side_p0_01_30", ($T | map(select(.p0 >= 0.01 and .p0 <= 0.30)))]] | .[] | .[0] as $lab | .[1] as $S | ([$lab, ($S|length), ($S|map(.y)|add/length|r4), ($S|map(.p0)|add/length|r4)] + ($ARMS | map(. as $a | ($S | brier($a.arm; $a.w) | r5)))) | @tsv)' research/claude_architect/reports/CLA-604_scripts/f604.jsonl
```

Output: train 4,849 legs, test 7,813; chosen w: arm1 0, arm2 0, arm3 0.2. Test Brier all 0.06744 / 0.06744 / 0.06744 / 0.06768.

P4 negative-binomial dispersion grid, calibration bins and H1/H2 residual correlation (section 6.2): the P3 program with `pnb($l; $k; $n)` (recursive NB pmf, size κ) in place of `pge`, grid κ ∈ {3, 5, 8, 12, 20, 50, 1000}, κ picked on train (8), bins of width 0.05 with game-clustered SE, and `corr(a1 − m20·m1/mn20, a2 − λ2)` on the test rows.

P5 blowout factor and naive H1-pace arm (section 6.3): `pr(true)` = Poisson with B, `pr(false)` = B ≡ 1, `ext` = prior rate × (mn20 − m1) minute budget, `naive` = (a1/m1) × (mn20 − m1). Test rows only.

P6 Kalshi quote-move table (section 2). Cluster = Kalshi event code.

```
jq -s -r 'def r4: (. * 10000 | round) / 10000; def bk: (. * 1000 | round) as $m | if $m <= -20 then "1_fall2c+" elif $m < 20 then "2_flat" else "3_rise2c+" end; def gk: (.e | split("-")[1]); def stats: length as $n | (map(.hit)|add/$n) as $h | (map(.hit - .fm)|add/$n) as $rf | (map(.hit - .lm)|add/$n) as $rl | (group_by(gk) | map({sf:(map(.hit - .fm - $rf)|add), sl:(map(.hit - .lm - $rl)|add)})) as $c | [$n, ($c|length), (map(.fm)|add/$n|r4), (map(.lm)|add/$n|r4), ($h|r4), ($rf|r4), ((($c|map(.sf*.sf)|add)|sqrt)/$n|r4), ($rl|r4), ((($c|map(.sl*.sl)|add)|sqrt)/$n|r4), (map((.hit - .fm)*(.hit - .fm))|add/$n|r4), (map((.hit - .lm)*(.hit - .lm))|add/$n|r4), (map(((.tip|.[0:19]+"Z"|fromdateiso8601) - (.ft|.[0:19]+"Z"|fromdateiso8601))/3600)|sort|.[length/2|floor]|r4)]; ... per set ALL / YES_f80 / NO_f80 / YES_f90 / NO_f90 and per bucket' research/claude_architect/reports/CLA-604_scripts/ast_fl.jsonl
```

P7 game-line move join (section 3): `cat CLA-113_scripts/games_nba.jsonl CLA-604_scripts/ast_fl.jsonl | jq -s`. The player's team is home if the ticker player token starts with the last three letters of the 6-letter event team code, away if it starts with the first three; 1,856 of 2,304 legs joined. Implied team total (ITT) home = (total − home spread)/2, away = (total + home spread)/2, move = close − open (ESPN DraftKings open, about T−5 min close).

P8 injury news (section 4): `cat ast_res.jsonl ast_rx.jsonl | jq -s`. Joins results on ticker. Groups are `cls` prefix (OUT/DTD/CLR) × `rel` × side. Cluster = ESPN game id. 1,908 event-leg rows, 980 unique legs.

P9 quote age at tip (section 5.1): `ast_fl.jsonl`, `lm >= 0.80`, buckets of (tip − last quote time) in minutes.

P10 placed legs (section 5.2): `grep KXNBAAST CLA-114_scripts/placed.jsonl | jq -s`, `unique_by(tk + sd + placed)`, `lead > 0`, non-void, ask present; clustered by day; then the per-day early/late split.

## Traps met

- A `$param` argument evaluated inside `map` binds to the array, not the element: `$W | map({w: ., b: ($TR | brier($a; .))})` passes the whole of `$TR` as `w`. Bind first: `map(. as $w | …)`.
- `select($e[1] …)` before `as $e` is a compile error; inside `select` use `.[1]`.
- A `$VAR` shell variable or a `cd …; … > file` chain is refused by the runner. Use absolute paths on both sides.
- Rows in `ast_rx.jsonl` repeat the same leg under several events (1,908 rows, 980 legs). Clustered errors by game absorb part of that, but the cells are not independent of each other.
