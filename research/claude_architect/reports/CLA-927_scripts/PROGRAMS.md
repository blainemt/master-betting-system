# CLA-927 scripts: bench-depth minutes stability, walk-forward pass 4

Report: `../cla-927_walk_forward_validation_bench_depth_minutes_stability.md`. Research only.

Built December 30, 2026 (about 05:30 to 06:00 AM PT) with inline one-line `jq` programs. `python3 -c` needed approval in this runner, so **nothing in Python ran**: `cla927_minutes_stability_shadow.py` has never been executed. No SQLite database was opened. No game dated on or after December 27, 2026 was read past its header date (the S1 program drops any summary whose date is at or after `2026-12-27T08:00Z` before it touches plays or scores).

`R` below stands for `/workspace/master-betting/research/claude_architect/reports`. Type the path out when re-running, because shell variables are refused in the runner. Every program is one line, pasted between single quotes, with no apostrophes and no `#`.

## Defects found while copying (nothing was fixed or re-run)

1. **P6d `res20` is mislabelled.** In `out_p6d_spread_split.json` the field `res20` counts games where the favourite beat the proxy expected margin by **15 or more** (`.fm - .em > 14.999`), not 20. Quote it as "15+ over the proxy margin" or leave it out.
2. **"Star" means two different things.** P2 (`out_p2_mech.json`, cells `star_*`) uses a last-10 minutes mean of **30+**. P5, P4 (`Fstar`) and P5b (`out_p5_floor.json`, `out_p4_wf.json`, `out_p5b_rungdepth.json`) use **28+**. The numbers are right for their own cut; the report must name the cut beside each table.
3. **P6c `bsd_lo/mid/hi` are fixed cuts (under 12.5, 12.5 to 16, 16+), not terciles.** Cell sizes in 2025-26 are 262 / 529 / 316. P6 (`out_p6_totals.json`) uses true within-season terciles for both `stc` and `bsd`, so the two files do not share a `bsd` grouping. Likewise P6c `n10_hi` is a game mean of 9.5+, not the 9.6 team flag.
4. **P6 starter-change terciles are uneven** because the cuts fall on tied values (2025-26: 364 / 320 / 423). Not a computation error.
5. **P1 persistence was printed to the terminal only.** There is no `out_p1_*.json` in this folder; re-run the P1 program below to regenerate it.
6. **`hs` on YES rows of `b927` is a miss rate.** In P8/P8b, `hs` shrinks `cn` (prior games under the strike) toward the mid for NO legs and toward `1 - mid` for YES legs, so for a YES leg it is the own-history chance of losing. It is used only for the NO-side `hc` class, so no reported cell is affected.
7. **Width filter is `0.045 > wl`.** On cent-grid quotes that equals "under 5 cents wide" (the CLA-161 filter); a quote exactly 5 cents wide is excluded, as intended.

## (a) Files

| File | Rows | Content |
|---|---:|---|
| `s1_2526.jsonl` | 1,237 games | S1 output for `data/nba_factors/summary_slim` (2025-26 plus two stray October 2026 games and four All-Star ids; the All-Star ids are dropped in S2 and the October games are de-duplicated into season B). Per game: `g`, `d` (UTC), `TE` (game seconds), `comp[]` (team id, home/away, score), `pl[]` (`id`, `tm`, `st` starter, `sec` on-court seconds, `ns` substitution events) |
| `s1_2627.jsonl` | 344 games | Same for `data/raw/nba_v2/summary` (2026-27 through the Dec 25 ET slate). Used for features and to validate the rebuild against the box |
| `pg927.jsonl` | 34,281 | Flat player-game table, both seasons (`s` = A for 2025-26: 26,673 rows, 1,231 games; B for 2026-27: 7,608 rows, 344 games). `d` slate date (UTC minus 10 h), `ts`, `id`, `tm`, `opp`, `ha`, `st`, `min`, `pts`, `reb`, `ast` (from CLA-909 `pgA`/`pgB`), `mar`, `tot`, `ot`, `ou`, `hsp` (closing total and home spread, season B only) |
| `t927.jsonl` | 2,850 | As-of team bench state, one row per team-game with 5+ earlier games (A 2,312; B 538): `bsd`, `bmm`, `bsdnb`, `n10m`, `n10sd`, `jac`, `stchg` over the last 10; tonight `bm`, `n10`, `jact`, `stchgt`, `mar`, `tot`; season-to-date `pfm`, `pam` (8+ earlier games) |
| `p927.jsonl` | 29,067 | As-of player rows (5+ earlier appearances): `pn`, `psr`, `pmm`, `pmsd`, `pmx` over the last 10; `L[]` (12+ earlier games) with per stat `kf` (2nd lowest of last 12), `kc` (2nd highest + 1), `ln` (median line), window mean `m` and SD `sdv`, history counts `hF`, `hC`, `hM`, tonight `y` |
| `pj927.jsonl` | 29,067 | `p927` plus team state (`tn10`, `tbsd`, `tbnb`, `tjac`, `tstc`, `tbmm`), proxy expected margin `em`, and `vs` (volatile-starter flag) |
| `legs927.jsonl` | 105,665 | Box-proxy legs for players with `pmm` 15+: family `f` = C (NO ceiling, stat under `kc`), F (YES floor, stat at or above `kf`), M (more than the median line); `y` hit, `q` shrunk history rate, class fields |
| `rd927.jsonl` | 23,165 | Starter rung-depth rows (start share 0.5+, 12+ earlier games, stat mean minimums 8 / 4 / 3): `lo`, `lo2`, `hi2`, `hi` of the last 12, `m`, `sdv`, `pmm`, `pmsd`, `dm`, tonight `y` |
| `b927.jsonl` | 9,488 | Real tracked Kalshi NBA legs (CLA-625 `j625.jsonl`, panel source, points / rebounds / assists, Dec 3-25, 109 games) joined to the player's own earlier 2026-27 games: `nh`, `cn` (earlier games under the strike), `c12`, `n12`, window `lo`, `lo2`, `hi2`, `hi` |
| `out_p2_mech.json` | 2 seasons | Minutes-surge mechanism by stability class |
| `out_p3_ceil.json` | 8 | Box-proxy NO ceilings by class: `[n, hit, q, hit - q, date-clustered SE]` |
| `out_p4_wf.json` | 12 arms | Walk-forward Brier, within 2025-26 by month and season-forward to 2026-27 |
| `out_p5_floor.json` | 4 | Box-proxy YES floors by stability, bench depth, expected margin |
| `out_p5b_rungdepth.json` | 2 seasons | Rung-depth and mean-scaled tail rates: `[rate %, date-clustered SE]` |
| `out_p6_totals.json` | 2 seasons | Game-total tail rungs by starter-change and bench-SD class |
| `out_p6b_totals_split.json` | 11 cells | Starter-change total cell by season phase, with residual means and SDs |
| `out_p6c_spread_tails.json` | 2 seasons | Favourite / underdog 20+ rates by class (see defects 3) |
| `out_p6d_spread_split.json` | 10 cells | Favourite-blowout cell by season phase and proxy margin (see defect 1) |
| `out_p7_median.json` | 4 | Median-line picks (history rate 60%+) by class |
| `out_p7b_median_uncond.json` | 2 seasons | Unconditional more-rate at the own median line: `[n, hit, q, SE]` |
| `out_p8_real.json` | 1 | Real legs against the last mid: `[n, games, hit, mid, hit - mid, game-clustered SE]` |
| `out_p8b_real_wf.json` | 8 arms | Daily walk-forward of class offsets against the mid on real legs |
| `*.err` | 0 bytes each | stderr of each build; all empty |
| `cla927_minutes_stability_shadow.py` | | Prototype. **Never executed** |
| `multiple_testing_ledger.jsonl` | 1 | Ledger entry |

## (b) Programs, in run order

### S1. Minutes and starter rebuild from substitutions

Run twice with the same program:
`cat /workspace/master-betting/data/nba_factors/summary_slim/*.json | jq -c '<S1>' > R/CLA-927_scripts/s1_2526.jsonl`
`cat /workspace/master-betting/data/raw/nba_v2/summary/*.json | jq -c '<S1>' > R/CLA-927_scripts/s1_2627.jsonl`

```
def cs: (.c|tostring) as $c | if ($c|test(":")) then ($c|split(":")|((.[0]|tonumber)*60 + (.[1]|tonumber))) else ($c|tonumber? // 0) end; def ps: (if . > 4 then 2880 + (. - 5)*300 else (. - 1)*720 end); def el: (if .p > 4 then (.p|ps) + 300 - cs else (.p|ps) + 720 - cs end); (if has("header") then {d: .header.competitions[0].date, raw: .} else {d: .date, raw: .} end) | select(.d < "2026-12-27T08:00Z") | .d as $d | .raw | (if has("header") then {g: .header.id, comp: [.header.competitions[0].competitors[]|{id: (.team.id // .id), ha: .homeAway, sc: (.score|tonumber? // null)}], plays: [.plays[]|{p: .period.number, c: .clock.displayValue, t: .type.text, tm: .team.id, ath: [.participants[]?.athlete.id]}]} else {g: .id, comp: [.competitors[]|{id, ha: .homeAway, sc: (.score|tonumber? // null)}], plays: [.plays[]|{p, c, t, tm, ath}]} end) | . as $G | ([.plays[].p]|max) as $mp | (if $mp > 4 then 2880 + ($mp - 4)*300 else 2880 end) as $TE | [.plays|to_entries[]|.key as $i|.value as $v|select($v.t == "Substitution" and ($v.ath|length) == 2)|({id: $v.ath[0], k: 1, T: ($v|el), p: $v.p, tm: $v.tm, i: $i}, {id: $v.ath[1], k: 0, T: ($v|el), p: $v.p, tm: $v.tm, i: $i})] as $E | (reduce (.plays[]|select(.t != "Substitution" and .p == 1)|.ath[]?) as $a ({}; .[$a] = 1)) as $Q1 | (reduce (.plays[]|select(.t != "Substitution" and (.ath|length) > 0 and .tm != null)|{a: .ath[0], tm: .tm}) as $r ({}; .[$r.a] = {n: ((.[$r.a].n // 0) + 1), tm: $r.tm})) as $NP | ($E|map(.id)|unique) as $ids | ([$E|group_by(.id)[]|sort_by(.i)|. as $ev|$ev[0] as $f|(if $f.k == 0 then (if ($f.p == 1 or $Q1[$f.id] != null) then {on: true, t0: 0, st: 1, sec: 0} else {on: true, t0: ($f.p|ps), st: 0, sec: 0} end) else {on: false, t0: 0, st: 0, sec: 0} end) as $init|(reduce $ev[] as $e ($init; if $e.k == 1 then (if .on then (.sec += ([($e.p|ps) - .t0, 0]|max))|.t0 = $e.T else .on = true|.t0 = $e.T end) else (if .on then (.sec += ($e.T - .t0))|.on = false else (.sec += ($e.T - ($e.p|ps))) end) end)) as $z|{id: $f.id, tm: $f.tm, st: $z.st, sec: (if $z.on then $z.sec + $TE - $z.t0 else $z.sec end), ns: ($ev|length)}]) as $P | ([$NP|to_entries[]|select(.value.n > 2)|.key as $k|select(($ids|index($k)) == null)|{id: $k, tm: .value.tm, st: 1, sec: $TE, ns: 0}]) as $P2 | {g: $G.g, d: $d, TE: $TE, comp: $G.comp, pl: ($P + $P2)}
```

Algorithm in words: elapsed seconds from period and clock (12-minute quarters, 5-minute overtimes). A substitution play lists the entering athlete first and the leaving athlete second. A player whose first event is "leaving" was on court from tip if that event is in period 1 or he has any non-substitution play in period 1 (starter); otherwise he entered silently at the start of that period. "Entering" while already on means he left silently at the start of the current period; "leaving" while off means he entered silently at the start of the current period. A player with no substitution event and 3+ plays as first athlete is credited the whole game as a starter.

Sanity check on `s1_2526.jsonl` (ran, printed only): 2,469 of 2,474 team-games have exactly five starters; team seconds are within 4.9 to 5.1 times game length on 2,465 of 2,474; 54 overtime games.

### Box validation (2026-27, printed only)

`cat R/CLA-927_scripts/s1_2627.jsonl R/CLA-912_scripts/stage_a_pg.jsonl | jq -c -n '<V>'`

```
reduce inputs as $r ({bx: {}, g: []}; if ($r|has("TE")) then .g += [$r] else .bx[$r.g + "_" + $r.id] = {st: $r.st, min: $r.min} end) | .bx as $B | [.g[] | .g as $g | .pl[] | . as $p | ($B[$g + "_" + $p.id]) as $b | select($b != null and $b.min != null) | {st: $p.st, bst: $b.st, m: ($p.sec / 60), bm: $b.min}] as $J | ($B|length) as $nb | ($J|length) as $n | {box_rows: $nb, joined: $n, st_agree: (($J|map(select(.st == .bst))|length) / $n), mae: (($J|map((.m - .bm)|fabs)|add) / $n), within2: (($J|map(select(2 > ((.m - .bm)|fabs)))|length) / $n), within1: (($J|map(select(1 > ((.m - .bm)|fabs)))|length) / $n), bias: (($J|map(.m - .bm)|add) / $n), box_played_unjoined: ($nb - $n)}
```

Result: 7,578 of 7,578 box rows joined; starter agreement 99.987%; minutes MAE 0.276; within 2 minutes 99.58%; within 1 minute 99.49%; bias +0.010.

### S2. Flat two-season player-game table

`cat R/CLA-927_scripts/s1_2526.jsonl R/CLA-927_scripts/s1_2627.jsonl R/CLA-909_scripts/pgA.jsonl R/CLA-909_scripts/pgB.jsonl | jq -c -n '<S2>' > R/CLA-927_scripts/pg927.jsonl`

```
reduce inputs as $r ({st: {}, g: []}; if ($r|has("TE")) then .g += [$r] else .st[$r.g] = ({ou: $r.ou, sp: $r.sp} + (reduce $r.pl[] as $p ({}; .[$p.id] = [$p.pts, $p.reb, $p.ast]))) end) | .st as $S | .g | unique_by(.g)[] | select((.g|tonumber) > 401838143 or 401838140 > (.g|tonumber)) | . as $G | ((.d[0:16] + ":00Z")|fromdateiso8601) as $ts | (($ts - 36000)|todate|.[0:10]) as $sl | (if .d > "2026-08" then "B" else "A" end) as $s | $G.comp[0] as $c0 | $G.comp[1] as $c1 | ($S[$G.g]) as $X | $G.pl[] | . as $p | (if $c0.id == $p.tm then [$c0, $c1] elif $c1.id == $p.tm then [$c1, $c0] else null end) as $mo | select($mo != null) | {s: $s, g: $G.g, d: $sl, ts: $ts, id: $p.id, tm: $p.tm, opp: $mo[1].id, ha: $mo[0].ha, st: $p.st, min: ((($p.sec / 6)|round) / 10), pts: (($X[$p.id] // [0,0,0])[0]), reb: (($X[$p.id] // [0,0,0])[1]), ast: (($X[$p.id] // [0,0,0])[2]), mar: ($mo[0].sc - $mo[1].sc), tot: ($mo[0].sc + $mo[1].sc), ot: ($G.TE > 2880), ou: ($X.ou // null), hsp: ($X.sp // null), nostat: ($X == null)}
```

### S3a. As-of team bench state

`jq -s -c '<S3a>' R/CLA-927_scripts/pg927.jsonl > R/CLA-927_scripts/t927.jsonl`

```
def mean: (add / length); def sd: mean as $m | length as $n | if $n > 1 then (((map((. - $m) * (. - $m))|add) / ($n - 1))|sqrt) else null end; def jac($a; $b): (($a - ($a - $b))|length) as $i | (($a + $b)|unique|length) as $u | if $u > 0 then ($i / $u) else null end; group_by(.s + "_" + .tm)[] | group_by(.g) | map({s: .[0].s, g: .[0].g, tm: .[0].tm, opp: .[0].opp, ts: .[0].ts, d: .[0].d, ha: .[0].ha, mar: .[0].mar, tot: .[0].tot, ot: .[0].ot, ou: .[0].ou, hsp: .[0].hsp, bm: ((map(select(.st == 0)|.min)|add) // 0), n10: (map(select(.min > 9.99))|length), s10: (map(select(.min > 9.99)|.id)|unique), s5: (map(select(.st == 1)|.id)|unique)}) | sort_by(.ts) | . as $a | range(5; length) as $i | $a[$i] as $t | ($a[([0, $i - 10]|max):$i]) as $w | ($a[0:$i]) as $h | ($w|map(.bm)) as $bw | ($w|map(select(15 > (.mar|fabs))|.bm)) as $nb | ($w|map(.n10)) as $nw | ([range(1; $w|length) as $j | jac($w[$j].s10; $w[$j - 1].s10)]) as $jw | ([range(1; $w|length) as $j | (($w[$j].s5 - $w[$j - 1].s5)|length)]) as $sw | {k: "t", s: $t.s, g: $t.g, tm: $t.tm, opp: $t.opp, ts: $t.ts, d: $t.d, ha: $t.ha, i: $i, bsd: ($bw|sd), bmm: ($bw|mean), bsdnb: (if ($nb|length) > 3 then ($nb|sd) else null end), n10m: ($nw|mean), n10sd: ($nw|sd), jac: ($jw|mean), stchg: ($sw|mean), bm: $t.bm, n10: $t.n10, jact: jac($t.s10; $a[$i - 1].s10), stchgt: (($t.s5 - $a[$i - 1].s5)|length), mar: $t.mar, tot: $t.tot, ot: $t.ot, ou: $t.ou, hsp: $t.hsp, pfm: (if $i > 7 then ($h|map((.tot + .mar) / 2)|mean) else null end), pam: (if $i > 7 then ($h|map((.tot - .mar) / 2)|mean) else null end)}
```

### S3b. As-of player minutes stability and box-proxy rungs

`jq -s -c '<S3b>' R/CLA-927_scripts/pg927.jsonl > R/CLA-927_scripts/p927.jsonl`

```
def mean: (add / length); def sd: mean as $m | length as $n | if $n > 1 then (((map((. - $m) * (. - $m))|add) / ($n - 1))|sqrt) else null end; group_by(.s + "_" + .id)[] | sort_by(.ts) | . as $a | range(5; length) as $i | $a[$i] as $t | ($a[([0, $i - 10]|max):$i]) as $w | ($a[0:$i]) as $h | ($w|map(.min)) as $wm | {k: "p", s: $t.s, g: $t.g, d: $t.d, ts: $t.ts, id: $t.id, tm: $t.tm, opp: $t.opp, ha: $t.ha, st: $t.st, min: $t.min, mar: $t.mar, ot: $t.ot, n: $i, pn: ($w|length), psr: ($w|map(.st)|mean), pmm: ($wm|mean), pmsd: ($wm|sd), pmx: ($wm|max), L: (if $i > 11 then (($a[($i - 12):$i]) as $l | [("pts", "reb", "ast") as $k | ($l|map(.[$k])|sort) as $q | ($h|map(.[$k])) as $hh | (((($q[5] + $q[6]) / 2)|floor) + 0.5) as $ln | {k: $k, y: $t[$k], kf: $q[1], kc: ($q[10] + 1), ln: $ln, m: ($q|mean), sdv: ($q|sd), hF: ($hh|map(select(. > $q[1] - 0.5))|length), hC: ($hh|map(select($q[10] + 0.5 > .))|length), hM: ($hh|map(select(. > $ln))|length)}]) else null end)}
```

### Join team state onto player rows

`cat R/CLA-927_scripts/t927.jsonl R/CLA-927_scripts/p927.jsonl | jq -c -n '<J>' > R/CLA-927_scripts/pj927.jsonl`

```
reduce inputs as $r ({T: {}, P: []}; if $r.k == "t" then .T[$r.g + "_" + $r.tm] = {n10m: $r.n10m, bsd: $r.bsd, bsdnb: $r.bsdnb, jac: $r.jac, stchg: $r.stchg, bmm: $r.bmm, nd: (if $r.pfm != null then ($r.pfm - $r.pam) else null end)} else .P += [$r] end) | .T as $T | .P[] | ($T[.g + "_" + .tm]) as $a | ($T[.g + "_" + .opp]) as $o | . + {tn10: ($a.n10m // null), tbsd: ($a.bsd // null), tbnb: ($a.bsdnb // null), tjac: ($a.jac // null), tstc: ($a.stchg // null), tbmm: ($a.bmm // null), em: (if ($a.nd != null and $o.nd != null) then ($a.nd - $o.nd + (if .ha == "home" then 2.5 else (0 - 2.5) end)) else null end), vs: (if (.pn > 4 and .psr > 0.499 and .pmsd > 5.9999) then 1 else 0 end)}
```

### Box-proxy legs

`jq -c '<LEGS>' R/CLA-927_scripts/pj927.jsonl > R/CLA-927_scripts/legs927.jsonl`

```
def r2: ((. * 100|round) / 100); select(.L != null and .pmm > 14.999) | . as $p | (if .psr > 0.499 then 1 else 0 end) as $sr | .L[] | . as $e | ({pts: [12, 8, 7.5], reb: [5, 3, 3.5], ast: [4, 3, 2.5]}[$e.k]) as $m | ((if $e.kc > $m[0] - 0.5 then {f: "C", y: (if $e.kc > $e.y then 1 else 0 end), q: (($e.hC + 7) / ($p.n + 8)), rg: $e.kc} else empty end), (if $e.kf > $m[1] - 0.5 then {f: "F", y: (if $e.y > $e.kf - 0.5 then 1 else 0 end), q: (($e.hF + 7) / ($p.n + 8)), rg: $e.kf} else empty end), (if $e.ln > $m[2] - 0.01 then {f: "M", y: (if $e.y > $e.ln then 1 else 0 end), q: (($e.hM + 4) / ($p.n + 8)), rg: $e.ln} else empty end)) + {s: $p.s, d: $p.d, id: $p.id, tm: $p.tm, k: $e.k, sr: $sr, vs: $p.vs, st: $p.st, n: $p.n, pmm: ($p.pmm|r2), pmsd: ($p.pmsd|r2), pmx: $p.pmx, tn10: $p.tn10, tbsd: (if $p.tbsd != null then ($p.tbsd|r2) else null end), tjac: (if $p.tjac != null then ($p.tjac|r2) else null end), tstc: (if $p.tstc != null then ($p.tstc|r2) else null end), em: (if $p.em != null then ($p.em|r2) else null end), dm: (($p.min - $p.pmm)|r2), mar: $p.mar, m: ($e.m|r2), sdv: ($e.sdv|r2)} | .q = ((.q * 10000|round) / 10000)
```

Rung minimums: ceilings `kc` 12 / 5 / 4, floors `kf` 8 / 3 / 3, median line 7.5 / 3.5 / 2.5 (points / rebounds / assists). `q` is the whole-season history rate shrunk with 8 pseudo-games at 0.875 (C, F) or 0.5 (M). Under exchangeable games a rung at the 2nd highest or 2nd lowest of 12 is cleared 11 times in 13 (84.6%), plus ties.

### P1. Team bench persistence (printed only, no output file)

`jq -s -c '<P1>' R/CLA-927_scripts/t927.jsonl`

```
def corr(f; g): [.[]|select((f) != null and (g) != null)|[f, g]] as $p | ($p|length) as $n | (($p|map(.[0])|add) / $n) as $mx | (($p|map(.[1])|add) / $n) as $my | ($p|map((.[0] - $mx) * (.[1] - $my))|add) as $sxy | ($p|map((.[0] - $mx) * (.[0] - $mx))|add) as $sxx | ($p|map((.[1] - $my) * (.[1] - $my))|add) as $syy | [$n, ((($sxy / (($sxx * $syy)|sqrt)) * 1000|round) / 1000)]; def ms(f): [.[]|f|select(. != null)] as $v | (($v|add) / ($v|length)) as $m | [(($m * 100|round) / 100), (((($v|map((. - $m) * (. - $m))|add) / (($v|length) - 1))|sqrt) * 100|round) / 100]; [("A", "B") as $s | map(select(.s == $s)) | sort_by(.ts) | . as $R | {s: $s, n: length, bsd: ms(.bsd), n10m: ms(.n10m), jac: ms(.jac), stchg: ms(.stchg), bsd_absdev: corr(.bsd; ((.bm - .bmm)|fabs)), bsd_absdev_h1: ($R[0:((length / 2)|floor)]|corr(.bsd; ((.bm - .bmm)|fabs))), bsd_absdev_h2: ($R[((length / 2)|floor):]|corr(.bsd; ((.bm - .bmm)|fabs))), bsd_absdev_nonblow: (map(select(15 > (.mar|fabs)))|corr(.bsd; ((.bm - .bmm)|fabs))), bsdnb_absdev: corr(.bsdnb; ((.bm - .bmm)|fabs)), jac_jact: corr(.jac; .jact), stchg_stchgt: corr(.stchg; .stchgt), n10m_n10: corr(.n10m; .n10), n10sd_absn10: corr(.n10sd; ((.n10 - .n10m)|fabs)), bmm_bm: corr(.bmm; .bm), sdev_absmar: corr((.bm - .bmm); (.mar|fabs)), n10m_bmm: corr(.n10m; .bmm), blow_share: ((map(select((.mar|fabs) > 14.5))|length) / length), absdev_nonblow: (map(select(15 > (.mar|fabs)))|ms((.bm - .bmm)|fabs)), absdev_blow: (map(select((.mar|fabs) > 14.5))|ms((.bm - .bmm)|fabs)), sdev_nonblow: (map(select(15 > (.mar|fabs)))|ms(.bm - .bmm)), sdev_blow: (map(select((.mar|fabs) > 14.5))|ms(.bm - .bmm))}]
```

Printed result (correlations as `[n, r]`, moments as `[mean, SD]`):

| Measure | 2025-26 (2,312) | 2026-27 (538) |
|---|---|---|
| `bsd` | 14.48, 3.92 | 13.86, 4.37 |
| `n10m` | 9.22, 0.53 | 9.31, 0.57 |
| `jac` | 0.77, 0.07 | 0.78, 0.07 |
| `stchg` | 0.78, 0.45 | 0.69, 0.43 |
| `bsd` vs tonight absolute deviation | 0.060 | 0.090 |
| first half, second half | 0.006, 0.057 | 0.087, 0.091 |
| non-blowout games tonight | 0.104 (1,447) | 0.162 (377) |
| `bsdnb` vs absolute deviation | 0.058 (2,170) | 0.036 (505) |
| `jac` vs tonight overlap | 0.190 | 0.213 |
| `stchg` vs tonight starter changes | 0.293 | 0.187 |
| `n10m` vs tonight count | 0.405 | 0.405 |
| `n10sd` vs absolute count deviation | 0.074 | 0.080 |
| `bmm` vs tonight bench minutes | 0.367 | 0.432 |
| signed deviation vs absolute margin | 0.448 | 0.513 |
| `n10m` vs `bmm` | 0.779 | 0.852 |
| blowout share (margin 15+) | 37.4% | 29.9% |
| mean absolute deviation: non-blowout, blowout | 12.07, 14.72 | 11.56, 13.99 |
| mean signed deviation: non-blowout, blowout | -4.91, +8.44 | -5.54, +10.08 |

### P2. Minutes-surge mechanism

`jq -s -c '<P2>' R/CLA-927_scripts/pj927.jsonl > R/CLA-927_scripts/out_p2_mech.json`

```
def r3: ((. * 1000|round) / 1000); def cell: if length == 0 then null else {n: length, up8: (((map(select(.min - .pmm > 7.999))|length) / length)|r3), dn8: (((map(select(.pmm - .min > 7.999))|length) / length)|r3), up4: (((map(select(.min - .pmm > 3.999))|length) / length)|r3), dn4: (((map(select(.pmm - .min > 3.999))|length) / length)|r3), mdm: (((map(.min - .pmm)|add) / length)|r3), mad: (((map((.min - .pmm)|fabs)|add) / length)|r3)} end; [("A", "B") as $s | map(select(.s == $s and .pn > 4 and .psr > 0.499)) | {s: $s, vs1: (map(select(.vs == 1))|cell), vs0: (map(select(.vs == 0))|cell), sd_lt3: (map(select(3 > .pmsd))|cell), sd_3_45: (map(select(.pmsd > 2.9999 and 4.5 > .pmsd))|cell), sd_45_6: (map(select(.pmsd > 4.4999 and 6 > .pmsd))|cell), sd_6_8: (map(select(.pmsd > 5.9999 and 8 > .pmsd))|cell), sd_8p: (map(select(.pmsd > 7.9999))|cell), star_stable: (map(select(.pmm > 29.99 and 3.5 > .pmsd))|cell), star_mid: (map(select(.pmm > 29.99 and .pmsd > 3.4999 and 6 > .pmsd))|cell), star_vol: (map(select(.pmm > 29.99 and .pmsd > 5.9999))|cell), star_em_lt4: (map(select(.pmm > 29.99 and .em != null and 4 > (.em|fabs)))|cell), star_em_4_8: (map(select(.pmm > 29.99 and .em != null and (.em|fabs) > 3.9999 and 8 > (.em|fabs)))|cell), star_em_8_12: (map(select(.pmm > 29.99 and .em != null and (.em|fabs) > 7.9999 and 12 > (.em|fabs)))|cell), star_em_12p: (map(select(.pmm > 29.99 and .em != null and (.em|fabs) > 11.9999))|cell)}]
```

### P3. Box-proxy NO ceilings by class

`jq -s -c '<P3>' R/CLA-927_scripts/legs927.jsonl > R/CLA-927_scripts/out_p3_ceil.json`

```
def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.q)|add) / $n) as $q | (((group_by(.d)|map(((map(.y)|add) - (length * $h)))|map(. * .)|add)|sqrt) / $n) as $se | [$n, (($h * 1000|round) / 10), (($q * 1000|round) / 10), ((($h - $q) * 1000|round) / 10), (($se * 1000|round) / 10)] end; map(select(.f == "C")) as $C | [("A", "B") as $s | ("all", "pts", "reb", "ast") as $k | ($C|map(select(.s == $s and ($k == "all" or .k == $k)))) as $R | ($R|map(select(.sr == 1))) as $S | {s: $s, k: $k, st_all: ($S|o), vs1: ($S|map(select(.vs == 1))|o), vs0: ($S|map(select(.vs == 0))|o), sd_lt3: ($S|map(select(3 > .pmsd))|o), sd_3_45: ($S|map(select(.pmsd > 2.9999 and 4.5 > .pmsd))|o), sd_45_6: ($S|map(select(.pmsd > 4.4999 and 6 > .pmsd))|o), sd_6_8: ($S|map(select(.pmsd > 5.9999 and 8 > .pmsd))|o), sd_8p: ($S|map(select(.pmsd > 7.9999))|o), bench_vol: ($R|map(select(.sr == 0 and .pmsd > 5.9999))|o), bench_stab: ($R|map(select(.sr == 0 and 6 > .pmsd))|o), deep: ($S|map(select(.tn10 != null and .tn10 > 9.5999))|o), notdeep: ($S|map(select(.tn10 != null and 9.5999 > .tn10))|o)}]
```

The SE in `o` is the date-clustered SE of the hit rate (not of hit minus `q`).

### P4. Walk-forward Brier (within 2025-26 by month; season-forward 2025-26 to 2026-27)

`jq -s -c '<P4>' R/CLA-927_scripts/legs927.jsonl > R/CLA-927_scripts/out_p4_wf.json` (background, under two minutes)

```
def clip: if . > 0.995 then 0.995 elif 0.005 > . then 0.005 else . end; def cls($a): if $a == "vs" then (.vs|tostring) elif $a == "sd5" then (if 3 > .pmsd then "a" elif 4.5 > .pmsd then "b" elif 6 > .pmsd then "c" elif 8 > .pmsd then "d" else "e" end) elif $a == "deep" then (if .tn10 == null then "x" elif .tn10 > 9.5999 then "1" else "0" end) elif $a == "em" then (if .em == null then "x" elif 4 > (.em|fabs) then "a" elif 8 > (.em|fabs) then "b" elif 12 > (.em|fabs) then "c" else "d" end) elif $a == "bsd" then (if .tbsd == null then "x" elif 12.5 > .tbsd then "a" elif 16 > .tbsd then "b" else "c" end) else "0" end; def pop($p): if $p == "Cst" then (.f == "C" and .sr == 1) elif $p == "Fstar" then (.f == "F" and .sr == 1 and .pmm > 27.999) elif $p == "Fst" then (.f == "F" and .sr == 1 and .pmm > 19.999) else (.f == "M") end; def wfx($TR; $TE; $a): if ($TR|length) == 0 then [] else (($TR|map(.y - .q)|add) / ($TR|length)) as $m0 | ($TR|group_by(cls($a))|map({key: (.[0]|cls($a)), value: (((map(.y - .q)|add) + 50 * $m0) / (length + 50))})|from_entries) as $sh | ($TE|map(. as $l | ($l|cls($a)) as $c | (($l.q + $m0)|clip) as $p0 | (($l.q + ($sh[$c] // $m0))|clip) as $p1 | {d: $l.d, bq: (($l.y - $l.q) * ($l.y - $l.q)), b0: (($l.y - $p0) * ($l.y - $p0)), b1: (($l.y - $p1) * ($l.y - $p1))})) end; def st: if length == 0 then null else length as $n | ((map(.b1 - .b0)|add) / $n) as $md | (((group_by(.d)|map((map(.b1 - .b0)|add) - (length * $md))|map(. * .)|add)|sqrt) / $n) as $se | {n: $n, bq: ((((map(.bq)|add) / $n) * 100000|round) / 100000), b0: ((((map(.b0)|add) / $n) * 100000|round) / 100000), b1: ((((map(.b1)|add) / $n) * 100000|round) / 100000), d: (($md * 1000000|round) / 1000000), t: (if $se > 0 then ((($md / $se) * 100|round) / 100) else null end)} end; . as $ALL | [(["Cst", "vs"], ["Cst", "sd5"], ["Cst", "deep"], ["Cst", "bsd"], ["Fstar", "vs"], ["Fstar", "sd5"], ["Fstar", "deep"], ["Fstar", "em"], ["Fstar", "bsd"], ["Fst", "deep"], ["Fst", "sd5"], ["M", "vs"]) as $arm | ($ALL|map(select(pop($arm[0])))) as $P | ($P|map(select(.s == "A"))) as $A | ($P|map(select(.s == "B"))) as $B | {pop: $arm[0], a: $arm[1], withinA: ([("2025-12", "2026-01", "2026-02", "2026-03", "2026-04") as $mth | wfx($A|map(select(($mth + "-01") > .d)); $A|map(select(.d[0:7] == $mth)); $arm[1])]|add|st), seasonfwd: (wfx($A; $B; $arm[1])|st)}]
```

Arms: base probability `p0` = `q` plus the training-window mean miss; feature probability `p1` = `q` plus the class mean miss shrunk toward the overall mean with 50 pseudo-legs. `d` = Brier(`p1`) minus Brier(`p0`); negative means the class helps. `t` is date-clustered. The `M` population is every median leg scored as "more", not the 60%+ picks of P7.

### P5. Box-proxy YES floors

`jq -s -c '<P5>' R/CLA-927_scripts/legs927.jsonl > R/CLA-927_scripts/out_p5_floor.json`

```
def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.q)|add) / $n) as $q | (((group_by(.d)|map(((map(.y)|add) - (length * $h)))|map(. * .)|add)|sqrt) / $n) as $se | [$n, (($h * 1000|round) / 10), (($q * 1000|round) / 10), ((($h - $q) * 1000|round) / 10), (($se * 1000|round) / 10)] end; map(select(.f == "F" and .sr == 1)) as $F | ($F|map(select(.s == "A" and .pmm > 27.999 and .tbsd != null)|.tbsd)|sort) as $b | ($b[((($b|length) / 3)|floor)]) as $b1 | ($b[((($b|length) * 2 / 3)|floor)]) as $b2 | [("A", "B") as $s | ("star", "start") as $pop | ($F|map(select(.s == $s and (if $pop == "star" then .pmm > 27.999 else .pmm > 19.999 end)))) as $R | {s: $s, pop: $pop, cuts: [$b1, $b2], all: ($R|o), pts: ($R|map(select(.k == "pts"))|o), reb: ($R|map(select(.k == "reb"))|o), ast: ($R|map(select(.k == "ast"))|o), sd_stable: ($R|map(select(3.5 > .pmsd))|o), sd_mid: ($R|map(select(.pmsd > 3.4999 and 6 > .pmsd))|o), sd_vol: ($R|map(select(.pmsd > 5.9999))|o), deep: ($R|map(select(.tn10 != null and .tn10 > 9.5999))|o), notdeep: ($R|map(select(.tn10 != null and 9.5999 > .tn10))|o), bsd_lo: ($R|map(select(.tbsd != null and $b1 > .tbsd))|o), bsd_mid: ($R|map(select(.tbsd != null and .tbsd > $b1 - 0.000001 and $b2 > .tbsd))|o), bsd_hi: ($R|map(select(.tbsd != null and .tbsd > $b2 - 0.000001))|o), jac_lo: ($R|map(select(.tjac != null and 0.74 > .tjac))|o), jac_hi: ($R|map(select(.tjac != null and .tjac > 0.8099))|o), em_lt4: ($R|map(select(.em != null and 4 > (.em|fabs)))|o), em_4_8: ($R|map(select(.em != null and (.em|fabs) > 3.9999 and 8 > (.em|fabs)))|o), em_8_12: ($R|map(select(.em != null and (.em|fabs) > 7.9999 and 12 > (.em|fabs)))|o), em_12p: ($R|map(select(.em != null and (.em|fabs) > 11.9999))|o), fav12: ($R|map(select(.em != null and .em > 11.9999))|o), dog12: ($R|map(select(.em != null and (0 - 11.9999) > .em))|o)}]
```

The `bsd` tercile cuts (12.5, 16.07) come from 2025-26 star legs and are applied to both seasons.

### P5b. Rung depth and mean-scaled tails

Build: `jq -s -c '<RD>' R/CLA-927_scripts/pg927.jsonl > R/CLA-927_scripts/rd927.jsonl`

```
def mean: (add / length); def sd: mean as $m | length as $n | if $n > 1 then (((map((. - $m) * (. - $m))|add) / ($n - 1))|sqrt) else null end; group_by(.s + "_" + .id)[] | sort_by(.ts) | . as $a | range(12; length) as $i | $a[$i] as $t | ($a[($i - 10):$i]) as $w | ($w|map(.min)) as $wm | ($w|map(.st)|mean) as $psr | select($psr > 0.499) | ($wm|mean) as $pmm | ($wm|sd) as $pmsd | ($a[($i - 12):$i]) as $l | ("pts", "reb", "ast") as $k | ($l|map(.[$k])|sort) as $q | ($q|mean) as $m | select($m > (if $k == "pts" then 7.999 elif $k == "reb" then 3.999 else 2.999 end)) | {s: $t.s, d: $t.d, id: $t.id, k: $k, y: $t[$k], lo: $q[0], lo2: $q[1], hi2: $q[10], hi: $q[11], m: (($m * 100|round) / 100), sdv: ((($q|sd) * 100|round) / 100), pmm: (($pmm * 10|round) / 10), pmsd: (($pmsd * 100|round) / 100), dm: ((($t.min - $pmm) * 10|round) / 10)}
```

Aggregate: `jq -s -c '<RDA>' R/CLA-927_scripts/rd927.jsonl > R/CLA-927_scripts/out_p5b_rungdepth.json`

```
def rt(f): length as $n | ((map(select(f))|length) / $n) as $h | (((group_by(.d)|map((map(select(f))|length) - (length * $h))|map(. * .)|add)|sqrt) / $n) as $se | [(($h * 1000|round) / 10), (($se * 1000|round) / 10)]; def cell: if length == 0 then null else {n: length, F2: rt(.y > .lo2 - 0.5), F1: rt(.y > .lo - 0.5), F0: rt(.y > .lo - (if .k == "pts" then 2.5 else 1.5 end)), C2: rt(.hi2 + 0.5 > .y), C1: rt(.hi + 0.5 > .y), C0: rt(.hi + (if .k == "pts" then 2.5 else 1.5 end) > .y), X14: rt(.y > 1.4 * .m), X16: rt(.y > 1.6 * .m), X18: rt(.y > 1.8 * .m), U06: rt(0.6 * .m > .y), U05: rt(0.5 * .m > .y), Z15: rt(.sdv > 0 and ((.y - .m) / .sdv) > 1.5), Zm15: rt(.sdv > 0 and ((.m - .y) / .sdv) > 1.5)} end; [("A", "B") as $s | map(select(.s == $s)) | {s: $s, st_all: cell, st_vs1: (map(select(.pmsd > 5.9999))|cell), st_vs0: (map(select(6 > .pmsd))|cell), pts_vs1: (map(select(.k == "pts" and .pmsd > 5.9999))|cell), pts_vs0: (map(select(.k == "pts" and 6 > .pmsd))|cell), star_all: (map(select(.pmm > 27.999))|cell), star_stable: (map(select(.pmm > 27.999 and 3.5 > .pmsd))|cell), star_mid: (map(select(.pmm > 27.999 and .pmsd > 3.4999 and 6 > .pmsd))|cell), star_vol: (map(select(.pmm > 27.999 and .pmsd > 5.9999))|cell)}]
```

Rungs: F2 at or above the 2nd lowest of 12, F1 at or above the lowest, F0 at or above the lowest minus 2 points (minus 1 rebound or assist). C2 at or under the 2nd highest, C1 at or under the highest, C0 at or under the highest plus 2 (plus 1). X14/X16/X18 are exceedances of 1.4, 1.6, 1.8 times the 12-game mean; U06/U05 are shortfalls under 0.6 and 0.5 times the mean; Z15/Zm15 are 1.5 own-SD moves up and down. Every `rd927` row is a starter with a full 10-game minutes window, so `st_vs1` equals the volatile-starter flag.

### P6. Game-total tail rungs

`jq -s -c '<P6>' R/CLA-927_scripts/t927.jsonl > R/CLA-927_scripts/out_p6_totals.json`

```
def cell($X): {n: ($X|length), y25: ($X|map(select(.tot > .E - 25))|length), y20: ($X|map(select(.tot > .E - 20))|length), y15: ($X|map(select(.tot > .E - 15))|length), n15: ($X|map(select(.E + 15 > .tot))|length), n20: ($X|map(select(.E + 20 > .tot))|length), n25: ($X|map(select(.E + 25 > .tot))|length), me: (if ($X|length) > 0 then (((($X|map(.tot - .E)|add) / ($X|length)) * 100|round) / 100) else null end), o: ($X|map(select(.ou != null))|length), oy25: ($X|map(select(.ou != null and .tot > .ou - 25))|length), oy20: ($X|map(select(.ou != null and .tot > .ou - 20))|length), on20: ($X|map(select(.ou != null and .ou + 20 > .tot))|length), on25: ($X|map(select(.ou != null and .ou + 25 > .tot))|length)}; [group_by(.g)[]|select(length == 2 and .[0].pfm != null and .[1].pfm != null)|{s: .[0].s, d: .[0].d, g: .[0].g, tot: .[0].tot, ou: .[0].ou, E: ((.[0].pfm + .[1].pam + .[1].pfm + .[0].pam) / 2), stc: ((.[0].stchg + .[1].stchg) / 2), bsd: ((.[0].bsd + .[1].bsd) / 2), n10: ((.[0].n10m + .[1].n10m) / 2), jac: ((.[0].jac + .[1].jac) / 2)}] as $G | [("A", "B") as $s | ($G|map(select(.s == $s))) as $R | ($R|map(.stc)|sort) as $q | ($q[((($q|length) / 3)|floor)]) as $c1 | ($q[((($q|length) * 2 / 3)|floor)]) as $c2 | ($R|map(.bsd)|sort) as $b | ($b[((($b|length) / 3)|floor)]) as $b1 | ($b[((($b|length) * 2 / 3)|floor)]) as $b2 | {s: $s, n: ($R|length), cuts: [$c1, $c2], all: cell($R), stc_lo: cell($R|map(select($c1 > .stc))), stc_mid: cell($R|map(select(.stc > $c1 - 0.0000001 and $c2 > .stc))), stc_hi: cell($R|map(select(.stc > $c2 - 0.0000001))), stc_hi089: cell($R|map(select(.stc > 0.8899))), stc_rest089: cell($R|map(select(0.8899 > .stc))), bsd_lo: cell($R|map(select($b1 > .bsd))), bsd_mid: cell($R|map(select(.bsd > $b1 - 0.0000001 and $b2 > .bsd))), bsd_hi: cell($R|map(select(.bsd > $b2 - 0.0000001)))}]
```

`E` is the proxy expected total from season-to-date points for and against (both teams need 8+ earlier games). `ou` (closing total) exists in season B only. `stc` is the mean of the two teams' starter-change rates; 0.89 is the CLA-161 cut.

### P6b. Starter-change total cell by season phase

`jq -s -c '<P6b>' R/CLA-927_scripts/t927.jsonl > R/CLA-927_scripts/out_p6b_totals_split.json`

```
def r2: ((. * 100|round) / 100); def cell($X): if ($X|length) == 0 then null else ($X|length) as $n | (($X|map(.tot - .E)|add) / $n) as $m | {n: $n, y20: ($X|map(select(.tot > .E - 20))|length), y15: ($X|map(select(.tot > .E - 15))|length), n20: ($X|map(select(.E + 20 > .tot))|length), me: ($m|r2), sd: ((($X|map((.tot - .E - $m) * (.tot - .E - $m))|add) / ($n - 1))|sqrt|r2), mo: (if ($X|map(select(.ou != null))|length) > 0 then ((($X|map(select(.ou != null)|(.tot - .ou))|add) / ($X|map(select(.ou != null))|length))|r2) else null end), sdo: (if ($X|map(select(.ou != null))|length) > 1 then (($X|map(select(.ou != null)|(.tot - .ou))) as $v | (($v|add) / ($v|length)) as $mm | ((($v|map((. - $mm) * (. - $mm))|add) / (($v|length) - 1))|sqrt|r2)) else null end)} end; [group_by(.g)[]|select(length == 2 and .[0].pfm != null and .[1].pfm != null)|{s: .[0].s, d: .[0].d, g: .[0].g, tot: .[0].tot, ou: .[0].ou, E: ((.[0].pfm + .[1].pam + .[1].pfm + .[0].pam) / 2), stc: ((.[0].stchg + .[1].stchg) / 2)}] as $G | {A_early_hi: cell($G|map(select(.s == "A" and "2026-02-01" > .d and .stc > 0.8899))), A_early_rest: cell($G|map(select(.s == "A" and "2026-02-01" > .d and 0.8899 > .stc))), A_late_hi: cell($G|map(select(.s == "A" and .d > "2026-01-31" and .stc > 0.8899))), A_late_rest: cell($G|map(select(.s == "A" and .d > "2026-01-31" and 0.8899 > .stc))), A_octdec_hi: cell($G|map(select(.s == "A" and "2025-12-26" > .d and .stc > 0.8899))), A_octdec_rest: cell($G|map(select(.s == "A" and "2025-12-26" > .d and 0.8899 > .stc))), B_hi: cell($G|map(select(.s == "B" and .stc > 0.8899))), B_rest: cell($G|map(select(.s == "B" and 0.8899 > .stc))), A_hi12: cell($G|map(select(.s == "A" and .stc > 1.1999))), A_all: cell($G|map(select(.s == "A"))), B_all: cell($G|map(select(.s == "B")))}
```

### P6c. Alt-spread tail rates by class

`jq -s -c '<P6c>' R/CLA-927_scripts/t927.jsonl > R/CLA-927_scripts/out_p6c_spread_tails.json`

```
def cell($X): {n: ($X|length), nofav20: ($X|map(select(20 > .fm))|length), nodog20: ($X|map(select(.fm > (0 - 20)))|length), blow20: ($X|map(select((.fm|fabs) > 19.5))|length)}; [group_by(.g)[]|select(length == 2 and .[0].pfm != null and .[1].pfm != null)|(if .[0].ha == "home" then [.[0], .[1]] else [.[1], .[0]] end) as $p | (($p[0].pfm - $p[0].pam) - ($p[1].pfm - $p[1].pam) + 2.5) as $emh | {s: $p[0].s, d: $p[0].d, emh: $emh, fm: (if $emh > 0 then $p[0].mar else $p[1].mar end), stc: (($p[0].stchg + $p[1].stchg) / 2), bsd: (($p[0].bsd + $p[1].bsd) / 2), n10: (($p[0].n10m + $p[1].n10m) / 2)}] as $G | [("A", "B") as $s | ($G|map(select(.s == $s))) as $R | {s: $s, all: cell($R), bsd_lo: cell($R|map(select(12.5 > .bsd))), bsd_mid: cell($R|map(select(.bsd > 12.4999 and 16 > .bsd))), bsd_hi: cell($R|map(select(.bsd > 15.9999))), stc_hi: cell($R|map(select(.stc > 0.8899))), stc_rest: cell($R|map(select(0.8899 > .stc))), n10_hi: cell($R|map(select(.n10 > 9.4999))), n10_lo: cell($R|map(select(9.4999 > .n10 or .n10 == 9.4999)))}]
```

The favourite is the side with the larger proxy net rating (home gets 2.5), not the closing-line favourite. `fm` is that side's final margin. `nofav20` = favourite won by fewer than 20 (or lost); `nodog20` = underdog did not win by 20+.

### P6d. Favourite-blowout cell by phase and proxy margin

`jq -s -c '<P6d>' R/CLA-927_scripts/t927.jsonl > R/CLA-927_scripts/out_p6d_spread_split.json`

```
def cell($X): {n: ($X|length), nofav20: ($X|map(select(20 > .fm))|length), fav_win: ($X|map(select(.fm > 0))|length), mfm: (if ($X|length) > 0 then (((($X|map(.fm)|add) / ($X|length)) * 100|round) / 100) else null end), mem: (if ($X|length) > 0 then (((($X|map(.em)|add) / ($X|length)) * 100|round) / 100) else null end), res20: ($X|map(select(.fm - .em > 14.999))|length)}; [group_by(.g)[]|select(length == 2 and .[0].pfm != null and .[1].pfm != null)|(if .[0].ha == "home" then [.[0], .[1]] else [.[1], .[0]] end) as $p | (($p[0].pfm - $p[0].pam) - ($p[1].pfm - $p[1].pam) + 2.5) as $emh | {s: $p[0].s, d: $p[0].d, em: ($emh|fabs), fm: (if $emh > 0 then $p[0].mar else $p[1].mar end), stc: (($p[0].stchg + $p[1].stchg) / 2)}] as $G | {A_early_hi: cell($G|map(select(.s == "A" and "2026-02-01" > .d and .stc > 0.8899))), A_early_rest: cell($G|map(select(.s == "A" and "2026-02-01" > .d and 0.8899 > .stc))), A_late_hi: cell($G|map(select(.s == "A" and .d > "2026-01-31" and .stc > 0.8899))), A_late_rest: cell($G|map(select(.s == "A" and .d > "2026-01-31" and 0.8899 > .stc))), A_hi_em_lt6: cell($G|map(select(.s == "A" and .stc > 0.8899 and 6 > .em))), A_rest_em_lt6: cell($G|map(select(.s == "A" and 0.8899 > .stc and 6 > .em))), A_hi_em_6p: cell($G|map(select(.s == "A" and .stc > 0.8899 and .em > 5.9999))), A_rest_em_6p: cell($G|map(select(.s == "A" and 0.8899 > .stc and .em > 5.9999))), B_hi: cell($G|map(select(.s == "B" and .stc > 0.8899))), B_rest: cell($G|map(select(.s == "B" and 0.8899 > .stc)))}
```

Here `em` is the favourite's proxy expected margin (absolute value). `res20` is 15+ over that margin (defect 1).

### P7. Median-line picks by class (Dabble proxy)

`jq -s -c '<P7>' R/CLA-927_scripts/legs927.jsonl > R/CLA-927_scripts/out_p7_median.json`

```
def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.q)|add) / $n) as $q | (((group_by(.d)|map(((map(.y)|add) - (length * $h)))|map(. * .)|add)|sqrt) / $n) as $se | [$n, (($h * 1000|round) / 10), (($q * 1000|round) / 10), ((($h - $q) * 1000|round) / 10), (($se * 1000|round) / 10)] end; map(select(.f == "M")) as $M | [("A", "B") as $s | ("more", "less") as $side | ($M|map(select(.s == $s)|if $side == "more" then select(.q > 0.5999) else (select(0.4001 > .q)|.y = (1 - .y)|.q = (1 - .q)) end)) as $R | {s: $s, side: $side, all: ($R|o), vs1: ($R|map(select(.sr == 1 and .vs == 1))|o), vs0: ($R|map(select(.sr == 1 and .vs == 0))|o), bench: ($R|map(select(.sr == 0))|o), bench_vol: ($R|map(select(.sr == 0 and .pmsd > 5.9999))|o), deep: ($R|map(select(.tn10 != null and .tn10 > 9.5999))|o), notdeep: ($R|map(select(.tn10 != null and 9.5999 > .tn10))|o), bsd_hi: ($R|map(select(.tbsd != null and .tbsd > 15.9999))|o), bsd_lo: ($R|map(select(.tbsd != null and 12.5 > .tbsd))|o), em_12p: ($R|map(select(.em != null and (.em|fabs) > 11.9999))|o), em_lt4: ($R|map(select(.em != null and 4 > (.em|fabs)))|o)}]
```

A "more" pick is a median leg whose history rate is 60%+; a "less" pick is one whose history rate is 40% or lower (hit and price flipped). The line is the player's own 12-game median, not a Dabble line.

### P7b. Unconditional more-rate at the own median line

`jq -s -c '<P7b>' R/CLA-927_scripts/legs927.jsonl > R/CLA-927_scripts/out_p7b_median_uncond.json`

```
def o: if length == 0 then null else length as $n | ((map(.y)|add) / $n) as $h | ((map(.q)|add) / $n) as $q | (((group_by(.d)|map(((map(.y)|add) - (length * $h)))|map(. * .)|add)|sqrt) / $n) as $se | [$n, (($h * 1000|round) / 10), (($q * 1000|round) / 10), (($se * 1000|round) / 10)] end; map(select(.f == "M")) as $M | [("A", "B") as $s | ($M|map(select(.s == $s))) as $R | {s: $s, all: ($R|o), vs1: ($R|map(select(.sr == 1 and .vs == 1))|o), vs0: ($R|map(select(.sr == 1 and .vs == 0))|o), bench: ($R|map(select(.sr == 0))|o), q_lt40_vs1: ($R|map(select(.sr == 1 and .vs == 1 and 0.4001 > .q))|length), q_lt40_vs0: ($R|map(select(.sr == 1 and .vs == 0 and 0.4001 > .q))|length)}]
```

Output cells here are `[n, more-rate %, mean q %, SE]` (four values, no residual).

### P8 join. Real priced legs to own history (the version that ran clean)

`cat R/CLA-927_scripts/pg927.jsonl R/CLA-625_scripts/j625.jsonl | jq -c -n '<B>' > R/CLA-927_scripts/b927.jsonl`

```
reduce inputs as $r ({H: {}, L: []}; if ($r|has("src")) then (if ($r.src == "panel" and $r.id != null and ($r.mk == "player_points" or $r.mk == "player_rebounds" or $r.mk == "player_assists")) then .L += [$r] else . end) elif $r.s == "B" then .H[$r.id] += [[$r.d, $r.pts, $r.reb, $r.ast]] else . end) | .H as $H | .L[] | . as $l | ({player_points: 1, player_rebounds: 2, player_assists: 3}[$l.mk]) as $ix | ([($H[$l.id] // [])[] | select($l.sd > .[0])]|sort_by(.[0])) as $h | select(($h|length) > 7) | ($h|map(.[$ix])) as $all | ($all[([0, ($all|length) - 12]|max):]|sort) as $q | {sd: $l.sd, g: $l.g, id: $l.id, mk: $l.mk, side: $l.side, thr: $l.thr, ask: $l.ask, ml: $l.ml, wl: $l.wl, hit: $l.hit, psr: $l.psr, pmm: $l.pmm, pmsd: $l.pmsd, pn: $l.pn, n10: $l.b.n10m, pts: $l.pts, nh: ($all|length), cn: ($all|map(select($l.thr > .))|length), c12: ($q|map(select($l.thr > .))|length), n12: ($q|length), hi2: $q[(($q|length) - 2)], hi: $q[(($q|length) - 1)], lo2: $q[1], lo: $q[0]}
```

Check (ran, printed only): 9,488 legs, Dec 3 to Dec 25, 109 games. Strike convention: NO wins when the stat is under `thr` on 1,741 of 1,756 points NO legs with a box value; YES wins at or above `thr` on 926 of 929. Counts: assists NO 1,619 / YES 890; points NO 2,188 / YES 1,159; rebounds NO 2,144 / YES 1,488.

### P8. Real legs against the last mid, by flag and own-window rung depth

`jq -s -c '<P8>' R/CLA-927_scripts/b927.jsonl > R/CLA-927_scripts/out_p8_real.json`

```
def o: if length == 0 then null else length as $n | ((map(.hit)|add) / $n) as $h | ((map(.ml)|add) / $n) as $q | (((group_by(.g)|map((map(.hit - .ml)|add) - (length * ($h - $q)))|map(. * .)|add)|sqrt) / $n) as $se | [$n, (map(.g)|unique|length), (($h * 1000|round) / 10), (($q * 1000|round) / 10), ((($h - $q) * 1000|round) / 10), (($se * 1000|round) / 10)] end; map(select(.ml != null and .ask > 0.7999 and 0.045 > .wl and .n12 > 7) | . + {vs: (if (.pn > 4 and .psr > 0.499 and .pmsd != null and .pmsd > 5.9999) then 1 else 0 end), st: (if .psr > 0.499 then 1 else 0 end), hs: ((.cn + 8 * (if .side == "no" then .ml else (1 - .ml) end)) / (.nh + 8))}) as $R | ($R|map(select(.side == "no") | . + {dep: (if .c12 == .n12 then "deep" elif .c12 == .n12 - 1 then "top1" else "tight" end), hc: (if (.ml - .hs) > 0.03 then "low" elif (.hs - .ml) > 0.03 then "high" else "mid" end)})) as $N | ($R|map(select(.side == "yes") | . + {dep: (if .c12 == 0 then "deep" elif .c12 == 1 then "low1" else "tight" end)})) as $Y | {NO: {all: ($N|o), vs1: ($N|map(select(.vs == 1))|o), vs0: ($N|map(select(.vs == 0))|o), st_vs0: ($N|map(select(.vs == 0 and .st == 1))|o), deep: ($N|map(select(.dep == "deep"))|o), top1: ($N|map(select(.dep == "top1"))|o), tight: ($N|map(select(.dep == "tight"))|o), vs1_deep: ($N|map(select(.vs == 1 and .dep == "deep"))|o), vs1_top1: ($N|map(select(.vs == 1 and .dep == "top1"))|o), vs1_tight: ($N|map(select(.vs == 1 and .dep == "tight"))|o), vs0_deep: ($N|map(select(.vs == 0 and .dep == "deep"))|o), vs0_top1: ($N|map(select(.vs == 0 and .dep == "top1"))|o), vs0_tight: ($N|map(select(.vs == 0 and .dep == "tight"))|o), h_low: ($N|map(select(.hc == "low"))|o), h_mid: ($N|map(select(.hc == "mid"))|o), h_high: ($N|map(select(.hc == "high"))|o), vs1_h_low: ($N|map(select(.vs == 1 and .hc == "low"))|o), vs1_h_mid: ($N|map(select(.vs == 1 and .hc == "mid"))|o), vs1_h_high: ($N|map(select(.vs == 1 and .hc == "high"))|o), vs1_early: ($N|map(select(.vs == 1 and "2026-12-15" > .sd))|o), vs1_late: ($N|map(select(.vs == 1 and .sd > "2026-12-14"))|o), tight_early: ($N|map(select(.dep == "tight" and "2026-12-15" > .sd))|o), tight_late: ($N|map(select(.dep == "tight" and .sd > "2026-12-14"))|o), deep_early: ($N|map(select(.dep == "deep" and "2026-12-15" > .sd))|o), deep_late: ($N|map(select(.dep == "deep" and .sd > "2026-12-14"))|o), no90_deep: ($N|map(select(.ask > 0.8999 and .dep == "deep"))|o), no90_top1: ($N|map(select(.ask > 0.8999 and .dep == "top1"))|o), no90_tight: ($N|map(select(.ask > 0.8999 and .dep == "tight"))|o)}, YES: {all: ($Y|o), deep: ($Y|map(select(.dep == "deep"))|o), low1: ($Y|map(select(.dep == "low1"))|o), tight: ($Y|map(select(.dep == "tight"))|o), y90_deep: ($Y|map(select(.ask > 0.8999 and .dep == "deep"))|o), y90_low1: ($Y|map(select(.ask > 0.8999 and .dep == "low1"))|o), y90_tight: ($Y|map(select(.ask > 0.8999 and .dep == "tight"))|o), st_stable: ($Y|map(select(.st == 1 and .pmsd != null and 3.5 > .pmsd))|o), st_mid: ($Y|map(select(.st == 1 and .pmsd != null and .pmsd > 3.4999 and 6 > .pmsd))|o), st_vol: ($Y|map(select(.vs == 1))|o), deeprot: ($Y|map(select(.n10 != null and .n10 > 9.5999))|o), notdeeprot: ($Y|map(select(.n10 != null and 9.5999 > .n10))|o), y90_deeprot: ($Y|map(select(.ask > 0.8999 and .n10 != null and .n10 > 9.5999))|o), y90_notdeeprot: ($Y|map(select(.ask > 0.8999 and .n10 != null and 9.5999 > .n10))|o), deep_early: ($Y|map(select(.dep == "deep" and "2026-12-15" > .sd))|o), deep_late: ($Y|map(select(.dep == "deep" and .sd > "2026-12-14"))|o), tight_early: ($Y|map(select(.dep == "tight" and "2026-12-15" > .sd))|o), tight_late: ($Y|map(select(.dep == "tight" and .sd > "2026-12-14"))|o)}}
```

NO depth: `deep` = strike above every one of the last 12 (all 12 would have won), `top1` = all but one, `tight` = two or more of the last 12 would have lost. YES depth: `deep` = none of the last 12 under the strike, `low1` = one, `tight` = two or more. `psr`, `pmm`, `pmsd`, `pn` and `n10` on these rows are the CLA-161 state carried in `j625`, not recomputed here. Price is the last pre-tip mid `ml`; SE is clustered by game.

### P8b. Daily walk-forward against the mid on real legs

`jq -s -c '<P8b>' R/CLA-927_scripts/b927.jsonl > R/CLA-927_scripts/out_p8b_real_wf.json`

```
def clip: if . > 0.995 then 0.995 elif 0.005 > . then 0.005 else . end; def cls($a): if $a == "vs" then (.vs|tostring) elif $a == "dep" then .dep elif $a == "vsdep" then ((.vs|tostring) + .dep) elif $a == "hc" then .hc elif $a == "deeprot" then (if .n10 == null then "x" elif .n10 > 9.5999 then "1" else "0" end) elif $a == "sd3" then (if .pmsd == null then "x" elif 3.5 > .pmsd then "a" elif 6 > .pmsd then "b" else "c" end) else "0" end; def wfx($TR; $TE; $a): if ($TR|length) == 0 then [] else (($TR|map(.y - .q)|add) / ($TR|length)) as $m0 | ($TR|group_by(cls($a))|map({key: (.[0]|cls($a)), value: (((map(.y - .q)|add) + 50 * $m0) / (length + 50))})|from_entries) as $sh | ($TE|map(. as $l | ($l|cls($a)) as $c | (($l.q + $m0)|clip) as $p0 | (($l.q + ($sh[$c] // $m0))|clip) as $p1 | {d: $l.d, bq: (($l.y - $l.q) * ($l.y - $l.q)), b0: (($l.y - $p0) * ($l.y - $p0)), b1: (($l.y - $p1) * ($l.y - $p1))})) end; def st: if length == 0 then null else length as $n | ((map(.b1 - .b0)|add) / $n) as $md | ((map(.b1 - .bq)|add) / $n) as $mq | (((group_by(.d)|map((map(.b1 - .b0)|add) - (length * $md))|map(. * .)|add)|sqrt) / $n) as $se | (((group_by(.d)|map((map(.b1 - .bq)|add) - (length * $mq))|map(. * .)|add)|sqrt) / $n) as $sq | {n: $n, dates: (map(.d)|unique|length), bq: ((((map(.bq)|add) / $n) * 100000|round) / 100000), b0: ((((map(.b0)|add) / $n) * 100000|round) / 100000), b1: ((((map(.b1)|add) / $n) * 100000|round) / 100000), d_vs_base: (($md * 100000|round) / 100000), t_vs_base: (if $se > 0 then ((($md / $se) * 100|round) / 100) else null end), d_vs_mid: (($mq * 100000|round) / 100000), t_vs_mid: (if $sq > 0 then ((($mq / $sq) * 100|round) / 100) else null end)} end; map(select(.ml != null and .ask > 0.7999 and 0.045 > .wl and .n12 > 7) | . + {d: .sd, y: .hit, q: .ml, vs: (if (.pn > 4 and .psr > 0.499 and .pmsd != null and .pmsd > 5.9999) then 1 else 0 end), hs: ((.cn + 8 * (if .side == "no" then .ml else (1 - .ml) end)) / (.nh + 8))} | . + (if .side == "no" then {dep: (if .c12 == .n12 then "deep" elif .c12 == .n12 - 1 then "top1" else "tight" end), hc: (if (.ml - .hs) > 0.03 then "low" elif (.hs - .ml) > 0.03 then "high" else "mid" end)} else {dep: (if .c12 == 0 then "deep" elif .c12 == 1 then "low1" else "tight" end), hc: "0"} end)) as $R | [(["no", "vs"], ["no", "dep"], ["no", "vsdep"], ["no", "hc"], ["no", "deeprot"], ["yes", "dep"], ["yes", "sd3"], ["yes", "deeprot"]) as $arm | ($R|map(select(.side == $arm[0]))) as $P | ($P|map(.d)|unique) as $D | {side: $arm[0], a: $arm[1], wf: ([$D[4:][] as $dt | wfx($P|map(select($dt > .d)); $P|map(select(.d == $dt)); $arm[1])]|add|st)}]
```

The first four slate dates are training only; each later date is scored with offsets fitted on all earlier dates (13 test dates). `bq` is the Brier of the raw mid, `b0` of the mid plus the training mean miss, `b1` of the mid plus the shrunk class miss. Negative `d_*` means the class arm is better.

## (c) Known traps

- `python3 -c` needed approval, so nothing in Python ran. The `.py` file is a port written from these programs and has never been executed or tested.
- `j625.jsonl` holds panel legs with a null `id`. Looking one up in the history object stops the whole `jq` stream with "Cannot index object with null" (the first join died after 12 rows). The saved join filters `$r.id != null`.
- Three-pointers are not in `pgA`/`pgB`, so the history has no threes and `b927` excludes the 3,420 threes legs. CLA-625's cells include them; the counts differ for that reason (491 flagged NO legs here against 665 there).
- 2025-26 has no closing total or spread on disk. Every total and margin test in that season uses a season-to-date scoring proxy with a residual SD near 19 points (the 2026-27 close has about 17). The "favourite" in P6c/P6d is the proxy favourite.
- All-Star ids 401838140 to 401838143 and the stray October 2026 game in `summary_slim` are dropped in S2 (`unique_by(.g)` keeps one copy of the stray game, which then falls in season B).
- 2025-26 is an earlier season than the one the cuts were set on. It is an independent replication sample, not a forward one. Only the "seasonfwd" arm in P4 and the daily arm in P8b run forward in time.
- `q` in `legs927` uses the whole season's history, so for a player whose role has changed it is stale. That, not a class effect at the line, drives the "less" pick gap in P7 (P7b shows the unconditional more-rate is the same for both classes in 2025-26).
- `psr`, `pmsd` and `n10` in `b927` come from CLA-161's state via `j625`; `pj927` recomputes the same quantities from the rebuilt minutes. They were not cross-checked row by row.
- Slate date is UTC tip time minus 10 hours in every file.
- Sealed data: nothing dated December 27, 2026 or later was read. `b927` ends at December 25.
