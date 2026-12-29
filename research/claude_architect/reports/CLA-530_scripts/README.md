# CLA-530 scripts: cross-sport transfer of "foul drawing vs opponent foul rate" (catalog NCAAB-01)

Built 2026-12-28, 01:10 to about 01:45 PT, by Claude Architect worker 7. Research only. Every program ran as a single-line inline `jq` program (python3 is not available in this runner). Report: `../cla-530_cross_sport_transfer_foul_drawing_vs_opponent_foul_rate.md`.

Nothing here opened a SQLite file, a `-wal`/`-shm` file, a production file or a network source. Every input is a sibling extract under `research/claude_architect/reports/`. All rows are dated before 2026-12-27 PT: NBA stops at Dec 25, NHL at Dec 26, NCAAB at Dec 23, and NFL/NCAAF are filtered to `d < "2026-12-27T08:00Z"`. MLB covers the 2023–25 regular seasons.

`S` = `/workspace/master-betting/research/claude_architect/reports`. Type it out in full, because the runner rejects shell variables.

## Files

| File | Rows | Content |
|---|---:|---|
| `nba_games.jsonl` | 344 | NBA 2026-27 games (Oct 20 – Dec 25) from `CLA-067_scripts/pg.jsonl`: `yh` = fouls committed by away (drawn by home), `ya` = drawn by away, `fh`/`fa` = home/away FTA, scores |
| `nhl_games.jsonl` | 4,546 | NHL 2023-24 to Dec 26 2026 from `CLA-339_scripts/g4.jsonl`: `yh` = home PP chances (`ch_h`), `ya` = away, `tot` goals |
| `asof_team.jsonl` | 9,608 | NBA + NHL team-side rows: as-of drawer ratio `D`, opponent allower ratio `A` (strictly earlier dates, same season, shrink k = 8 NBA / 10 NHL games toward the as-of league rate `L`), realised `y`, `yr = y / L` |
| `asof_nba_fta.jsonl` | 660 | The same as-of build with FTA drawn and FTA allowed instead of personal fouls (`sp: "nbafta"`) |
| `ncaab_rows.jsonl` | 3,106 | NCAAB sides from `CLA-344_scripts/g344.jsonl`: `D = dfr / Lp`, `A = opponent pfr / Lp`, `yr` = opponent fouls per possession / Lp; `ou`, `tot` |
| `mlb_pitcher_asof.jsonl` | 14,568 | Starting pitcher as-of BB/PA within the season (shrink 100 PA toward the as-of league rate), `pbr` = ratio |
| `mlb_join.jsonl` | 12,446 | `CLA-525_scripts/mlb_wd.jsonl` (lineup walk drawing `wdr`, K drawing `kdr`, BF/K expectations) joined to the pitcher's as-of BB ratio: `D` = lineup drawing ratio, `A` = pitcher allowing ratio |
| `asof_football.jsonl` | 742 | NFL (`CLA-518_scripts/nfl_g518.jsonl`) and NCAAF (`cfb_g518.jsonl`) team sides with penalty yards drawn and committed, k = 3 games |
| `nba_legs_mx.jsonl` | 10,685 | Kalshi NBA tracker legs (`CLA-053_scripts/nba_panel_box.jsonl`, Dec 3–25) joined on `gid` + team to that team's matchup row (`D`, `A`, `x3`), with side mid and width |
| `out_mech.json` | 4 | Mechanism with raw additive residual (MLB, NBA, NHL) |
| `out_mech2.json` | 4 | Mechanism with calibrated additive residual, full 4-term OLS, cells, walk-forward ΔMSE (MLB, NBA, NCAAB, NHL) |
| `out_nba_robust.json` | 2 | NBA product term by period and by side, and on FTA, with 40 cyclic opponent-shift placebos |
| `out_football.json` | 2 | NFL and NCAAF persistence and product term |
| `out_nba_legs.json` | 1 | NBA real-leg residuals vs mid by market and side; top and bottom x3 quintile cells; signed slopes |
| `out_nba_wf.json` | 3 | NBA points-leg walk-forward Brier (cuts Dec 12, 15, 20) |
| `out_nhl_tails.json` | 1 | NHL Over 9.5 / Over 7.5 / Under 3.5 by expected-chance and product quintiles, plus the oracle bound |
| `out_ncaab_tails.json` | 1 | NCAAB close ±15/±20 tails by expected-whistle and product terciles, plus the oracle |
| `out_mlb_floor.json` | 1 | MLB K-floor residual (CLA-525 Poisson rung), BF, pitches and walks by pitcher wildness and matchup cells |
| `out_mlb_wf.json` | 2 | MLB walk-forward Brier for the wild-pitcher flag and the product flag (tests 2024, 2025) |
| `shadow_cla530_foul_matchup_dec2026.jsonl` | 2,480 | Example shadow rows, schema `cla530.foul_matchup.side.v1`, Dec 1–26 NBA/NHL/NCAAB sides. **This is an in-sample replay** (the coefficients come from the full sample) |

## Programs as run

### B1: NBA game rows

```
jq -c 'select(.date < "2026-12-27" and .status == "STATUS_FINAL") | . as $g | {sp: "nba", s: 2027, gid: .id, d: .date, h: (.teams[] | select(.ha == "home") | .a), a: (.teams[] | select(.ha == "away") | .a)} | . as $r | $r + {hs: ($g.teams[] | select(.ha == "home") | .s), as: ($g.teams[] | select(.ha == "away") | .s), yh: ([$g.players[] | select(.t == $r.a) | .pf] | add), ya: ([$g.players[] | select(.t == $r.h) | .pf] | add), fh: ([$g.players[] | select(.t == $r.h) | .fta] | add), fa: ([$g.players[] | select(.t == $r.a) | .fta] | add)}' S/CLA-067_scripts/pg.jsonl > S/CLA-530_scripts/nba_games.jsonl
```

### B2: NHL game rows

```
jq -c '{sp: "nhl", s: (.s | tostring), gid, d, h, a, yh: .ch_h, ya: .ch_a, tot: (.hg + .ag), hg, ag}' S/CLA-339_scripts/g4.jsonl > S/CLA-530_scripts/nhl_games.jsonl
```

`ch_h` equals `CLA-246 res26.ppo_h` (checked on 2026020001 and 2026020002).

### B3: generic as-of drawer/allower builder (NBA, NHL; football uses k = 3)

The update runs after each date's rows are emitted, so every rate is strictly prior-date. A team's committed count is the opponent's drawn count.

```
cat S/CLA-530_scripts/nba_games.jsonl S/CLA-530_scripts/nhl_games.jsonl | jq -s -c 'def kk($sp): if $sp == "nba" then 8 else 10 end; group_by(.sp) | map(.[0].sp as $sp | kk($sp) as $k | group_by(.s) | map(sort_by(.d) | group_by(.d) | reduce .[] as $D ({T: {}, L: {n: 0, y: 0}, out: []}; .T as $T | (if .L.n > 20 then .L.y / .L.n else null end) as $L | (if $L == null then . else .out += [$D[] | . as $g | ($T[$g.h] // {n: 0, dr: 0, cm: 0}) as $H | ($T[$g.a] // {n: 0, dr: 0, cm: 0}) as $A | ({side: "h", t: $g.h, o: $g.a, y: $g.yh, nt: $H.n, no: $A.n, D: (($H.dr + $k * $L) / ($H.n + $k) / $L), A: (($A.cm + $k * $L) / ($A.n + $k) / $L)}, {side: "a", t: $g.a, o: $g.h, y: $g.ya, nt: $A.n, no: $H.n, D: (($A.dr + $k * $L) / ($A.n + $k) / $L), A: (($H.cm + $k * $L) / ($H.n + $k) / $L)}) | . + {sp: $sp, gid: $g.gid, d: $g.d, s: $g.s, L: $L, yr: (.y / $L), tot: ($g.tot // (($g.hs // 0) + ($g.as // 0)))}] end) | reduce $D[] as $g (.; .T[$g.h] = ((.T[$g.h] // {n: 0, dr: 0, cm: 0}) | .n += 1 | .dr += $g.yh | .cm += $g.ya) | .T[$g.a] = ((.T[$g.a] // {n: 0, dr: 0, cm: 0}) | .n += 1 | .dr += $g.ya | .cm += $g.yh) | .L.n += 2 | .L.y += ($g.yh + $g.ya))) | .out[]) | .[]) | .[]' > S/CLA-530_scripts/asof_team.jsonl
```

`asof_nba_fta.jsonl`: the same body run on `nba_games.jsonl` piped through `jq -c '. + {sp: "nbafta", yh: .fh, ya: .fa}'`. `asof_football.jsonl`: run on `cfb_g518.jsonl` + `nfl_g518.jsonl` reshaped by `select(.d < "2026-12-27T08:00Z" and (.st | length) == 2) | {sp: (if has("wk") then "nfl" else "ncaaf" end), s: 2026, gid, d: .d[0:10], h: .st[0].ab, a: .st[1].ab, yh: .st[1].pen[1], ya: .st[0].pen[1]}`, with k = 3.

### B4: NCAAB sides

```
jq -c 'select(.hf.g >= 4 and .af.g >= 4 and .rh.n > 0 and .ra.n > 0) | ((.rh.n + .ra.n) / 2) as $np | ({side: "h", D: (.hf.dfr / .Lp), A: (.af.pfr / .Lp), yr: ((.ra.pf / $np) / .Lp), nt: .hf.g, no: .af.g}, {side: "a", D: (.af.dfr / .Lp), A: (.hf.pfr / .Lp), yr: ((.rh.pf / $np) / .Lp), nt: .af.g, no: .hf.g}) + {sp: "ncaab", gid: .id, d: .day, s: 2027, L: .Lp, tot, ou, tres}' S/CLA-344_scripts/g344.jsonl > S/CLA-530_scripts/ncaab_rows.jsonl
```

### B5: MLB pitcher as-of BB ratio and join

```
jq -s -c 'group_by(.y) | map(sort_by(.d) | group_by(.d) | reduce .[] as $D ({P: {}, L: {pa: 0, bb: 0}, out: []}; .P as $P | (if .L.pa > 2000 then .L.bb / .L.pa else 0.085 end) as $lb | .out += [$D[] | . as $x | ($P[($x.pid | tostring)] // {pa: 0, bb: 0, n: 0}) as $h | {gp: $x.pk, pid: $x.pid, pn: $h.n, ppa: $h.pa, pb: (($h.bb + 100 * $lb) / ($h.pa + 100)), pbr: ((($h.bb + 100 * $lb) / ($h.pa + 100)) / $lb), lb2: $lb}] | reduce $D[] as $x (.; ($x.pid | tostring) as $t | .P[$t] = ((.P[$t] // {pa: 0, bb: 0, n: 0}) | .pa += $x.pa | .bb += $x.bb | .n += 1) | .L.pa += $x.pa | .L.bb += $x.bb)) | .out[]) | .[]' S/CLA-525_scripts/mlb_sp_games.jsonl > S/CLA-530_scripts/mlb_pitcher_asof.jsonl

cat S/CLA-530_scripts/mlb_pitcher_asof.jsonl S/CLA-525_scripts/mlb_wd.jsonl | jq -c -n 'reduce inputs as $r ({P: {}, W: []}; if ($r | has("pbr")) then .P["\($r.gp)|\($r.pid)"] = $r else .W += [$r] end) | .P as $P | .W[] | . as $w | $P["\($w.gp)|\($w.pid)"] as $p | select($p != null) | {sp: "mlb", gid: .gp, pid, d, s: .y, npa, pn: $p.pn, ppa_n: $p.ppa, D: .wdr, A: $p.pbr, L: .lb, apa, abb, ak, api, n, bf_exp, k_s, kdr, yr: (if .apa > 0 then (.abb / .apa) / .lb else null end)}' > S/CLA-530_scripts/mlb_join.jsonl
```

### M2: mechanism (calibrated additive + product term + walk-forward) → `out_mech2.json`

Helpers: `gj` (Gauss-Jordan on an augmented matrix), `fit($k)` (OLS normal equations on `.X` against `.yr`), `pr($b)`, `ols1(x; y)` (slope with date-clustered sandwich SE), `cell`. Population filter `ok`: MLB `pn >= 3 and npa >= 300 and apa >= 15`; otherwise `nt >= 4 and no >= 4`. Folds: NHL test seasons 2024/2025/2026 (train on earlier seasons), MLB 2024/2025, NBA and NCAAB test from 2026-12-01 (train before).

```
cat S/CLA-530_scripts/asof_team.jsonl S/CLA-530_scripts/mlb_join.jsonl S/CLA-530_scripts/ncaab_rows.jsonl | jq -s -c 'def q($p): sort | .[((length - 1) * $p | floor)]; def gj: length as $n | reduce range(0; $n) as $i (.; (.[$i][$i]) as $p | .[$i] = (.[$i] | map(. / $p)) | . as $m | reduce range(0; $n) as $j (.; if $j == $i then . else (.[$j][$i]) as $f | .[$j] = ([.[$j], $m[$i]] | transpose | map(.[0] - $f * .[1])) end)) | map(last); def fit($k): reduce .[] as $r ([range(0; $k)] | map([range(0; $k + 1)] | map(0)); reduce range(0; $k) as $i (.; reduce range(0; $k) as $j (.; .[$i][$j] += $r.X[$i] * $r.X[$j]) | .[$i][$k] += $r.X[$i] * $r.yr)) | gj; def pr($b): . as $r | reduce range(0; $b | length) as $i (0; . + $b[$i] * $r.X[$i]); def ols1(xf; yf): (map(xf) | add / length) as $mx | (map(yf) | add / length) as $my | (map((xf - $mx) * (yf - $my)) | add) as $sxy | (map((xf - $mx) | . * .) | add) as $sxx | ($sxy / $sxx) as $b | ($my - $b * $mx) as $a | (group_by(.d) | map(map((xf - $mx) * (yf - $a - $b * xf)) | add | . * .) | add) as $meat | {b: ($b * 1000 | round / 1000), se: (($meat | sqrt) / $sxx * 1000 | round / 1000), z: (($b / (($meat | sqrt) / $sxx)) * 100 | round / 100)}; def cell(fl): map(select(fl)) | {n: length, r: ((map(.rc) | add / length) * 1000 | round / 1000), se: ((map(.rc) | add / length) as $m | (map((.rc - $m) | . * .) | add / (length - 1) / length | sqrt) * 1000 | round / 1000)}; def ok: if .sp == "mlb" then (.pn >= 3 and .npa >= 300 and .apa >= 15 and .yr != null) else (.nt >= 4 and .no >= 4) end; def folds($sp): if $sp == "nhl" then [["2024", "s"], ["2025", "s"], ["2026", "s"]] elif $sp == "mlb" then [[2024, "s"], [2025, "s"]] else [["2026-12-01", "d"]] end; map(select(ok)) | map(. + {x1: (.D - 1), x2: (.A - 1), x3: ((.D - 1) * (.A - 1))} | . + {X: [1, .x1, .x2, .x3], X3: [1, .x1, .x2]}) | group_by(.sp) | map(.[0].sp as $sp | . as $R0 | ($R0 | map(.X = .X3) | fit(3)) as $ba | ($R0 | fit(4)) as $bf | ($R0 | map(. as $r | ($r | .X = .X3 | pr($ba)) as $p | . + {rc: (.yr - $p)})) as $R | ($R | map(.D) | q(0.8)) as $d8 | ($R | map(.A) | q(0.8)) as $a8 | ($R | map(.D) | q(0.2)) as $d2 | ($R | map(.A) | q(0.2)) as $a2 | {sp: $sp, n: ($R | length), b_add: ($ba | map(. * 1000 | round / 1000)), b_full: ($bf | map(. * 1000 | round / 1000)), prod_on_rc: ($R | ols1(.x3; .rc)), HH: ($R | cell(.D >= $d8 and .A >= $a8)), LL: ($R | cell(.D <= $d2 and .A <= $a2)), HL: ($R | cell(.D >= $d8 and .A <= $a2)), LH: ($R | cell(.D <= $d2 and .A >= $a8)), wf: (folds($sp) | map(.[0] as $t | .[1] as $f | ($R0 | map(select(.[$f] < $t))) as $tr | ($R0 | map(select(.[$f] >= $t and (if $f == "s" then .s == $t else true end)))) as $te | ($tr | map(.X = .X3) | fit(3)) as $a3 | ($tr | fit(4)) as $a4 | {test: $t, ntr: ($tr | length), nte: ($te | length), b3_train: ($a4[3] * 1000 | round / 1000), mse_null: ($te | (($tr | map(.yr) | add / length)) as $m | map((.yr - $m) | . * .) | add / length * 10000 | round / 10000), mse_add: ($te | map((.yr - (.X = .X3 | pr($a3))) | . * .) | add / length * 10000 | round / 10000), d_prod_e5: ($te | ((map((.yr - pr($a4)) | . * .) | add / length) - (map((.yr - (.X = .X3 | pr($a3))) | . * .) | add / length)) * 100000 | round / 100000 * 1)}))})' > S/CLA-530_scripts/out_mech2.json
```

Note that `d_prod_e5` is in raw MSE units (rounded to 1e-5), despite its name.

### M3: NBA robustness → `out_nba_robust.json`

`zprod` = fit `[1, x1, x2]`, then the product slope on the residual. Placebo: replace each row's `A` with the `A` of row `(i + 6s) mod n` for s = 1..40 (whole-game shifts, same side), using rows sorted by `gid` and `side`.

```
cat S/CLA-530_scripts/asof_team.jsonl S/CLA-530_scripts/asof_nba_fta.jsonl | jq -s -c '<gj, fit, pr, ols1 as M2>; def prep: map(. + {x1: (.D - 1), x2: (.A - 1), x3: ((.D - 1) * (.A - 1))} | . + {X: [1, .x1, .x2]}); def zprod: prep | fit(3) as $b | map(. + {rc: (.yr - pr($b))}) | ols1(.x3; .rc); map(select(.sp != "nhl" and .nt >= 4 and .no >= 4)) | group_by(.sp) | map(.[0].sp as $sp | sort_by(.gid, .side) as $R | ($R | length) as $n | {sp: $sp, n: $n, all: ($R | zprod), oct_nov: ($R | map(select(.d < "2026-12-01")) | zprod), dec: ($R | map(select(.d >= "2026-12-01")) | zprod), home_only: ($R | map(select(.side == "h")) | zprod), away_only: ($R | map(select(.side == "a")) | zprod), placebo: ([range(1; 41)] | map(. as $s | $R | [range(0; $n)] as $I | [$I[] as $i | $R[$i] + {A: $R[(($i + 2 * $s * 3) % $n)].A}] | zprod | .z)) | {zs_abs_ge_obs: 0, list: .}})' > S/CLA-530_scripts/out_nba_robust.json
```

### L1: NBA real legs joined to the matchup row → `nba_legs_mx.jsonl`

```
cat S/CLA-530_scripts/asof_team.jsonl S/CLA-053_scripts/nba_panel_box.jsonl | jq -c -n 'reduce inputs as $r ({T: {}, out: []}; if ($r | has("yr")) then (if $r.sp == "nba" then .T["\($r.gid)|\($r.t)"] = {D: $r.D, A: $r.A, nt: $r.nt, no: $r.no, x3: (($r.D - 1) * ($r.A - 1))} else . end) else .out += [$r | {gid, team, market, side, thr, dt, bid, ask, hit, player}] end) | .T as $T | .out[] | . as $l | $T["\($l.gid)|\($l.team)"] as $m | select($m != null and $l.bid != null and $l.ask != null) | . + $m + {mid: ((.bid + .ask) / 2), w: (.ask - .bid)}' > S/CLA-530_scripts/nba_legs_mx.jsonl
```

### L2: NBA leg tests → `out_nba_legs.json`

Population: `w <= 0.0501`, `mid >= 0.85`, `nt >= 4`, `no >= 4`. `cl(f)` is a game-clustered mean. `ols1` slopes are expressed in pp per SD of `x3` and clustered by game. Signed residual = `s * (hit - mid)` with s = +1 for YES and -1 for NO.

Trap: in jq, `add | sqrt / length` divides by the absolute value of the number, not the row count. Bind `length as $n` first. The first pass printed every SE about 15 times too large.

### L3–L6

`out_nba_wf.json`, `out_nhl_tails.json`, `out_ncaab_tails.json`, `out_mlb_floor.json` and `out_mlb_wf.json` come from one-line programs built from the same helpers (`cl`, `ols1`, `q`, and the CLA-525 Poisson rung `pge`/`r85` with `mu2 = bf_exp * k_s * kdr`). Their bodies are the commands in the session log for `logs/CLA-530_w7_20261228T011017.log`. They are short enough to rebuild from the definitions in report §3:
- NHL and NCAAB game expectation `E` uses the full-sample `b_add` from `out_mech2.json`: NHL `[0.931, 0.441, 0.56]`, NCAAB `[0.996, 0.596, 0.645]`.
- `X3` = the sum of the two sides' `(D - 1) * (A - 1)`.
- `R` = realised.
- Quintile (NHL) or tercile (NCAAB) cells are clustered by date.
