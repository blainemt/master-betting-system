# CLA-517 scripts: cross-sport transfer of foul-trouble rate

Built 2026-12-28, 00:22 to about 00:50 PT, by Claude Architect worker 7. This is research only. Every program below ran as a single-line inline `jq` program; `python3` needs approval in this runner. `cla517_trouble_rate.py` is a prototype that has **not been executed**, and the jq here is the reference.

Nothing here opened a SQLite file, a `-wal`/`-shm` file, a network source or a production file. Nothing was committed.

**Holdout.** The NHL inputs end on Dec 22, 2026. The MLB inputs are the 2023 to 2026 regular seasons, all finished by October. NFL 2026 rows are cut at week 15 (Sunday Dec 20, plus MNF Dec 21), so no game on or after Dec 27 is read. NCAAB and NBA numbers are cited from earlier extracts that stop on Dec 23 and Dec 25.

`S` below means `research/claude_architect/reports`. Type that path in full, because the runner rejects shell variables.

## Files

| File | Rows | Content |
|---|---:|---|
| `nhl_pen_g.jsonl` | 600 | Per game (2026-27, to Dec 22): penalties committed per player (`mn` minors, `mj` majors, `ms` misconduct / game misconduct / match, `p1` first-period count, `pm` minutes), penalties drawn per player, and the penalty type list |
| `nhl_sk.jsonl` | 21,600 | Skater-games from `phys/box` plus `nhl_pen_g`: `toi` seconds, `sh` shifts, `sog`, `pts`, `pim`, `mn`, `mj`, `ms`, `p1`, `drw`, `ot`. Box PIM equals 2·mn + 5·mj + 10·ms on 21,552 rows |
| `nhl_asof.jsonl` | 21,600 | Each row plus `pt` (penalty-trouble event: 2+ minors, or any major, or any misconduct) and strictly-earlier `a`: `n`, `er` raw event rate, `es` shrunk rate (k = 20 toward the league rate `L`), `mn60` minors per 60, `dr60` penalties drawn per 60, `t10` last-10 TOI mean, `sgm` SOG mean |
| `nhl_joined.jsonl` | 12,861 | `nhl_asof` rows joined to `CLA-156_scripts/sk26.jsonl` production SOG pmf `sp` and points pmf `pp`, plus `role` |
| `out_nhl_mech.json` | 1 | Event rates, realised TOI/SOG cost, as-of flag effect (regular skaters) |
| `out_nhl_legs.json` | 1 | Production-model 85%+ SOG floors and NO ceilings by as-of trouble flag; walk-forward Brier of a flag shift |
| `out_nhl_drawn.json` | 1 | Mirror: penalty-drawing flag on the same legs, all skaters and PP1 only |
| `mlb_asof.jsonl` | 17,839 | One row per start in `CLA-255_scripts/asof.jsonl`, with in-season history rebuilt from `CLA-255_scripts/pg_2023..2026.jsonl` (appearances of 50+ pitches): `n` earlier starts, `ppa` shrunk pitches per PA (60 PA toward 3.88), `ppa_raw`, `ppa_l3`, `shr` shrunk short-start rate (PA ≤ 18; 4 pseudo-starts at 0.15), `pi_avg`, plus `bf_exp`, `k_s` and the realised `apa`, `ak`, `api` |
| `out_mlb_mech.json` | 1 | By season: persistence of P/PA, P/PA and short-start rate against PA and K residuals, top-quintile contrasts |
| `out_mlb_legs.json`, `out_mlb_legs2.json`, `out_mlb_legs3.json` | 1 each | Real 2026 Kalshi strikeout ladders (`CLA-351_scripts/starters351.jsonl`) by as-of flags; half-season splits; short-start share of misses; walk-forward Brier |
| `ncaaf_targeting.jsonl` | 35 | NCAAF games (of 314 ESPN summaries) whose play text mentions targeting |
| `nfl_snap.jsonl` | 26,199 | Skill-position snap shares, REG season, 2023 to 2026 week 15 |
| `nfl_wk.jsonl` | 69,980 | nflverse weekly rows (all positions), same window: passing, rushing and receiving yards |
| `nfl_asof.jsonl` | 6,232 | Regular skill players (4+ earlier games, mean snap share 0.6+, QB 0.9+) with `ex` (early exit: snap share under half the earlier mean), the as-of shrunk exit rate `a.es` (k = 8) and the main yardage stat `st` (QB passing, RB rush + receiving, WR/TE receiving) |
| `out_nfl.json` | 1 | NFL exit-rate persistence and the synthetic-floor test |
| `cla517_trouble_rate.py` | — | Unexecuted Python port of the shadow feature and post-mortem tag (report §8) |

## Shared definitions

`dck(fl; v)` is the flagged-minus-unflagged difference in the mean of `v`, with a standard error clustered by date (NHL, MLB) or by season-week (NFL). The flag cut for a date is the 80th percentile of the feature over rows on **earlier** dates. While fewer than 300 to 500 earlier rows exist, it uses the date's own 80th percentile. Feature values only, never outcomes.

```
def q($p): sort | .[((length - 1) * $p | floor)]; def b(c): if c then 1 else 0 end; def dck(fl; v): (map(select(fl)) | length) as $n1 | (map(select(fl | not)) | length) as $n0 | ((map(select(fl)) | map(v) | add) / $n1) as $m1 | ((map(select(fl | not)) | map(v) | add) / $n0) as $m0 | (group_by(.d) | map(map(if fl then ((v - $m1) / $n1) else (0 - ((v - $m0) / $n0)) end) | add)) as $dd | ($dd | length) as $C | {n1: $n1, n0: $n0, m1: $m1, m0: $m0, diff: ($m1 - $m0), se: (($dd | map(. * .) | add) * $C / ($C - 1) | sqrt)};
```

## Programs as run

### N1: NHL penalties per player per game -> `nhl_pen_g.jsonl`

```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '(.id) as $g | [.plays[] | select(.typeDescKey == "penalty") | .details as $d | {c: $d.committedByPlayerId, dr: $d.drawnByPlayerId, t: $d.typeCode, du: $d.duration, per: .periodDescriptor.number}] as $P | {g: $g, n: ($P | length), com: (reduce ($P[] | select(.c != null)) as $p ({}; ($p.c | tostring) as $k | .[$k] = ((.[$k] // {mn: 0, mj: 0, ms: 0, p1: 0, pm: 0}) | (if $p.t == "MIN" then .mn += 1 elif $p.t == "MAJ" then .mj += 1 elif ($p.t == "MIS" or $p.t == "GAM" or $p.t == "MAT") then .ms += 1 else . end) | (if $p.per == 1 then .p1 += 1 else . end) | .pm += ($p.du // 0)))), drw: (reduce ($P[] | select(.dr != null)) as $p ({}; ($p.dr | tostring) as $k | .[$k] = ((.[$k] // 0) + 1))), types: ($P | map(.t) | unique)}' > S/CLA-517_scripts/nhl_pen_g.jsonl
```

### N2: skater-games -> `nhl_sk.jsonl`

```
cat S/CLA-517_scripts/nhl_pen_g.jsonl research/nhl/cos050_cos051_2026-12-22/phys/box/*.json | jq -c -n 'reduce inputs as $r ({pen: {}, out: []}; if ($r | has("com")) then .pen[($r.g | tostring)] = $r else ($r.id | tostring) as $g | (.pen[$g] // {com: {}, drw: {}}) as $P | ($r.gameDate) as $d | .out += [(["homeTeam", "awayTeam"][] as $s | ($r[$s].abbrev) as $T | ($r[(if $s == "homeTeam" then "awayTeam" else "homeTeam" end)].abbrev) as $O | ($r.playerByGameStats[$s].forwards + $r.playerByGameStats[$s].defense)[] | (.playerId | tostring) as $p | ($P.com[$p] // {mn: 0, mj: 0, ms: 0, p1: 0, pm: 0}) as $c | {gid: $g, d: $d, p: .playerId, T: $T, O: $O, pos: (if .position == "D" then "D" else "F" end), toi: (.toi | split(":") | (.[0] | tonumber) * 60 + (.[1] | tonumber)), sh: .shifts, sog: .sog, pts: .points, pim: .pim, mn: $c.mn, mj: $c.mj, ms: $c.ms, p1: $c.p1, drw: ($P.drw[$p] // 0), ot: (($r.periodDescriptor.number // 3) > 3)})] end) | .out[]' > S/CLA-517_scripts/nhl_sk.jsonl
```

### N3: as-of features -> `nhl_asof.jsonl`

All rows on a date are featurised before any of them updates the state.

```
jq -s -c 'def ev: (.mn >= 2 or .mj >= 1 or .ms >= 1); sort_by(.d) | group_by(.d) | reduce .[] as $G ({pl: {}, N: 200, E: 4, out: []}; (.E / .N) as $L | .pl as $P | .out += ($G | map(. as $r | ($P[($r.p | tostring)] // {n: 0, e: 0, mn: 0, ts: 0, sg: 0, tl: [], drw: 0}) as $h | $r + {pt: ev, a: {n: $h.n, er: (if $h.n > 0 then $h.e / $h.n else null end), es: (($h.e + 20 * $L) / ($h.n + 20)), mn60: (if $h.ts > 0 then 3600 * $h.mn / $h.ts else null end), dr60: (if $h.ts > 0 then 3600 * $h.drw / $h.ts else null end), t10: (if $h.n >= 5 then (($h.tl | add) / ($h.tl | length)) else null end), sgm: (if $h.n > 0 then $h.sg / $h.n else null end), L: $L}})) | reduce $G[] as $r (.; ($r.p | tostring) as $k | .pl[$k] = ((.pl[$k] // {n: 0, e: 0, mn: 0, ts: 0, sg: 0, tl: [], drw: 0}) | .n += 1 | .e += (if ($r | ev) then 1 else 0 end) | .mn += $r.mn | .ts += $r.toi | .sg += $r.sog | .drw += $r.drw | .tl = ((.tl + [$r.toi]) | if length > 10 then .[1:] else . end)) | .N += 1 | .E += (if ($r | ev) then 1 else 0 end))) | .out[]' S/CLA-517_scripts/nhl_sk.jsonl > S/CLA-517_scripts/nhl_asof.jsonl
```

### N4: mechanism -> `out_nhl_mech.json`

Population: regular skaters (`a.n >= 10`, `a.t10 >= 900` s), regulation games only.

```
jq -s -c '<shared defs>; map(select(.a.n >= 10 and .a.t10 != null and .a.t10 >= 900 and (.ot | not))) as $R | ($R | map(.d) | unique) as $D | [$D[] as $s | ($R | map(select(.d < $s)) | map(.a.es)) as $prev | ($R | map(select(.d == $s))) as $cur | (if ($prev | length) >= 500 then ($prev | q(0.8)) else ($cur | map(.a.es) | q(0.8)) end) as $cut | $cur[] | . + {fl: (.a.es >= $cut)}] as $T | {n: ($R | length), dates: ($D | length), first: $D[0], last: ($D | last), ev_rate: (($R | map(b(.pt)) | add) / ($R | length)), mn_any: (($R | map(b(.mn >= 1)) | add) / ($R | length)), mj_or_ms: (($R | map(b(.mj >= 1 or .ms >= 1)) | add) / ($R | length)), real_toi: ($R | dck(.pt; (.toi - .a.t10))), real_sog: ($R | dck(.pt; (.sog - .a.sgm))), real_toi_1min: ($R | map(select((.mn == 1 and .mj == 0 and .ms == 0) or ((.pt | not) and .mn == 0))) | dck(.mn == 1; (.toi - .a.t10))), real_toi_ms: ($R | map(select((.ms >= 1) or (.pt | not))) | dck(.ms >= 1; (.toi - .a.t10))), real_toi_mj_noms: ($R | map(select((.mj >= 1 and .ms == 0) or (.pt | not))) | dck(.mj >= 1; (.toi - .a.t10))), flag_share: (($T | map(b(.fl)) | add) / ($T | length)), fl_ev: ($T | dck(.fl; b(.pt))), fl_toi: ($T | dck(.fl; (.toi - .a.t10))), fl_short180: ($T | dck(.fl; b((.toi - .a.t10) <= (0 - 180)))), fl_sog: ($T | dck(.fl; (.sog - .a.sgm))), fl_ctx_t10: ($T | dck(.fl; .a.t10)), fl_ctx_sgm: ($T | dck(.fl; .a.sgm)), fl_pts: ($T | dck(.fl; .pts))}' S/CLA-517_scripts/nhl_asof.jsonl > S/CLA-517_scripts/out_nhl_mech.json
```

(The run rounded with an `r3` helper inside `dck`; the shown `dck` omits it.)

### N5: join to production pmfs -> `nhl_joined.jsonl`

Dispatch on `has("pt")`. `sk26` rows also carry a field `a` (assists), so `has("a")` matches both files. That was the first attempt's bug, and it returned 0 rows.

```
cat S/CLA-517_scripts/nhl_asof.jsonl S/CLA-156_scripts/sk26.jsonl | jq -c -n 'reduce inputs as $r ({A: {}, out: []}; if ($r | has("pt")) then .A["\($r.gid)|\($r.p)"] = $r else (.A["\($r.gid)|\($r.p)"]) as $x | if $x == null then . else .out += [{gid: $x.gid, d: $x.d, p: $x.p, T: $x.T, pos: $x.pos, role: $r.role, a: $x.a, pt: $x.pt, mn: $x.mn, toi: $x.toi, ot: $x.ot, sog: $x.sog, pts: $x.pts, sp: $r.sp, pp: $r.pp}] end end) | .out[]' > S/CLA-517_scripts/nhl_joined.jsonl
```

### N6: production legs by flag -> `out_nhl_legs.json`

Each player-game gives at most one leg per kind: the tightest SOG YES floor with production p ≥ 0.85, the loosest SOG NO ceiling with p ≥ 0.85, and a points YES 1+/2+ at p ≥ 0.80 (none qualified). `brier_wf` applies, on each date, the mean residual of flagged legs from earlier dates (once 50 exist) as an additive shift.

```
jq -s -c '<shared defs>; map(select(.a.n >= 10)) as $R | ($R | map(.d) | unique) as $D | [$D[] as $s | ($R | map(select(.d < $s)) | map(.a.es)) as $prev | ($R | map(select(.d == $s))) as $cur | (if ($prev | length) >= 500 then ($prev | q(0.8)) else ($cur | map(.a.es) | q(0.8)) end) as $cut | $cur[] | . + {fl: (.a.es >= $cut)}] as $T | [$T[] | . as $x | ([range(1; 6)] | map(. as $k | {k: $k, cp: (1 - ([$x.sp[0:$k][]] | add))}) | map(select(.cp >= 0.85)) | last) as $sy | ([range(1; 3)] | map(. as $k | {k: $k, cp: (1 - ([$x.pp[0:$k][]] | add))}) | map(select(.cp >= 0.80)) | last) as $py | ([range(0; 8)] | map(. as $k | {k: $k, cp: ([$x.sp[0:($k + 1)][]] | add)}) | map(select(.cp >= 0.85)) | first) as $sn | (if $sy != null then {kind: "sog_yes", k: $sy.k, cp: $sy.cp, y: b($x.sog >= $sy.k)} else empty end), (if $py != null then {kind: "pts_yes", k: $py.k, cp: $py.cp, y: b($x.pts >= $py.k)} else empty end), (if $sn != null then {kind: "sog_no", k: $sn.k, cp: $sn.cp, y: b($x.sog <= $sn.k)} else empty end) | . + {d: $x.d, gid: $x.gid, p: $x.p, fl: $x.fl, es: $x.a.es, mn60: $x.a.mn60, pos: $x.pos, role: $x.role, pt: $x.pt}] as $L | $L | group_by(.kind) | map(. as $G | {kind: $G[0].kind, n: ($G | length), fl_n: ($G | map(select(.fl)) | length), hit: (($G | map(.y) | add) / ($G | length)), cp: (($G | map(.cp) | add) / ($G | length)), resid_fl: ($G | dck(.fl; (.y - .cp))), resid_fl_oct_nov: ($G | map(select(.d < "2026-12-01")) | dck(.fl; (.y - .cp))), resid_fl_dec: ($G | map(select(.d >= "2026-12-01")) | dck(.fl; (.y - .cp))), real_event: ($G | dck(.pt; (.y - .cp))), brier_base: (($G | map((.y - .cp) * (.y - .cp)) | add) / ($G | length)), brier_wf: ([($G | map(.d) | unique)[] as $s | ($G | map(select(.d < $s and .fl)) | map(.y - .cp)) as $hist | (if ($hist | length) >= 50 then (($hist | add) / ($hist | length)) else 0 end) as $sh | $G[] | select(.d == $s) | (if .fl then ([([.cp + $sh, 0.995] | min), 0.005] | max) else .cp end) as $p2 | {d: .d, b0: ((.y - .cp) * (.y - .cp)), b1: ((.y - $p2) * (.y - $p2))}] | {b0: ((map(.b0) | add) / length), b1: ((map(.b1) | add) / length)})})' S/CLA-517_scripts/nhl_joined.jsonl > S/CLA-517_scripts/out_nhl_legs.json
```

### N7: penalty-drawing mirror -> `out_nhl_drawn.json`

This is the same as N6 with the flag on `a.dr60` (top quintile, expanding cut), an extra PP1-only cell, and no points legs.

### M1: MLB as-of history -> `mlb_asof.jsonl`

History uses every appearance of 50+ pitches in the same season, from `pg_*.jsonl`. Target rows are the `asof.jsonl` starts. Same-date targets sort before same-date history, so a start never sees itself. Do not build history from `asof.jsonl` alone: it begins at each pitcher's third start (`n_prior_starts` is 2 on the first row), so a history built from it silently drops two starts.

```
cat S/CLA-255_scripts/pg_2023.jsonl S/CLA-255_scripts/pg_2024.jsonl S/CLA-255_scripts/pg_2025.jsonl S/CLA-255_scripts/pg_2026.jsonl S/CLA-255_scripts/asof.jsonl | jq -c -n '[inputs | if has("csw_s") then {t: 1, d: .game_date, r: .} elif .pitches >= 50 then {t: 0, d: .game_date, r: .} else empty end] | sort_by(.d, (0 - .t)) | reduce .[] as $e ({h: {}, out: []}; ($e.r) as $r | "\($e.d[0:4])|\($r.pitcher)" as $k | (.h[$k] // {n: 0, pi: 0, pa: 0, sh: 0, l5: []}) as $h | if $e.t == 1 then .out += [{gp: $r.game_pk, pid: $r.pitcher, d: $r.game_date, y: $r.season, n: $h.n, ppa: (($h.pi + 3.88 * 60) / ($h.pa + 60)), ppa_raw: (if $h.pa > 0 then $h.pi / $h.pa else null end), ppa_l3: (if ($h.l5 | length) >= 3 then (($h.l5[-3:] | map(.[0]) | add) / ($h.l5[-3:] | map(.[1]) | add)) else null end), shr: (($h.sh + 0.15 * 4) / ($h.n + 4)), pi_avg: (if $h.n > 0 then $h.pi / $h.n else null end), bf_exp: $r.bf_exp, k_s: $r.k_s, apa: $r.act_pa, ak: $r.act_k, api: $r.act_pitches}] else .h[$k] = ($h | .n += 1 | .pi += $r.pitches | .pa += $r.pa | .sh += (if $r.pa <= 18 then 1 else 0 end) | .l5 = ((.l5 + [[$r.pitches, $r.pa]]) | if length > 5 then .[1:] else . end)) end) | .out[]' > S/CLA-517_scripts/mlb_asof.jsonl
```

### M2: MLB mechanism -> `out_mlb_mech.json`

Population: `n >= 3`, `apa > 0` (one zero-PA row stops the program otherwise). Top-quintile cuts here are within-season, over feature values only. This is a mechanism table, not a forecast, and the real-leg passes use expanding cuts.

```
jq -s -c '<shared defs>; def corr(a): (a | length) as $n | ((a | map(.[0]) | add) / $n) as $mx | ((a | map(.[1]) | add) / $n) as $my | ((a | map((.[0] - $mx) * (.[1] - $my)) | add)) as $sxy | ((a | map((.[0] - $mx) * (.[0] - $mx)) | add)) as $sxx | ((a | map((.[1] - $my) * (.[1] - $my)) | add)) as $syy | {n: $n, r: ($sxy / (($sxx * $syy) | sqrt)), slope: ($sxy / $sxx)}; map(select(.n >= 3 and .k_s != null and .bf_exp != null and .apa > 0) | . + {pa_res: (.apa - .bf_exp), k_res: (.ak - .k_s * .bf_exp), tppa: (.api / .apa), sh: b(.apa <= 18)}) as $R | ($R | group_by(.y) | map(. as $Y | ($Y | map(.ppa) | q(0.8)) as $c8 | ($Y | map(.shr) | q(0.8)) as $s8 | {y: $Y[0].y, n: ($Y | length), short_rate: (($Y | map(.sh) | add) / ($Y | length)), persist_ppa: corr($Y | map([.ppa, .tppa])), persist_l3: corr($Y | map(select(.ppa_l3 != null)) | map([.ppa_l3, .tppa])), ppa_vs_pares: corr($Y | map([.ppa, .pa_res])), ppa_vs_kres: corr($Y | map([.ppa, .k_res])), shr_vs_pares: corr($Y | map([.shr, .pa_res])), tonight_ppa_vs_pares: corr($Y | map([.tppa, .pa_res])), top_ppa_pares: ($Y | dck(.ppa >= $c8; .pa_res)), top_ppa_short: ($Y | dck(.ppa >= $c8; .sh)), top_ppa_kres: ($Y | dck(.ppa >= $c8; .k_res)), top_shr_short: ($Y | dck(.shr >= $s8; .sh)), top_shr_pares: ($Y | dck(.shr >= $s8; .pa_res))}))' S/CLA-517_scripts/mlb_asof.jsonl > S/CLA-517_scripts/out_mlb_mech.json
```

### M3: real Kalshi strikeout ladders -> `out_mlb_legs.json`

The join is `gp|pid` from `starters351.jsonl` to `mlb_asof.jsonl`, keeping `n >= 3`. Flags use the top quintile of `shr` and of `ppa` over joined rows on earlier dates (once 300 exist). Cells: `tight` and `safe` floors with mid 0.85+, and `csafe` NO ceilings with NO mid 0.85+ (research only; NO ceilings are banned live).

```
cat S/CLA-517_scripts/mlb_asof.jsonl S/CLA-351_scripts/starters351.jsonl | jq -c -n '<shared defs>; reduce inputs as $r ({A: {}, out: []}; if ($r | has("ppa")) then .A["\($r.gp)|\($r.pid)"] = $r else (.A["\($r.gp)|\($r.pid)"]) as $x | if $x == null or $x.n < 3 then . else .out += [$r + {x: $x, d: $r.date}] end end) | .out as $J | ($J | map(.d) | unique) as $D | ([$D[] as $s | ($J | map(select(.d < $s))) as $P | ($J | map(select(.d == $s))) as $cur | (if ($P | length) >= 300 then {c8: ($P | map(.x.shr) | q(0.8)), p8: ($P | map(.x.ppa) | q(0.8))} else {c8: ($cur | map(.x.shr) | q(0.8)), p8: ($cur | map(.x.ppa) | q(0.8))} end) as $c | $cur[] | . + {fs: (.x.shr >= $c.c8), fp: (.x.ppa >= $c.p8)}]) as $T | {n_join: ($J | length), dates: ($D | length), tight: ($T | map(select(.tight != null and .tight.mid != null and .tight.mid >= 0.85)) | {n: length, hit: ((map(.tight.y) | add) / length), mid: ((map(.tight.mid) | add) / length), shr_flag: dck(.fs; (.tight.y - .tight.mid)), ppa_flag: dck(.fp; (.tight.y - .tight.mid)), shr_h1: (map(select(.d < "2026-07-01")) | dck(.fs; (.tight.y - .tight.mid))), shr_h2: (map(select(.d >= "2026-07-01")) | dck(.fs; (.tight.y - .tight.mid)))}), safe: (same with .safe), ceil: ($T | map(select(.csafe != null and .csafe.nm != null and .csafe.nm >= 0.85)) | {n: length, hit: ((map(.csafe.y) | add) / length), nm: ((map(.csafe.nm) | add) / length), shr_flag: dck(.fs; (.csafe.y - .csafe.nm)), ppa_flag: dck(.fp; (.csafe.y - .csafe.nm))})}' > S/CLA-517_scripts/out_mlb_legs.json
```

M3b (`out_mlb_legs2.json`) re-uses the join and the `fp` flag on `tight` 0.85+ legs. It reports half-season splits, misses on short starts (`x.apa <= 18`), hit rate when short or not short, and the continuous slope of (y − mid) on `ppa` per 0.1. M3c (`out_mlb_legs3.json`) reports short-start rates by flag, mean mids by flag, and the walk-forward additive-shift Brier `wf(f)` (the N6 recipe) for each flag, with dates better or worse.

### F1: NCAAF targeting count -> `ncaaf_targeting.jsonl`

```
cat data/raw/cfb/summary/4018*[0-9].json | jq -c '(.header.id) as $g | [(.drives.previous // [])[] | (.plays // [])[] | .text // "" | select(test("(?i)targeting"))] | select(length > 0) | {g: $g, n: length, ej: (map(select(test("(?i)eject|disqualif"))) | length), ovr: (map(select(test("(?i)overturn|reversed|no targeting"))) | length), ex: .[0][0:160]}' > S/CLA-517_scripts/ncaaf_targeting.jsonl
```

### F2 to F4: NFL early exit

```
cat data/raw/nfl_v2/snap_counts_2023.csv data/raw/nfl_v2/snap_counts_2024.csv data/raw/nfl_v2/snap_counts_2025.csv data/raw/nfl_v2/snap_counts_2026.csv | jq -R -c 'split(",") | select(length == 16 and .[3] == "REG" and (.[7] == "QB" or .[7] == "RB" or .[7] == "WR" or .[7] == "TE")) | {src: "snap", g: .[0], y: (.[2] | tonumber), w: (.[4] | tonumber), nm: .[5], pos: .[7], T: .[8], O: .[9], os: (.[10] | tonumber), op: (.[11] | tonumber)} | select(.y < 2026 or .w <= 15)' > S/CLA-517_scripts/nfl_snap.jsonl

cat data/raw/nfl_week_2023.csv data/raw/nfl_week_2024.csv data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'gsub("\"[^\"]*\"";"") | split(",") | select(.[0] != "player_id" and .[8] == "REG") | {src: "wk", g: .[9], nm: .[2], pos: .[3], y: (.[6] | tonumber), w: (.[7] | tonumber), py: (.[14] | tonumber? // 0), ry: (.[33] | tonumber? // 0), car: (.[32] | tonumber? // 0), rec: (.[44] | tonumber? // 0), tg: (.[45] | tonumber? // 0), rcy: (.[46] | tonumber? // 0)} | select(.y < 2026 or .w <= 15)' > S/CLA-517_scripts/nfl_wk.jsonl

cat S/CLA-517_scripts/nfl_wk.jsonl S/CLA-517_scripts/nfl_snap.jsonl | jq -c -n 'reduce inputs as $r ({W: {}, out: []}; if $r.src == "wk" then .W["\($r.g)|\($r.nm)"] = $r else (.W["\($r.g)|\($r.nm)"]) as $x | .out += [$r + {st: (if $x == null then 0 elif $r.pos == "QB" then $x.py elif $r.pos == "RB" then ($x.ry + $x.rcy) else $x.rcy end), wk: ($x != null)}] end) | .out | sort_by(.y, .w) | group_by([.y, .w]) | reduce .[] as $G ({pl: {}, N: 100, E: 6, out: []}; (.E / .N) as $L | .pl as $P | .out += ($G | map(. as $r | ($P["\($r.y)|\($r.nm)|\($r.pos)"] // {n: 0, e: 0, ops: [], sts: []}) as $h | (if $h.n > 0 then (($h.ops | add) / ($h.ops | length)) else null end) as $mo | $r + {a: {n: $h.n, mo: $mo, ms: (if $h.n > 0 then (($h.sts | add) / ($h.sts | length)) else null end), er: (if $h.n > 0 then $h.e / $h.n else null end), es: (($h.e + 8 * $L) / ($h.n + 8)), L: $L}, reg: ($h.n >= 4 and $mo != null and $mo >= (if $r.pos == "QB" then 0.9 else 0.6 end)), ex: ($mo != null and $r.op < 0.5 * $mo)})) | reduce $G[] as $r (.; "\($r.y)|\($r.nm)|\($r.pos)" as $k | (.pl[$k] // {n: 0, e: 0, ops: [], sts: []}) as $h | (if $h.n > 0 then (($h.ops | add) / ($h.ops | length)) else null end) as $mo | ($h.n >= 4 and $mo != null and $mo >= (if $r.pos == "QB" then 0.9 else 0.6 end)) as $reg | ($mo != null and $r.op < 0.5 * $mo) as $ex | .pl[$k] = ($h | .n += 1 | .e += (if $ex then 1 else 0 end) | .ops = ((.ops + [$r.op]) | if length > 8 then .[1:] else . end) | .sts = ((.sts + [$r.st]) | if length > 8 then .[1:] else . end)) | (if $reg then (.N += 1 | .E += (if $ex then 1 else 0 end)) else . end))) | .out[] | select(.reg)' > S/CLA-517_scripts/nfl_asof.jsonl
```

F4 (`out_nfl.json`): rows with a weekly-stats match. The date key is `"\(.y)-\(.w + 100)"`, so weeks sort as strings. The synthetic floor is `floor(0.5 × earlier mean of the main stat)`, kept when it is 10+ yards. Contrasts by the as-of flag, by realised exit, and by era (2023-24 vs 2025-26), plus the subset with an earlier mean of 60+ yards.

## Traps found this session

- `sk26.jsonl` has a field `a` (assists). Dispatching a two-file join on `has("a")` matched both files and returned nothing.
- `CLA-255_scripts/asof.jsonl` starts at each pitcher's third start. Rebuild histories from `pg_*.jsonl`.
- One MLB start has `act_pa` = 0, which stops any P/PA division. Guard `apa > 0`.
- NFL 2026: week 16's Sunday is Dec 27 (sealed), so cut 2026 at week 15. Snap files list only players who took a snap, so a full DNP is absent. That is correct, because a DNP voids rather than misses.
- A recursive `grep -l` over `data/raw/grading` matched 300+ NBA files (an `ejected` key in the box), not play text. NFL ejections were not counted.
