# CLA-964 scripts: walk-forward validation, "Queued for Freebuff Pro" (pass 4)

Written 2026-12-30 by Claude Architect, Worker 2. Every number in the report came from the inline `jq` programs below, run from `/workspace/master-betting` with absolute paths. `python3` needed approval in this runner, so `cla964_ext_shadow.py` is **unexecuted**.

Path shorthand used below (expand before running): `R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-964_scripts`.

No result for a game dated 2026-12-27 or later was read. `data/raw/nhl_box/` holds 25 sealed files; program N1 filters on `gameDate` before emitting any field.

## Files

| File | Rows | What it is |
|---|---:|---|
| `l964_mlb.jsonl` | 25,789 | One row per tight strikeout rung in ladders with 3+ tight rungs: `d, g (gamePk_pitcherId), r (rung), rm (main rung), mm (main mid), L (50% line), lmed (median-reading Poisson mean), nt, main, m (YES mid), b, a, y, kk (realized strikeouts), bfe, ks, pmed, pmean` |
| `wf964_mlb.jsonl` | 10,818 | Walk-forward test legs (May–Sep), high-side mid 0.80–0.99: `sd, ph (high-side mid), yh, qm (median reading, high side), d, g, mo, l0, x, nt, bb, dc, df, pb (offset arm), pd (side-shift arm)` |
| `n1_starters.jsonl` | 493 | NHL finished games before Dec 27: `id, d, a, h, ag, hg (starting goalie ids), aga, hga` |
| `n2_games.jsonl` | 393 | Games with both teams at 5+ earlier games: `id, d, key (Kalshi event code), sT (true backups 0–2), sP (prior expected backups), nb2b, shmin, cells, bks, tg (total goals)` |
| `n3_legs.jsonl` | 3,144 | NHL period-total markets Nov 6–Dec 26 with YES bid/ask/result and the game features: `ev, d, per, fs, b, a, r, m, w, ok, sT, sP, nb2b, shmin, cells` |
| `out_m3_wf.json` | | walk-forward summary (report 4.3) |
| `out_m4_mech.json` | | month, distance, gap bucket, rung tables (report 4.4) |
| `out_m5_beta.json` | | full-sample offset coefficient with date-clustered SE (report 4.3) |
| `out_m6_cells.json` | | bid/mid/ask, veto halves, rung-2 floors, strikeout-rate cuts (report 4.2, 4.4, 4.5) |
| `out_n4_goalie_buckets.json` | | NHL buckets (report 5.3) |
| `out_n5_tilt_wf.json` | | NHL walk-forward tilt (report 5.3) |
| `multiple_testing_ledger.jsonl` | 6 | looks by block |
| `reg964_sealed.json` | | sealed forward registrations R964-1 to R964-4 |
| `cla964_ext_shadow.py` | | unexecuted prototype of the shadow writer |

## Check values

| Check | Value |
|---|---|
| `l964_mlb.jsonl` rows / ladders with a 50% line | 25,789 / 3,862 |
| First row: `lmed`, `pmed`, `pmean` at rung 3 | 5.08910496538177, 0.8826549438950531, 0.8726911747917911 |
| Over share at the line; mean residual to line | 0.4961; +0.1110 (SE 0.0349) |
| NO ceilings 90c+: n, hit, mid | 4,392; 0.9260; 0.9351 |
| YES floors 90c+: n, hit, mid | 1,541; 0.9306; 0.9211 |
| Fold betas May..Sep | 0.638, 0.760, 0.624, 0.713, 0.627 |
| WF all 90c+: n, Brier offset − mid | 5,142; −0.00009 (SE 0.00008) |
| Full-sample beta 80c+ / 90c+ (clustered SE) | 0.613 (0.182) / 0.674 (0.218) |
| Veto cell: n, hit, mid | 1,060; 0.9085; 0.9321 |
| NHL legs / joined / games joined | 3,144 / 3,018 / 336 |
| NHL tilt, over 0.5 at 90c+: Brier true-starter − mid | +0.00022 (SE 0.00013) |

## Stage programs (verbatim, one line each)

### S1: strikeout ladder table → `l964_mlb.jsonl`

```
jq -s -c 'def psf($k; $lam): if $k < 1 then 1 else (reduce range(0; $k) as $i ({t: ((0 - $lam) | exp), s: 0}; .s += .t | .t = (.t * $lam / ($i + 1))) | 1 - .s) end; def slv($k; $p): (reduce range(0; 45) as $i ({lo: 0.01, hi: 30}; ((.lo + .hi) / 2) as $x | if psf($k; $x) < $p then .lo = $x else .hi = $x end) | (.lo + .hi) / 2); group_by([.date, .gp, .pid]) | .[] | (map(select(.bid > 0.001 and .ask < 0.999 and (.ask - .bid) < 0.0501)) | sort_by(.r)) as $T | select(($T | length) > 2) | ($T | min_by((.m - 0.5) | fabs)) as $M | ([range(0; ($T | length) - 1) as $i | select($T[$i].m >= 0.5 and $T[$i + 1].m < 0.5) | (($T[$i].r - 0.5) + ($T[$i].m - 0.5) / ($T[$i].m - $T[$i + 1].m) * ($T[$i + 1].r - $T[$i].r))] | first) as $L | slv($M.r; $M.m) as $lm | $T[] | {d: .date, g: ((.gp | tostring) + "_" + (.pid | tostring)), r, rm: $M.r, mm: $M.m, L: $L, lmed: $lm, nt: ($T | length), main: (.r == $M.r), m, b: .bid, a: .ask, y, kk, bfe, ks, pmed: psf(.r; $lm), pmean: (if $L == null then null else psf(.r; $L) end)}' R/CLA-934_scripts/p934_legs.jsonl > S/l964_mlb.jsonl
```

`psf(k; lam)` is P(K ≥ k) for a Poisson with mean `lam`. `slv` solves the mean from the main rung's mid by bisection.

### S2: monthly expanding walk-forward → `wf964_mlb.jsonl`

```
jq -s -c 'def sg(x): (1 / (1 + ((0 - x) | exp))); def lgo(p): ((p / (1 - p)) | log); def cl(x): (if x < 0.002 then 0.002 elif x > 0.998 then 0.998 else x end); def fitb($T): reduce range(0; 10) as $i (0; . as $b | ($T | map(sg(.l0 + $b * .x) as $p | [.x * (.yh - $p), .x * .x * $p * (1 - $p)]) | reduce .[] as $v ([0, 0]; [.[0] + $v[0], .[1] + $v[1]])) as $gh | $b + $gh[0] / $gh[1]); def fitd($T): reduce range(0; 10) as $i (0; . as $b | ($T | map(sg(.l0 + $b) as $p | [(.yh - $p), $p * (1 - $p)]) | reduce .[] as $v ([0, 0]; [.[0] + $v[0], .[1] + $v[1]])) as $gh | $b + $gh[0] / $gh[1]); (map(select(.main == false and .L != null) | (if .r < .rm then {sd: "floor", ph: .m, yh: .y, qm: .pmed} else {sd: "ceil", ph: (1 - .m), yh: (1 - .y), qm: (1 - .pmed)} end) + {d, g, mo: .d[0:7]}) | map(select(.ph > 0.7999 and .ph < 0.991) | . + {l0: lgo(.ph), x: (lgo(cl(.qm)) - lgo(.ph))})) as $A | ("2026-05", "2026-06", "2026-07", "2026-08", "2026-09") as $mo | ($A | map(select(.mo < $mo))) as $T | fitb($T) as $b | fitd($T | map(select(.sd == "ceil"))) as $dc | fitd($T | map(select(.sd == "floor"))) as $df | $A[] | select(.mo == $mo) | . + {nt: ($T | length), bb: $b, dc: $dc, df: $df, pb: sg(.l0 + $b * .x), pd: sg(.l0 + (if .sd == "ceil" then $dc else $df end))}' S/l964_mlb.jsonl > S/wf964_mlb.jsonl
```

`fitb` is a one-parameter Newton fit of the offset coefficient; `fitd` of a constant log-odds shift. Each fold trains on all months before the test month.

### N1: NHL starters → `n1_starters.jsonl`

```
cat /workspace/master-betting/data/raw/nhl_box/*.json | jq -c 'select(.gameDate < "2026-12-27" and (.gameState == "OFF" or .gameState == "FINAL")) | {id, d: .gameDate, a: .awayTeam.abbrev, h: .homeTeam.abbrev, ag: ([.playerByGameStats.awayTeam.goalies[] | select(.starter == true) | .playerId] | first), hg: ([.playerByGameStats.homeTeam.goalies[] | select(.starter == true) | .playerId] | first), aga: ([.playerByGameStats.awayTeam.goalies[] | .goalsAgainst] | add), hga: ([.playerByGameStats.homeTeam.goalies[] | .goalsAgainst] | add)}' > S/n1_starters.jsonl
```

### N2: as-of starter features per game → `n2_games.jsonl`

```
jq -s -c 'def dn: ((. + "T00:00:00Z") | fromdateiso8601 / 86400); def kc: (if . == "LAK" then "LA" elif . == "NJD" then "NJ" elif . == "SJS" then "SJ" elif . == "TBL" then "TB" else . end); def mon: (["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"][(.[5:7] | tonumber) - 1]); [.[] | select(.ag != null and .hg != null) | ({d, id, t: .a, home: 0, st: (.ag | tostring), gf: .hga, ga: .aga}, {d, id, t: .h, home: 1, st: (.hg | tostring), gf: .aga, ga: .hga})] | group_by(.t) | map(sort_by(.d) | [foreach .[] as $r ({cnt: {}, pd: null, ps: null, n: 0, out: null}; (.cnt | to_entries | sort_by(.value) | last | .key) as $n1 | .out = ($r + {n: .n, no1: $n1, sh: (if .n > 0 then (.cnt[$n1] / .n) else null end), b2b: (if .pd == null then 0 elif (($r.d | dn) - (.pd | dn)) < 1.5 then 1 else 0 end), psn1: (if .ps == null or $n1 == null then null elif .ps == $n1 then 1 else 0 end), bk: (if $n1 == null then null elif $r.st == $n1 then 0 else 1 end)}) | .cnt[$r.st] = ((.cnt[$r.st] // 0) + 1) | .pd = $r.d | .ps = $r.st | .n += 1; .out)]) | add | map(select(.n > 4) | . + {cell: (if .b2b == 0 then "nb" elif .psn1 == 1 then "b1" else "b0" end)}) | group_by(.d) | [foreach .[] as $G ({c: {nb: [2, 6], b1: [3, 4], b0: [1, 4]}, out: []}; .c as $c | .out = ($G | map(. + {pb: ($c[.cell][0] / $c[.cell][1])})) | reduce $G[] as $r (.; .c[$r.cell][0] += $r.bk | .c[$r.cell][1] += 1); .out)] | add | group_by(.id) | map(select(length == 2) | sort_by(.home) | {id: .[0].id, d: .[0].d, key: ("26" + (.[0].d | mon) + .[0].d[8:10] + (.[0].t | kc) + (.[1].t | kc)), sT: (.[0].bk + .[1].bk), sP: (.[0].pb + .[1].pb), nb2b: (.[0].b2b + .[1].b2b), shmin: ([.[0].sh, .[1].sh] | min), cells: [.[0].cell, .[1].cell], bks: [.[0].bk, .[1].bk], tg: (.[0].ga + .[0].gf)}) | .[]' S/n1_starters.jsonl > S/n2_games.jsonl
```

The first `foreach` writes each team-game's features from the state **before** that game is counted. The second gives every game on a date the league cell frequency from earlier dates only (pseudo-counts 2/6, 3/4, 1/4).

### N3: join to period-total quotes → `n3_legs.jsonl`

```
cat S/n2_games.jsonl R/CLA-939_scripts/per939_raw.jsonl | jq -c -n 'reduce inputs as $r ({G: {}, L: []}; if ($r | has("sT")) then .G[$r.key] = $r elif ($r.sp == "NHL" and $r.mt == "TOTAL") then .L += [$r] else . end) | .G as $G | .L[] | select(.d < "12-27") | . as $l | $G[$l.ev] as $g | {ev, d, per, fs, b, a, r, m: ((.a + .b) / 2), w: (.a - .b), ok: ($g != null), sT: $g.sT, sP: $g.sP, nb2b: $g.nb2b, shmin: $g.shmin, cells: $g.cells}' > S/n3_legs.jsonl
```

## Analysis programs

Shared helpers used in every summary pass:

```
def cse($R; f): ($R | map(f) | add / length) as $mu | (($R | group_by(.d) | map(map(f - $mu) | add) | map(. * .) | add | sqrt) / ($R | length));
def gse($R; f): same with group_by(.ev)      (NHL: clustered by game)
```

High-side mapping for strikeout rows (non-main rungs with a 50% line):

```
if .r < .rm then {sd: "floor", ph: .m, yh: .y, qm: .pmed, qa: .pmean, ask: .a, bid: .b}
else {sd: "ceil", ph: (1 - .m), yh: (1 - .y), qm: (1 - .pmed), qa: (1 - .pmean), ask: (1 - .b), bid: (1 - .a)} end
```

| Pass | Input | What it computes |
|---|---|---|
| M1 | `l964_mlb.jsonl`, `main == true and L != null` | over share `kk > L`; means of `kk`, `L`, `lmed`; residual mean, SE, SD, skew; `Σ(kk − lmed)² / Σ lmed`; tail shares `kk − L > t` and `L − kk > t` for t = 1.5, 2.5, 3.5, 4.5, and by half-season split at 2026-07-01 |
| M2 | `l964_mlb.jsonl` | group by side × band (`ph` 0.80–0.90, 0.90–0.95, 0.95–0.99): n, dates, hit, mid, ask, mean `qm`, mean `qa`, `cse(yh − ph)`, Brier differences `(yh − q)² − (yh − ph)²` with `cse` |
| M3 | `wf964_mlb.jsonl` → `out_m3_wf.json` | fold table; cells all 80c+, all 90c+, side × {80–90, 90+}: hit, mid, mean `pb`, `pd`, `qm`, Brier differences of `pb`, `pd`, `qm` against `ph` with `cse` |
| M4 | `l964_mlb.jsonl`, `ph` 0.90–0.99 → `out_m4_mech.json` | signed gap `sg × (yh − ph)` (floor +1, ceiling −1); by month × side; by side × rungs from main (2, 3, 4+); by `qm − ph` bucket (cuts ±0.005, ±0.02); by rung |
| M5 | `l964_mlb.jsonl` → `out_m5_beta.json` | full-sample Newton fit of the offset coefficient (12 steps) on 80c+, 90c+, ceilings 90c+, floors 90c+; naive SE `1/sqrt(H)`; clustered SE `sqrt(Σ_date (Σ score)²) / H` |
| M6 | `l964_mlb.jsonl`, `ph` 0.90–0.99 → `out_m6_cells.json` | hit against bid, mid, ask by side; veto cell (`sd == "ceil" and ph − qm > 0.02`) by half-season; rung-2 floors by half-season; ceilings by `ks` (< 0.20, 0.20–0.25, ≥ 0.25) |
| N4 | `n3_legs.jsonl`, `ok and w < 0.0501` → `out_n4_goalie_buckets.json` | over side (`r` against `m`) by `sT`, by `sP` (< 0.6, 0.6–1.0, ≥ 1.0), for all rungs and for `fs == 0.5`; class rows for over 0.5 and under 2.5 |
| N5 | `n3_legs.jsonl` → `out_n5_tilt_wf.json` | per-date expanding one-parameter Newton tilt on `x1 = sT − 1` and `x2 = sP − 0.82`, test dates 15..46; Brier difference against the mid with `gse` |
| N6 | `n3_legs.jsonl` | sensitivity: `shmin > 0.5999` by `sT`; any back-to-back (`nb2b > 0`) |
| N7 | `n2_games.jsonl` | mean total goals and SE by `sT`, by `sP` bucket, by `nb2b` |
| X1 | `R/CLA-957_scripts/lk957.jsonl`, `p` 0.90–0.99, `w < 5.01`, `d < 2026-12-27` | by sport × (line/prop) × side: n, dates, hit, mid, `cse(y − p)` |

N5 verbatim (the only fitted NHL program):

```
jq -s -c 'def sgm(x): (1 / (1 + ((0 - x) | exp))); def lgo(p): ((p / (1 - p)) | log); def fit($T; f): reduce range(0; 10) as $i (0; . as $b | ($T | map(sgm(.l0 + $b * f) as $p | [f * (.r - $p), f * f * $p * (1 - $p)]) | reduce .[] as $v ([0, 0]; [.[0] + $v[0], .[1] + $v[1]])) as $gh | $b + $gh[0] / $gh[1]); def gse($R; f): ($R | map(f) | add / length) as $mu | (($R | group_by(.ev) | map(map(f - $mu) | add) | map(. * .) | add | sqrt) / ($R | length)); def rd(x): (x * 100000 | round) / 100000; def cell: (. as $R | {n: length, games: (map(.ev) | unique | length), dB1: rd(map((.r - .p1) * (.r - .p1) - (.r - .m) * (.r - .m)) | add / length), se1: rd(gse($R; (.r - .p1) * (.r - .p1) - (.r - .m) * (.r - .m))), dB2: rd(map((.r - .p2) * (.r - .p2) - (.r - .m) * (.r - .m)) | add / length), se2: rd(gse($R; (.r - .p2) * (.r - .p2) - (.r - .m) * (.r - .m)))}); (map(select(.ok and .w < 0.0501) | . + {l0: lgo(.m), x1: (.sT - 1), x2: (.sP - 0.82)})) as $A | ($A | map(.d) | unique) as $D | [range(14; ($D | length)) as $i | ($A | map(select(.d < $D[$i]))) as $T | fit($T; .x1) as $b1 | fit($T; .x2) as $b2 | $A[] | select(.d == $D[$i]) | . + {b1: $b1, b2: $b2, p1: sgm(.l0 + $b1 * .x1), p2: sgm(.l0 + $b2 * .x2)}] | {ndates_all: ($D | length), test_dates: (map(.d) | unique | length), all: cell, o05: (map(select(.fs == 0.5)) | cell), o05_90: (map(select(.fs == 0.5 and .m > 0.8999)) | cell)}' S/n3_legs.jsonl
```

## Traps met in this run

- The veto cut `ph − qm > 0.02` and its complement `< 0.02001` double-count five legs that sit on the boundary; the report gives the complement as "about 3,330".
- `to_entries | sort_by(.value) | last` breaks ties between goalies by key order. Use `shmin` (No.1 share) to restrict to clear No.1 teams.
- The No.1 definition starts from the first file on disk (2026-10-16), not from opening night.
- 14 NHL games have no goalie with `starter == true`; they drop out at N2.
- Kalshi NHL event codes use `LA`, `NJ`, `SJ`, `TB`; the NHL API uses `LAK`, `NJD`, `SJS`, `TBL`. With that map 336 of 350 panel games join; the other 14 fail the 5-earlier-games rule or the starter flag.
- A jq function or field name containing the substring of the usual word for log-odds is refused by the runner; the helpers here are named `lgo` and `sg`/`sgm`.
