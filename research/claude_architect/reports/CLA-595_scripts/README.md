# CLA-595 scripts: NFL-05 opponent blitz rate × live sharp-market integration

Written 2026-12-28 by Claude Architect worker 8. Python script execution was refused in this runner (`python3 -c` needs approval), so every number in the report came from the single-line `jq` programs below, run with absolute paths (no `cd`). `cla595_blitz_live_gate.py` is a prototype and has **not been executed**.

`R/` = `/workspace/master-betting/research/claude_architect/reports/`.

No SQLite file was opened. No game on or after 2026-12-27 is in any output: the Odds API snapshots end 2024-02; the 2026 ESPN files used are exactly the 81 games in `R/CLA-592_scripts/qb_halves.jsonl` (Oct 22 – Dec 26, 2026); the placed-leg pass filters `date < "2026-12-27"`.

## Inputs (read-only)

- `R/CLA-131_scripts/bzf.jsonl` — strictly-prior opponent blitz twin per game × offence (`bz16r` = within-week rank of the 16-game defensive-back QB-hit rate, `prr` = rank of all-QB-hit rate, `r_ypd` = expected starter's shrunk yards-per-dropback gap vs high-blitz defences).
- `R/CLA-591_scripts/glx.jsonl` — 1,678 team-games 2021-23 with Odds API consensus open/close implied team totals (`oi`, `ci`), move `mv`, total move `tlmv`, Pinnacle move `mvp`, Pinnacle last-update age `plu`, starter flag `ok`.
- `R/CLA-591_scripts/legs_mv.jsonl` — walk-forward QB passing-yard floors (638) and receiver floors at T 0.85 (3,276 rows) with move fields.
- `R/CLA-081_scripts/feat.jsonl` — position per player id.
- `data/raw/nfl_games.csv` — final scores.
- `R/CLA-592_scripts/qb_halves.jsonl` — per passer × half attempts and yards, 2026 (81 games).
- `data/raw/grading/espn_nfl_<id>.json` for those 81 ids — sack plays.
- `R/CLA-221_scripts/legs221.jsonl`, `legs221_timing.jsonl` — 266 placed Kalshi NFL legs with as-of blitz buckets and pre/in-game timing.

## Outputs

| File | Rows | Content |
|---|---:|---|
| `sc.jsonl` | 1,931 | nflverse game id, season, away/home team and score, 2020-2026 (2026 rows with blank scores are skipped by the joins; none is used) |
| `gb.jsonl` | 1,678 | `glx` team-games + opponent blitz/pressure ranks + team points (1,674 with a starter flag; 1,656 with a blitz rank) |
| `lb.jsonl` | 3,914 | floor legs + opponent ranks + position (638 QB, 2,735 WR, 541 TE) |
| `sk_halves.jsonl` | 226 | sacks per game × passer × half (2026; 395 sacks on the 162 primary passers) |
| `live26.jsonl` | 162 | primary passer per 2026 team-game: H1/H2 attempts and yards, H1/H2 sacks, team spread, total, opponent blitz rank (158 matched; 0 opponent mismatches) |

## Programs (as run)

**Q1 scores**
```
grep -E '^202[0-6]_' data/raw/nfl_games.csv | jq -R -c 'split(",") | {g:.[0], s:(.[1]|tonumber), at:.[7], as:(.[8]|tonumber?), ht:.[9], hs:(.[10]|tonumber?)}' > R/CLA-595_scripts/sc.jsonl
```

**Q2 sacks by half** (file list = the 81 ids of `qb_halves.jsonl`, passed explicitly; a glob is refused)
```
cat <81 files> | jq -c '(.header.id) as $id | [.drives.previous[]?.plays[]? | select((.text // "") | test("sacked")) | select((.text // "") | test("No Play") | not) | {per: .period.number, q: ([.text | capture("(?<q>[A-Z][A-Za-z.-]+) sacked")] | first | .q), wc: .wallclock}] | group_by(.q + "|" + (if .per <= 2 then "1" else "2" end)) | map({gid: $id, q: .[0].q, h: (if .[0].per <= 2 then 1 else 2 end), sk: length}) | .[]' > R/CLA-595_scripts/sk_halves.jsonl
```

**Q3 team-game join**
```
cat R/CLA-131_scripts/bzf.jsonl R/CLA-595_scripts/sc.jsonl R/CLA-591_scripts/glx.jsonl | jq -c -n 'reduce inputs as $r ({B:{}, S:{}, L:[]}; if ($r|has("bz16")) then .B[$r.g+"|"+$r.tm] = {bzr:$r.bzr, bz16r:$r.bz16r, prr:$r.prr, dsk:$r.dsk, ry:$r.r_ypd, eqb:$r.eqb, qb:$r.qb} elif ($r|has("hs")) then .S[$r.g] = $r elif ($r|has("oi")) then .L += [$r] else . end) | .B as $B | .S as $S | .L[] | . as $l | ($B[$l.g+"|"+$l.tm] // {}) as $b | $S[$l.g] as $s | select($s != null and $s.hs != null) | (if $l.tm == $s.ht then $s.hs else $s.as end) as $pts | {g, s, w, tm, home, oi, ci, mv, tlmv, mvp, plu, ok, pts: $pts, bz16r: $b.bz16r, prr: $b.prr, bzr: $b.bzr, dsk: $b.dsk, ry: $b.ry}' > R/CLA-595_scripts/gb.jsonl
```

**Q4 market move and residual by tercile** (report §4.1; SE clustered by season-week)
```
jq -s -c 'def tb: if . == null then "na" elif . < 0.3334 then "lo" elif . < 0.6667 then "mid" else "hi" end; def cst(f): (map({k: (.s*100+.w), v: f})) as $R | ($R|length) as $n | ($R|map(.v)|add/$n) as $m | ($R|group_by(.k)|map(map(.v - $m)|add)) as $C | ($C|length) as $c | {n:$n, m:($m*100|round/100), se:((($C|map(.*.)|add) * $c/($c-1) | sqrt)/$n*100|round/100)}; def cell: {mv: cst(.mv), r_close: cst(.pts - .ci), r_open: cst(.pts - .oi)}; map(select(.ok != null)) as $A | {N: ($A|length), cov: ($A|map(select(.bz16r != null))|length), all: ($A|cell), bz16: ($A|map(select(.bz16r != null))|group_by(.bz16r|tb)|map({k:(.[0].bz16r|tb)} + cell)), pr: ($A|map(select(.prr != null))|group_by(.prr|tb)|map({k:(.[0].prr|tb)} + cell)), resp: ($A|map(select(.ry != null))|group_by(if .ry <= (0 - 0.342) then "bad" elif .ry < 0.127 then "mid" else "good" end)|map({k:(.[0].ry | if . <= (0 - 0.342) then "bad" elif . < 0.127 then "mid" else "good" end)} + cell)), ix_hiBZ_bad: ($A|map(select(.bz16r != null and .ry != null and .bz16r >= 0.6667 and .ry <= (0 - 0.342)))|cell)}' R/CLA-595_scripts/gb.jsonl
```

**Q5 leg join**
```
cat R/CLA-131_scripts/bzf.jsonl R/CLA-081_scripts/feat.jsonl R/CLA-591_scripts/legs_mv.jsonl | jq -c -n 'reduce inputs as $r ({B:{}, P:{}, L:[]}; if ($r|has("bz16")) then .B[$r.g+"|"+$r.tm] = {bz16r:$r.bz16r, prr:$r.prr, ry:$r.r_ypd} elif ($r|has("f")) then (if $r.s >= 2021 then .P[$r.pid] = $r.k else . end) elif ($r|has("fam")) then .L += [$r] else . end) | .B as $B | .P as $P | .L[] | . as $l | ($B[$l.g+"|"+$l.tm] // {}) as $b | {fam, mk, k, T, g, s, wk, tm, pid, pos: (if .fam == "qb" then "QB" else ($P[$l.pid] // "?") end), p, y, mv, mvp, tlmv, ci, bz16r: $b.bz16r, prr: $b.prr, ry: $b.ry}' > R/CLA-595_scripts/lb.jsonl
```

**Q6 leg cells** (report §4.2; one row per game × player × market; SE clustered by team-game)
```
jq -s -c 'def tb: if . == null then "na" elif . < 0.3334 then "lo" elif . < 0.6667 then "mid" else "hi" end; def mb: if . <= -1 then "dn" elif . >= 1 then "up" else "flat" end; def cl: (group_by(.g+"|"+.tm) | map({a:(map(.y - .p)|add), n:length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.a)|add)/$N) as $m | ($C|length) as $c | {n:$N, p:((map(.p)|add)/$N*1000|round/10), hit:((map(.y)|add)/$N*1000|round/10), d:($m*1000|round/10), se:((($C|map((.a - $m*.n)*(.a - $m*.n))|add) * $c/($c-1)|sqrt)/$N*1000|round/10)}; map(select(.bz16r != null)) | group_by(.g+"|"+.pid+"|"+.mk) | map(.[0]) | map(. + {grp: (.mk + "_" + (if .pos == "RB" then "RB" elif .pos == "QB" then "QB" else "WRTE" end))}) | group_by(.grp) | map({grp: .[0].grp, all: cl, bz: (group_by(.bz16r|tb)|map({k:(.[0].bz16r|tb)} + cl)), pr: (group_by(.prr|tb)|map({k:(.[0].prr|tb)} + cl)), hi_by_mv: (map(select(.bz16r >= 0.6667))|group_by(.mv|mb)|map({k:(.[0].mv|mb)} + cl)), rest_by_mv: (map(select(.bz16r < 0.6667))|group_by(.mv|mb)|map({k:(.[0].mv|mb)} + cl))}) | .[]' R/CLA-595_scripts/lb.jsonl
```

**Q7 walk-forward cell recalibration** (report §4.3; folds = leave-one-season-out over 2022/2023; shift = Σ(y−p)/(n+100); dB > 0 is worse)
```
jq -s -c 'def tb: ...same...; def mb: ...same...; def cellk($f): if $f == "bz" then (.bz16r|tb) elif $f == "pr" then (.prr|tb) elif $f == "bzmv" then ((if .bz16r >= 0.6667 then "hi" else "rest" end) + "_" + (.mv|mb)) else "mv_" + (.mv|mb) end; map(select(.bz16r != null)) | group_by(.g+"|"+.pid+"|"+.mk) | map(.[0]) | map(. + {grp: (if .fam == "qb" then "py_QB" else .mk + "_WRTE" end)}) | . as $A | [ ($A|map(.grp)|unique[]) as $gr | ("bz","pr","mv","bzmv") as $f | ($A|map(select(.grp == $gr))) as $G | [ (2022, 2023) as $S | ($G|map(select(.s != $S))) as $tr | ($tr|group_by(cellk($f))|map({key:(.[0]|cellk($f)), value:((map(.y - .p)|add)/(length + 100))})|from_entries) as $sh | $G[] | select(.s == $S) | (.p + ($sh[cellk($f)] // 0) | if . > 0.995 then 0.995 elif . < 0.005 then 0.005 else . end) as $q | {c:(.g+"|"+.tm), x:(((.y - $q)*(.y - $q)) - ((.y - .p)*(.y - .p))), b0:((.y - .p)*(.y - .p))} ] as $W | ($W|length) as $N | ($W|group_by(.c)|map(map(.x)|add)) as $C | (($C|add)/$N) as $m | ($C|length) as $c | {grp:$gr, f:$f, N:$N, brier0:(($W|map(.b0)|add)/$N*10000|round/10000), dB_e4:($m*10000*100|round/100), se_e4:((($W|group_by(.c)|map((map(.x)|add) - $m*length)|map(.*.)|add) * $c/($c-1) | sqrt)/$N*10000*100|round/100)} ] | .[]' R/CLA-595_scripts/lb.jsonl
```

**Q8 game totals** (report §4.4; game blitz = mean of both opponents' `bz16r`, terciles at 0.408/0.592 as CLA-131; move bins ±1.5)
```
jq -s -c 'def tb: if . < 0.408 then "lo" elif . < 0.592 then "mid" else "hi" end; def mb: if . <= -1.5 then "dn" elif . >= 1.5 then "up" else "flat" end; map(select(.bz16r != null)) | group_by(.g) | map(select(length == 2)) | map({g:.[0].g, s:.[0].s, w:.[0].w, gbz:((.[0].bz16r + .[1].bz16r)/2), ct:(.[0].ci + .[1].ci), ot:(.[0].oi + .[1].oi), tm:.[0].tlmv, T:(.[0].pts + .[1].pts)}) | . as $G | def st: length as $n | {n:$n, r:((map(.T - .ct)|add)/$n*100|round/100), lo10:((map(select(.T <= .ct - 10))|length)/$n*1000|round/10), hi10:((map(select(.T >= .ct + 10))|length)/$n*1000|round/10), mvt:((map(.tm)|add)/$n*100|round/100)}; {N:($G|length), all:($G|st), gbz:($G|group_by(.gbz|tb)|map({k:(.[0].gbz|tb)} + st)), gbz_x_mv:($G|group_by([(.gbz|tb), (.tm|mb)])|map({k:[(.[0].gbz|tb), (.[0].tm|mb)]} + st))}' R/CLA-595_scripts/gb.jsonl
```

**Q9 live table** (2026; opponent key = offence|away|home in nflverse spelling, `WSH→WAS`, `LAR→LA`)
```
cat R/CLA-131_scripts/bzf.jsonl R/CLA-595_scripts/sk_halves.jsonl R/CLA-592_scripts/qb_halves.jsonl | jq -c -n 'def nv: {"WSH":"WAS","LAR":"LA"}[.] // .; reduce inputs as $r ({B:{}, K:{}, Q:[]}; if ($r|has("bz16")) then (if $r.s == 2026 then .B[$r.tm + "|" + ($r.g|split("_")|.[2]) + "|" + ($r.g|split("_")|.[3])] = {g:$r.g, w:$r.w, d:$r.d, bz16r:$r.bz16r, prr:$r.prr, ry:$r.r_ypd} else . end) elif ($r|has("sk")) then .K[$r.gid+"|"+$r.q+"|"+($r.h|tostring)] = $r.sk elif ($r|has("att")) then .Q += [$r] else . end) | .B as $B | .K as $K | .Q | group_by(.gid) | map((map(.tm)|unique) as $T | $T[0] as $t0 | ((map(.home)|first)) as $hm | ($T|map(select(. != $hm))|first) as $aw | group_by(.tm) | map(. as $rows | (group_by(.q) | map({q:.[0].q, a:(map(.att)|add)}) | max_by(.a) | .q) as $pq | ($rows|map(select(.q == $pq))) as $P | ($P|map(select(.h == 1))|first // {att:0,yds:0,cmp:0,int:0}) as $h1 | ($P|map(select(.h == 2))|first // {att:0,yds:0,cmp:0,int:0}) as $h2 | $rows[0] as $f | ($B[($f.tm|nv) + "|" + ($aw|nv) + "|" + ($hm|nv)] // {}) as $b | {gid:$f.gid, ptd:$f.ptd, tm:$f.tm, opp:(if $f.tm == $hm then $aw else $hm end), q:$pq, home:(if $f.tm == $hm then 1 else 0 end), spt:(if $f.sp == null then null elif $f.tm == $hm then $f.sp else 0 - $f.sp end), ou:$f.ou, a1:$h1.att, y1:$h1.yds, i1:$h1.int, a2:$h2.att, y2:$h2.yds, sk1:($K[$f.gid+"|"+$pq+"|1"] // 0), sk2:($K[$f.gid+"|"+$pq+"|2"] // 0), g:$b.g, d:$b.d, bz16r:$b.bz16r, prr:$b.prr, ry:$b.ry})) | .[][]' > R/CLA-595_scripts/live26.jsonl
```

**Q10 halftime walk-forward** (report §4.5; train Oct 22–Nov 30, test Dec 1–26; OLS of H2 yards on [1, y1/100, a1/10, spt/7, (ou−44)/7] plus variants; rung probability from a normal residual with half-yard continuity; full-game rungs 150–275 still open at half). Body as run is in the session log; the core is

`def fit($v): normal equations + Gauss-Jordan (ridge 0.01 off the intercept)`, `p = 1 − Φ((K − y1 − 0.5 − μ2)/sd)`, paired Brier vs base clustered by team-game.

**Q11 placed legs** (report §4.6)
```
cat R/CLA-221_scripts/legs221_timing.jsonl R/CLA-221_scripts/legs221.jsonl | jq -c -n 'reduce inputs as $r ({T:{}, L:[]}; if ($r|has("timing")) then .T[$r.ticker+"|"+$r.side] = $r.timing else .L += [$r] end) | .T as $T | .L | map(. + {timing: ($T[.ticker+"|"+.side] // "unk")}) | map(select(.date < "2026-12-27")) | {n:length, by: (group_by([.timing, (.fam // "?"), (.bb // "na")]) | map({k:[.[0].timing, .[0].fam, .[0].bb], n:length, hit:((map(.y)|add)/length*1000|round/10), nask:(map(select(.ask != null))|length), ask:((map(select(.ask != null)|.ask)|if length > 0 then add/length*1000|round/10 else null end)), games:(map(.g)|unique|length)}))}'
```

## Traps found this session

- **Opponent key for the home team.** Keying the 2026 blitz row by `offence|home` silently matches the home offence to its *own* home game against a different opponent (first draft: CHI on Oct 22 joined to the week-16 GB game). Key by `offence|away|home`; the validation `d == opp` returned 0 mismatches after the fix.
- jq precedence: `[map(.x)|min, (map(.x)|max)]` runs the second element on the mapped strings; parenthesise each element.
- `cd …/reports && jq … > file` is refused; use absolute paths with no `cd`.
- `legs_mv.jsonl` receiver legs are WR and TE only (no RB rows), so the checkdown hypothesis (RB receptions vs blitz) cannot be re-tested from this file; CLA-131 already rejected it on the full floor table.
