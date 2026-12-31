# CLA-929 scripts and outputs

Report: `../cla-929_walk_forward_validation_possession_length_and_transition_fre.md`

Built Dec 30, 2026, 5:37–6:10 AM PT, with inline `jq` only (`python3 -c` is refused in this runner). Nothing here was run through Python, DuckDB or any SQLite file. Newest game outcome used: Dec 25, 2026. Stage 1 drops every game with a Pacific slate date of Dec 27, 2026 or later before writing.

Paths below are relative to `/workspace/master-betting`. `R` stands for `research/claude_architect/reports`.

## Inputs (read-only)

- `data/nba_factors/summary_slim/*.json` — 2025-26 play-by-play (1,237 files).
- `data/raw/nba_v2/summary/*.json` — 2026-27 play-by-play; holds sealed games, filtered in stage 1.
- `R/CLA-911_scripts/s2c_feat.jsonl` — player-game points with `m20`, `sd20`, `ok`.
- `R/CLA-627_scripts/legs627.jsonl` — 8,750 real Kalshi NBA legs with `ml` (last pre-game mid), `hit`, `side`, `mk`, `opp_trd`.

## Traps

1. **Clock convention.** The 2025-26 file stamps a defensive rebound about 2.6 s after the miss; the 2026-27 file gives it the miss's clock (zero gap in 99.8% of pairs). Raw transition share and possession length are not comparable across the two. Standardise inside a season. `s1h_2526.jsonl` is 2025-26 re-timed from the miss and matches 2026-27 (15.93% and 14.39 s against 15.87% and 14.46 s).
2. Four All-Star files (ids 401838140–401838143) and two misfiled Oct 20, 2026 games sit in the 2025-26 folder. Stage 1 drops the first; `unique_by(.g + "_" + .tid)` after concatenating both seasons removes the second.
3. Points rebuilt from running-score changes equal the final score in only 92–94% of team-games. Use `sc` (final score) for rates, never `pts`.
4. `legs627.jsonl` rows also carry a `tr_exp` key, so a two-file join must dispatch on `tk` (legs only), not on `tr_exp`.
5. 42 of the 218 game sides in `legs627.jsonl` have no summary on disk; a join by game id keeps 176 sides and 7,077 legs.

## Stage 1 — possessions per team-game

Same program on both folders: `cat <folder>/*.json | jq -c '<program>' > R/CLA-929_scripts/s1_2526.jsonl` and `s1_2627.jsonl`.

```
def cs: (.c // "0:00") | split(":") | if length == 2 then ((.[0] | tonumber? // 0) * 60 + (.[1] | tonumber? // 0)) else (.[0] | tonumber? // 0) end; def el: if .p < 5 then ((.p - 1) * 720 + 720 - cs) else (2880 + (.p - 5) * 300 + 300 - cs) end; def pstart($p): if $p < 5 then (($p - 1) * 720) else (2880 + ($p - 5) * 300) end; def kind: if (.t | test("Free Throw")) then "F" elif (.x | test(" makes | misses | blocks ")) then "S" elif ((.t | test("Turnover")) or .t == "Traveling") then "T" elif .t == "Offensive Rebound" then "O" elif .t == "Defensive Rebound" then (if (.x | test("team rebound")) then "d" else "D" end) else "-" end; def z: {n: 0, ls: 0, ln: 0, tr: 0, liv: 0, pts: 0}; def close: if .cur == null then . else . as $s | ($s.last - $s.start) as $len | (($s.st == "D" or $s.st == "L") and $s.first != null and $s.first > -1) as $live | .agg[$s.cur] = ((.agg[$s.cur] // z) | .n += 1 | .pts += $s.pts | (if $len > -1 and $len < 61 then (.ls += $len | .ln += 1) else . end) | (if ($s.st == "D" or $s.st == "L") then .liv += 1 else . end) | (if $live and $s.first < 8.001 then .tr += 1 else . end)) end; (if has("header") then {id: .header.id, date: .header.competitions[0].date, fin: ((.header.competitions[0].status.type.name // "") == "STATUS_FINAL"), comp: [.header.competitions[0].competitors[] | {id: .team.id, ab: .team.abbreviation, ha: .homeAway, sc: (.score | tostring | tonumber? // null)}], ou: (.pickcenter[0].overUnder // null), spr: (.pickcenter[0].spread // null), pl: [(.plays // [])[] | {p: (.period.number // 1), c: (.clock.displayValue // "0:00"), t: (.type.text // ""), x: (.text // ""), s: ((.homeScore // 0) + (.awayScore // 0)), tm: (.team.id // null)}]} else {id: .id, date: .date, fin: true, comp: [.competitors[] | {id: .id, ab: .abbr, ha: .homeAway, sc: (.score | tostring | tonumber? // null)}], ou: null, spr: null, pl: [(.plays // [])[] | {p: (.p // 1), c: (.c // "0:00"), t: (.t // ""), x: (.x // ""), s: ((.h // 0) + (.a // 0)), tm: (.tm // null)}]} end) as $G | select($G.fin and ($G.pl | length) > 100) | (((($G.date | .[0:16]) + ":00Z" | fromdateiso8601) - 28800) | todate | .[0:10]) as $slate | select($slate < "2026-12-27") | select($G.id < "401838140" or $G.id > "401838143") | ([foreach $G.pl[] as $e ({prev: 0, o: null}; ($e.s - .prev) as $d | .o = ($e + {d: (if $d > 0 then $d else 0 end)}) | .prev = (if $e.s > .prev then $e.s else .prev end); .o)] | map(. + {k: kind, tt: el}) | map(select(.k != "-" and .tm != null))) as $ev | (reduce $ev[] as $e ({cur: null, per: 0, start: 0, st: "P", first: null, last: 0, lk: "-", pts: 0, agg: {}}; (if .cur == null or $e.p != .per or $e.tm != .cur then (close | . as $s | .cur = $e.tm | .first = null | .pts = 0 | (if $e.p != $s.per then (.st = "P" | .start = pstart($e.p)) elif $e.k == "D" then (.st = "D" | .start = $e.tt) elif $e.k == "d" then (.st = "d" | .start = $e.tt) elif $s.lk == "L" then (.st = "L" | .start = $s.last) elif $s.lk == "M" then (.st = "M" | .start = $s.last) else (.st = "X" | .start = $s.last) end) | .per = $e.p) else . end) | (if (.first == null) and ($e.k == "S" or $e.k == "F" or $e.k == "T") then .first = ($e.tt - .start) else . end) | (if ($e.k == "S" or $e.k == "F") then .pts += $e.d else . end) | .last = $e.tt | .lk = (if ($e.k == "S" or $e.k == "F") then (if $e.d > 0 then "M" else "m" end) elif $e.k == "T" then (if ($e.x | test("steals")) then "L" else "T" end) else $e.k end)) | close) as $R | range(0; 2) as $i | $G.comp[$i] as $me | $G.comp[1 - $i] as $op | ($R.agg[$me.id] // z) as $a | ($R.agg[$op.id] // z) as $o | {g: $G.id, sl: $slate, se: (if $slate < "2026-07-01" then "2526" else "2627" end), t: $me.ab, tid: $me.id, otid: $op.id, opp: $op.ab, ha: $me.ha, sc: $me.sc, osc: $op.sc, n: $a.n, ls: $a.ls, ln: $a.ln, tr: $a.tr, liv: $a.liv, pts: $a.pts, on: $o.n, ols: $o.ls, oln: $o.ln, otr: $o.tr, ou: $G.ou, spr: $G.spr, ot: (($G.pl | map(.p) | max) > 4)}
```

Row fields: `n` possessions, `ls`/`ln` timed seconds and timed possessions, `tr` transition possessions (8 s), `liv` live-ball starts, `on`/`ols`/`oln`/`otr` the opponent's, `sc`/`osc` final scores, `ou`/`spr` DraftKings total and spread (2026-27 only).

**Harmonised variant (`s1h_2526.jsonl`).** Same program on the 2025-26 folder with one extra step after `$ev` is built, which moves each defensive rebound to the clock of the missed shot or free throw before it:

```
([foreach $ev0[] as $e ({prev: null, o: null}; .o = (if ($e.k == "D" or $e.k == "d") and .prev != null and (.prev.k == "S" or .prev.k == "F") and .prev.d == 0 and .prev.p == $e.p then ($e + {tt: .prev.tt}) else $e end) | .prev = $e; .o)]) as $ev
```

**Clock-gap sample.** For consecutive plays where the first text contains ` misses ` and the second is a player `Defensive Rebound` in the same period, the gap is `clock(first) − clock(second)` in seconds. Sampled on `40180923*` and `40181050*` (2025-26) and `40190908*` and `40190930*` (2026-27).

## Stage 2 — as-of team features (`s2_asof.jsonl`)

`jq -c -n '<program>' s1_2526.jsonl s1_2627.jsonl > s2_asof.jsonl`

```
def sh($num; $den; $k; $L): ($num + $k * $L) / ($den + $k); def zt: {gp: 0, n: 0, tr: 0, ls: 0, ln: 0, on: 0, otr: 0, ols: 0, oln: 0, sc: 0, osc: 0}; def rt($x; $L): {gp: $x.gp, tr_o: sh($x.tr; $x.n; 300; $L.tr), tr_d: sh($x.otr; $x.on; 300; $L.tr), apl_o: sh($x.ls; $x.ln; 300; $L.apl), apl_d: sh($x.ols; $x.oln; 300; $L.apl), ortg: sh($x.sc; $x.n; 300; $L.ppp), drtg: sh($x.osc; $x.on; 300; $L.ppp), pace: (if $x.gp > 0 then (($x.n + $x.on) / (2 * $x.gp)) else $L.pace end)}; [inputs] | unique_by(.g + "_" + .tid) | group_by(.se)[] | group_by(.sl) as $days | foreach $days[] as $day ({T: {}, L: {n: 0, tr: 0, ls: 0, ln: 0, pts: 0, tg: 0}, out: []}; . as $s | ($s.L | {tr: (if .n > 0 then (.tr / .n) else 0.159 end), apl: (if .ln > 0 then (.ls / .ln) else 14.46 end), ppp: (if .n > 0 then (.pts / .n) else 1.14 end), pace: (if .tg > 0 then (.n / .tg) else 99 end)}) as $L | .out = [$day[] | . as $r | rt(($s.T[$r.tid] // zt); $L) as $a | rt(($s.T[$r.otid] // zt); $L) as $b | (($a.tr_o * $b.tr_d) / $L.tr) as $trx | ($a.apl_o + $b.apl_d - $L.apl) as $aplx | (($b.tr_o * $a.tr_d) / $L.tr) as $trxo | ($b.apl_o + $a.apl_d - $L.apl) as $aplxo | (($a.pace * $b.pace) / $L.pace) as $pg | {g: $r.g, sl: $r.sl, se: $r.se, t: $r.t, tid: $r.tid, otid: $r.otid, ha: $r.ha, sc: $r.sc, osc: $r.osc, n: $r.n, on: $r.on, tr_act: (if $r.n > 0 then ($r.tr / $r.n) else null end), apl_act: (if $r.ln > 0 then ($r.ls / $r.ln) else null end), ot: $r.ot, ou: $r.ou, spr: $r.spr, gp: $a.gp, ogp: $b.gp, L: $L, a: $a, b: $b, tr_exp: $trx, apl_exp: $aplx, tr_g: ($trx + $trxo), apl_g: (($aplx + $aplxo) / 2), tr_gap: (($a.tr_o - $b.tr_o) | fabs), apl_gap: (($a.apl_o - $b.apl_o) | fabs), opp_trd: $b.tr_d, opp_apld: $b.apl_d, xpts: ($pg * $a.ortg * $b.drtg / $L.ppp), xopp: ($pg * $b.ortg * $a.drtg / $L.ppp)}] | .T = (reduce $day[] as $r (.T; .[$r.tid] = ((.[$r.tid] // zt) | .gp += 1 | .n += $r.n | .tr += $r.tr | .ls += $r.ls | .ln += $r.ln | .on += $r.on | .otr += $r.otr | .ols += $r.ols | .oln += $r.oln | .sc += $r.sc | .osc += $r.osc))) | .L = (reduce $day[] as $r (.L; .n += $r.n | .tr += $r.tr | .ls += $r.ls | .ln += $r.ln | .pts += $r.sc | .tg += 1)); .out[])
```

The state is updated after a slate's rows are emitted, so every rate uses strictly earlier slate dates of the same season. `a` is the team's as-of block, `b` the opponent's.

## Stage 3 — player-game join and rungs

`cat s2_asof.jsonl R/CLA-911_scripts/s2c_feat.jsonl | jq -c -n '<program>' > s3_pg.jsonl`

```
foreach inputs as $r ({A: {}, o: null}; if ($r | has("tr_exp")) then (.A[$r.g + "_" + $r.tid] = {trd: $r.opp_trd, apld: $r.opp_apld, drtg: $r.b.drtg, opace: $r.b.pace, aplg: $r.apl_g, trg: $r.tr_g, trx: $r.tr_exp, gp: $r.gp, ogp: $r.ogp, sl: $r.sl, ha: $r.ha, otid: $r.otid, xpts: $r.xpts, tsc: $r.sc} | .o = null) else (.A[$r.g + "_" + $r.tm] as $a | .o = (if ($a != null and $r.ok == true and $r.m20 != null and $a.gp > 4 and $a.ogp > 4) then ((1.6 * (($r.m20 + 1) | sqrt)) as $u | {se: $r.s, g: $r.g, tid: $r.tm, id: $r.id, pts: $r.pts, m20: $r.m20, sd20: $r.sd20, u: $u, r: (($r.pts - $r.m20) / $u)} + $a) else null end)) end; .o | select(. != null))
```

`jq -c -n '<program>' s3_pg.jsonl > s3b_legs.jsonl`

```
def mean: add / length; def sd: mean as $m | ((map((. - $m) | . * .) | mean) | sqrt); [inputs] | group_by(.se)[] | . as $P | ($P | unique_by(.g + "_" + .tid)) as $GS | ($GS | map(.trd) | mean) as $mt | ($GS | map(.trd) | sd) as $st | ($GS | map(.drtg) | mean) as $md | ($GS | map(.drtg) | sd) as $sdd | ($GS | map(.opace) | mean) as $mp | ($GS | map(.opace) | sd) as $sp | ($GS | map(.aplg) | mean) as $ma | ($GS | map(.aplg) | sd) as $sa | ($GS | map(.trx) | mean) as $mx | ($GS | map(.trx) | sd) as $sx | $P[] | . + {c: (.g + "_" + .tid), zt: ((.trd - $mt) / $st), zd: ((.drtg - $md) / $sdd), zp: ((.opace - $mp) / $sp), za: ((.aplg - $ma) / $sa), zx: ((.trx - $mx) / $sx), kf: ((.m20 - 1.28 * .u + 0.5) | floor), kc: ((.m20 + 1.28 * .u + 0.5) | ceil)} | . + {hf: (if .pts >= .kf then 1 else 0 end), hc: (if .pts < .kc then 1 else 0 end)}
```

`zt`, `zd`, `zp`, `za`, `zx` = within-season z of opponent transition allowed, opponent defensive rating, opponent pace, `apl_g`, `tr_exp`. `hf` = floor YES hit, `hc` = ceiling NO hit, `c` = game-side cluster key.

## Analysis passes

Shared helpers used in every pass:

```
def mean: add / length;
def corr($a; $b): ($a | mean) as $ma | ($b | mean) as $mb | ([range(0; $a | length) | ($a[.] - $ma) * ($b[.] - $mb)] | add) as $sxy | ([$a[] | (. - $ma) | . * .] | add) as $sxx | ([$b[] | (. - $mb) | . * .] | add) as $syy | $sxy / (($sxx * $syy) | sqrt);
def slope(xf; f): . as $R | ($R | map(xf) | mean) as $mz | ($R | map(f) | mean) as $mh | ($R | map((xf - $mz) | . * .) | add) as $sxx | (($R | map((xf - $mz) * (f - $mh)) | add) / $sxx) as $b | ($R | group_by(.c) | map((map((xf - $mz) * ((f - $mh) - $b * (xf - $mz))) | add) | . * .) | add) as $meat | {n: ($R | length), b: $b, z: ($b / (($meat | sqrt) / $sxx))};
def solve($A; $b): ($A | length) as $n | reduce range(0; $n) as $i ({A: $A, b: $b}; (.A[$i][$i]) as $p | .A[$i] = (.A[$i] | map(. / $p)) | .b[$i] = (.b[$i] / $p) | reduce (range(0; $n) | select(. != $i)) as $j (.; (.A[$j][$i]) as $f | (.A[$i]) as $ri | .A[$j] = ([range(0; $n) as $c | (.A[$j][$c] - $f * $ri[$c])]) | .b[$j] = (.b[$j] - $f * .b[$i]))) | .b;
```

| Output | Input | What it computes |
|---|---|---|
| `t1_stability.json` | `s1_*.jsonl` | Per team-season rates (`Σtr/Σn`, `Σotr/Σon`, `Σls/Σln`, `Σols/Σoln`, possessions per game) over all games, odd and even games, games 1–41, 42+, 1–23; `corr` across the 30 teams |
| `t2_process_totals.jsonl` | `s2_asof.jsonl` | Sides with `gp > 4` and `ogp > 4`: `corr` of `tr_exp`, own `tr_o`, opponent `tr_d` with `tr_act` (same for `apl`). Home rows of non-overtime games: residual `sc + osc − xpts − xopp` (and `− ou` where a close exists); `corr` with `apl_g`, `tr_g`, gaps; thirds by `tr_g`, `apl_g`, `apl_gap` with over/under 15 shares |
| `t2b_tails24.jsonl` | `s2_asof.jsonl` | Same thirds with the NO-side hit at +24, −24 and +20 |
| `t3_points_slopes.jsonl` | `s3b_legs.jsonl` | `slope(.zt; .r)` and the other features and outcomes of report §7.1, clustered by `c`; thirds cut at z = ±0.4307 |
| `t3_ols_gameside.jsonl` | `s3b_legs.jsonl` | One row per `c` (mean of `r` over `m20 ≥ 8`, mean of `hf` and `hc` over `m20 ≥ 10` and `kf ≥ 3`, `(tsc − xpts)/12`); OLS on `[1, zt]` and `[1, zt, zd, zp, za]` by normal equations (`solve`), classical standard errors |
| `t4_walkforward.json` | `s3b_legs.jsonl` | Report §7.3: per fold, train on earlier rows of the season; `p0` = train mean, `b` = cov(`zt`, h)/var(`zt`), `c` likewise for `zd`, `b2`/`c2` from the 2 × 2 normal equations; predictions clipped to [0.5, 0.995]; Brier differences with date-clustered z (`Σ diff / sqrt(Σ over dates of (date sum − mean × n)²)`). Folds: `["2025-12-01","2026-01-01"]`, …, `["2026-04-01","2026-07-01"]`, then the full 2025-26 fit scored on 2026-27. Leg sets: `m20 ≥ 10 and kf ≥ 3` with `hf` or `hc`; `m20 ≥ 18` with `hf` or `hc` |
| `t5_real_legs_offset.json`, `t5_real_legs_frozen.json` | `legs627.jsonl` | `zt` = z of `opp_trd` over unique `g + "_" + t`; `p` = `ml` clipped to [0.005, 0.995]; `sg` = +1 for YES, −1 for NO; `q = σ(logit(p) + 1.702·sg·β·zt)`; Brier difference `(q − hit)² − (p − hit)²` with z clustered on `sd` (slate date). β grid 0.02, 0.04, 0.08 in the first file; frozen 0.0087 and 0.0609 in the second. Signed slope = `sg·(hit − p)` on `zt`, clustered on `sd` |
| `t6_real_legs_decomp.json` | `s2_asof.jsonl` + `legs627.jsonl` | Join on `g + "_" + t` (dispatch on `tk`); one row per game side = mean of `sg·(hit − p)`; OLS on z of `opp_trd`, opponent `drtg`, opponent `pace`, alone and together |

## Frozen constants (do not refit on anything dated Dec 27, 2026 or later before the pre-registered test is read)

- β controlled = 0.0087 SD per SD; β raw = 0.0609 SD per SD (2025-26, `t3_ols_gameside.jsonl` and `t3_points_slopes.jsonl`).
- Real-leg panel scale: mean `opp_trd` 0.15393, SD 0.01380 over 218 game sides (Dec 3–25, 2026).
- Clock-mode thresholds: zero-gap share ≥ 0.90 = `rebound_at_miss`; ≤ 0.20 = `rebound_own_clock`.

## Not executed

The two Python functions in report §12.2 (`clock_mode`, `frozen_offset`) were written and never run. Port against the golden values in that section before any use.
