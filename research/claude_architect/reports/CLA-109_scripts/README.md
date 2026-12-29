# CLA-109 reproduction notes

Run from the repo root. Read-only on `data/` and on other reports' extracts; writes only into this folder. No SQLite, parquet or network source was opened. Python and DuckDB were refused in the worker session, so every executed program is an inline single-line `jq` call. `cla109_ceiling_risk.py` was written but **not executed**; run `--selftest` first.

`R=research/claude_architect/reports`, `OUT=$R/CLA-109_scripts`

## Files

| File | Rows | Content |
|---|---:|---|
| `f109.jsonl` | 3,965 | `CLA-082_scripts/pg82.jsonl` rows (minus `wp`) plus `d` (ESPN game date), `h` (prior-20 sums: `sm` minutes, `dr`, `orb` rebounds, `dchs`, `ochs` on-floor defensive / offensive rebound chances, `asum` assists, `fgs` own makes, `tfs` on-floor team makes), `pool` (as-of expected pools for tonight: `dch`, `och`, `fgm`, league means `ldch`, `lfgm`), `act` (realized pools; diagnostics only, never a feature) |
| `oof109.jsonl` | 10 + 23,485 | Weight rows (`st`, `fold` 1-5, `w0, w1, w1p, w1t, w1v, w1a, w2`; fold 5 is fit on all rows and has no test rows) then out-of-fold rung rows: `st` (reb / ast), `g, id, nm, t, pos, sd, b` (block), `k, mu0, mur, much, pmin, l3, mhi, bp, poolx, totx, vac, promo, blow, sd10, fm, sr`, realized `s, min, v, y`, and `p0, p1, p1p, p1t, p1v, p1a, p2` |
| `budget.jsonl` | 214 | One row per team-game with a production forecast: `avail` (sum of projected minutes of players not Out / Suspension in the last pre-tip forecast), `n_avail`, `out_min`, `n_out`, `out20`, `q_min` |
| `legs109.jsonl` | 2,307 | Real Kalshi rebounds / assists NO legs (`CLA-053_scripts/nba_panel_box.jsonl`) joined to their out-of-fold row and budget row |
| `cla109_ceiling_risk.py` | - | Prototype ladder, flags, shadow verdict, alternative picker. Not executed |

All `p*` values are P(stat >= rung `k`). For a NO leg use `1 - p`.

## 1. Feature table (`f109.jsonl`)

```
cat $R/CLA-067_scripts/pg.jsonl $R/CLA-082_scripts/pg82.jsonl | jq -s -c 'def mean: if length == 0 then null else (add / length) end; (map(select(has("players")))) as $G | (map(select(has("wr")))) as $P | ($G | map(. as $g | $g.teams[] as $me | ($g.teams[] | select(.a != $me.a)) as $op | ($g.players | map(select(.t == $me.a))) as $pl | ($g.players | map(select(.t == $op.a))) as $ol | {g: $g.id, d: $g.date, t: $me.a, opp: $op.a, dch: (($pl | map(.dreb) | add) + ($ol | map(.oreb) | add)), och: (($pl | map(.oreb) | add) + ($ol | map(.dreb) | add)), fgm: ($pl | map(.fgm) | add), fgma: ($ol | map(.fgm) | add), tmin: ($pl | map(.min) | add)})) as $TG | ($TG | reduce .[] as $r ({}; .[$r.g + "|" + $r.t] = $r)) as $TGL | ($TG | group_by(.d) | reduce .[] as $grp ({n: 0, sd: 0, sf: 0, m: {}}; .m[$grp[0].d] = (if .n == 0 then null else {dch: (.sd / .n), fgm: (.sf / .n)} end) | .n += ($grp | length) | .sd += ($grp | map(.dch) | add) | .sf += ($grp | map(.fgm) | add)) | .m) as $LG | ($TG | group_by(.t) | map(sort_by(.d) | . as $a | range(0; length) as $i | $a[$i] as $c | ($a[0:$i]) as $h | {key: ($c.g + "|" + $c.t), value: (if $i < 5 then null else {dch: ($h | map(.dch) | mean), och: ($h | map(.och) | mean), fgm: ($h | map(.fgm) | mean), fgma: ($h | map(.fgma) | mean)} end)}) | from_entries) as $TF | ([$G[] | . as $g | .players[] | select(.min > 0) | $TGL[$g.id + "|" + .t] as $tg | {id, g: $g.id, d: $g.date, min, reb, dreb, oreb, ast, fgm, dch: $tg.dch, och: $tg.och, tfgm: $tg.fgm, tmin: $tg.tmin}] | group_by(.id) | map(sort_by(.d) | . as $a | range(0; length) as $i | {key: ($a[$i].g + "|" + $a[$i].id), value: ($a[0:$i] | .[-20:] | {n: length, sm: (map(.min) | add), dr: (map(.dreb) | add), orb: (map(.oreb) | add), dchs: (map(.min * 5 / .tmin * .dch) | add), ochs: (map(.min * 5 / .tmin * .och) | add), asum: (map(.ast) | add), fgs: (map(.fgm) | add), tfs: (map(.min * 5 / .tmin * .tfgm) | add)})}) | from_entries) as $PH | $P[] | . as $r | $PH[$r.g + "|" + $r.id] as $h | $TF[$r.g + "|" + $r.t] as $tf2 | $TF[$r.g + "|" + $r.opp] as $of2 | $TGL[$r.g + "|" + $r.t] as $tg | $LG[$tg.d] as $lg | ($r | del(.wp)) + {d: $tg.d, h: $h, pool: (if $tf2 == null or $of2 == null or $lg == null then null else {dch: ($tf2.dch + $of2.och - $lg.dch), och: ($tf2.och + $of2.dch - $lg.dch), fgm: ($tf2.fgm + $of2.fgma - $lg.fgm), ldch: $lg.dch, lfgm: $lg.fgm} end), act: {dch: $tg.dch, och: $tg.och, tfgm: $tg.fgm, tmin: $tg.tmin}}' > $OUT/f109.jsonl
```

Checks run: 3,965 rows, all with `h` and `pool`; the prior-20 minute sum in `h.sm` equals `wm | add` on every row (maximum absolute difference 0), so the window matches `pg82.jsonl`. Expected total rebound pool: mean 87.8, SD 3.7; realized: mean 86.2, SD 8.4.

## 2. Walk-forward ladders (`oof109.jsonl`)

Input `$OUT/f109.jsonl`. `clip`, `sig`, `mean`, `dot`, `solve`, `fit($rows; $K; $lam)` are copied unchanged from `CLA-082_scripts/README.md` section 2 (7 Newton steps, ridge on every weight except the intercept). The body after those definitions:

```
def shp($k; $m; $c): (($k - 0.5 - $m) / (($m + 1) | sqrt)) as $z | [1, $z, ($z * $z), ((($m + 1) | log) - $c)]; def r3: map(. * 1000 | round / 1000); map(select(.pmin >= 5 and .pool != null)) | (map(.sd) | unique) as $dates | ($dates | length) as $nd | (reduce range(0; $nd) as $i ({}; .[$dates[$i]] = (($i * 5 / $nd) | floor))) as $blk | ("reb", "ast") as $S | (if $S == "reb" then 1.8 else 1.5 end) as $c | [.[] | . as $r | ($r.wm | add) as $M | (if $S == "reb" then $r.wr else $r.wa end) as $w | ($w | mean) as $mu0 | (($w | add) / $M * 36) as $r36 | ($r.wm[-3:] | mean) as $l3 | ([$l3, $r.pmin] | max) as $mhi | ($r36 * $mhi / 36) as $mur | (if $S == "reb" then (($mhi / 48) * ((($r.h.dr + 0.14 * 30) / ($r.h.dchs + 30)) * $r.pool.dch + (($r.h.orb + 0.06 * 30) / ($r.h.ochs + 30)) * $r.pool.och)) else ((($r.h.asum + 0.15 * 20) / (([$r.h.tfs - $r.h.fgs, 1] | max) + 20)) * ([(($mhi / 48) * $r.pool.fgm - ($r.h.fgs / $M) * $mhi), 0.5] | max)) end) as $much | (if $S == "reb" then (if $r.pos == "C" then 1 else 0 end) else (if $r.pos == "G" then 1 else 0 end) end) as $bp | (if $S == "reb" then (($r.pool.dch + $r.pool.och - 2 * $r.pool.ldch) / 4) else (($r.pool.fgm - $r.pool.lfgm) / 3) end) as $poolx | ((($r.tot // 225) - 225) / 10) as $totx | ((if $S == "reb" then (($r.v.frb // 0) / 6) else (($r.v.fa // 0) / 4) end) | clip(0; 3)) as $vac | (if ($r.sl and $r.sr <= 0.3) then 1 else 0 end) as $promo | ((($r.tsp // 0) | if . < 0 then (0 - .) else . end) as $as | ([$as - 6, 0] | max) / 5) as $blow | (if $S == "reb" then (4, 6, 8, 10, 12, 14, 16) else (4, 6, 8, 10, 12, 14) end) as $k | select($k >= $mu0 + 2 and $k <= $mu0 + 9) | {..., x0: shp($k; $mu0; $c), x1: (shp($k; $mur; $c) + [$bp]), x2: (shp($k; $much; $c) + [$bp])}] as $legs | (range(1; 6) as $F | ($legs | map(select(.b < $F))) as $tr | ($legs | map(select(.b == $F))) as $te | fit($tr | map({x: .x0, y}); 4; 0.5) as $w0 | fit($tr | map({x: .x1, y}); 5; 0.5) as $w1 | fit($tr | map({x: (.x1 + [.poolx]), y}); 6; 0.5) as $w1p | fit($tr | map({x: (.x1 + [.totx]), y}); 6; 0.5) as $w1t | fit($tr | map({x: (.x1 + [.vac]), y}); 6; 0.5) as $w1v | fit($tr | map({x: (.x1 + [.poolx, .totx, .vac, .promo, .blow]), y}); 10; 0.5) as $w1a | fit($tr | map({x: .x2, y}); 5; 0.5) as $w2 | ...)
```

Arms: `p0` = shape on the last-20 mean; `p1` = shape on rate x ceiling minutes + position flag; `p1p` = `p1` + pool; `p1t` = `p1` + closing total; `p1v` = `p1` + vacancy; `p1a` = `p1` + pool, total, vacancy, promotion, blowout; `p2` = shape on the rebound-chance (or assist-pool) mean + position flag. The run took about seven minutes as a background command; two scoring passes started before it ended failed on the half-written last line, so wait for the completion notice.

All-data weights (fold 5): rebounds `w0 = [-0.315, -1.312, -0.007, -0.414]`, `w1 = [-0.736, -1.168, -0.065, -0.602, 0.485]`, `w1v = [-0.951, -1.113, -0.08, -0.569, 0.483, 0.29]`; assists `w0 = [-0.211, -1.439, -0.034, -0.041]`, `w1 = [-0.536, -1.272, -0.091, -0.029, 0.027]`, `w1v = [-0.929, -1.195, -0.11, 0.033, 0.013, 0.349]`.

## 3. Minutes budget (`budget.jsonl`)

```
cat $R/CLA-058_scripts/fcj.jsonl $R/CLA-053_scripts/fc_rows.jsonl | jq -s -c '(map(select(has("key"))) | reduce .[] as $r ({}; .[$r.g] = ([(.[$r.g] // 0), $r.f] | max))) as $FM | map(select(has("k") and $FM[.e] != null) | . + {fe: (.f | .[0:19] + "Z" | fromdateiso8601)}) | map(select(.fe <= $FM[.e])) | group_by(.e + "|" + .tm) | map((map(.fe) | max) as $mx | map(select(.fe == $mx)) | unique_by(.k) | {g: .[0].e, tm: .[0].tm, d: .[0].d, fe: $mx, n: length, avail: (map(select(.st != "Out" and .st != "Suspension") | .pm) | add // 0), n_avail: (map(select(.st != "Out" and .st != "Suspension")) | length), out_min: (map(select(.st == "Out" or .st == "Suspension") | .pm) | add // 0), n_out: (map(select(.st == "Out" or .st == "Suspension")) | length), out20: (map(select((.st == "Out" or .st == "Suspension") and .pm >= 20)) | length), q_min: (map(select(.st == "Questionable" or .st == "Day-To-Day") | .pm) | add // 0)}) | .[]' > $OUT/budget.jsonl
```

Traps: `fc_rows.jsonl` repeats a snapshot when two forecast files share a build time, so `unique_by(.k)` is required (without it the mean available sum is 375 minutes instead of 276); fetch times come in two formats, hence `.[0:19] + "Z"`.

## 4. Real-leg join (`legs109.jsonl`)

`cat $OUT/oof109.jsonl $OUT/budget.jsonl $R/CLA-053_scripts/nba_panel_box.jsonl | jq -s -c`. Join key `stat | gid | name key | rung`; legs filtered to `side == "no"`, `j == "ok"`, `ask != null`, market `player_rebounds` or `player_assists`. Name key:

```
def nk: ascii_downcase | gsub("č|ć"; "c") | gsub("š"; "s") | gsub("ž"; "z") | gsub("ö|ó|ō"; "o") | gsub("ü|ū|ú"; "u") | gsub("é|è|ē"; "e") | gsub("á|ā"; "a") | gsub("í|ī"; "i") | gsub("ñ|ņ"; "n") | gsub("ģ"; "g") | gsub("ķ"; "k") | gsub("đ"; "d") | gsub("[^a-z ]"; "") | gsub(" (jr|sr|ii|iii|iv)$"; "") | gsub(" "; "");
```

2,307 of 3,880 legs join (1,339 rebounds, 968 assists, 15 dates). Unjoined legs are games not on disk, players with fewer than 8 earlier games, or rungs outside mean + 2 to mean + 9.

## 5. Scoring

Date-clustered mean and standard error (`.sd` is the slate date):

```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.sd) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | [$m, ((($d | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];
```

Flag definitions used on real legs: `pg6 = mhi - pm` (panel `pm` is the production projected minutes), `fl = pg6 >= 6 or vac >= 1 or bgap >= 4 or promo == 1`, `q = 1 - p1v`. Same-team pairs: rebounds rows with `p0 <= 0.25`, position F or C, each player's highest-`p1v` rung, all pairs within a team-game.

## 6. Dec 26 case

Tickets: `grep "26DEC26TORORL-ORLNVUCEVIC" data/real_kalshi_combos.jsonl`. Production forecast: `data/predictions/nba_2026-12-26_1345.json` at `.players["nikola vucevic"]` and `["wendell carter"]` (`projected_minutes`, `markets.player_rebounds.{mean, predictive_sd, pmf, vacated_adj}`). Ladder values: take each player's last row in `f109.jsonl`, append that game to the window, and score rung 12 with the fold-5 weights (Vucevic: `p0` 0.0098, `p1` 0.1786, `p1v` 0.155 / 0.247 / 0.305 at vacancy 0 / 2 / 3).

## Traps met

- A jq pass over a file that a background job is still writing fails with "Unfinished JSON term"; it can also succeed on a partial file. Re-run every pass after the job's completion notice.
- The Cleaning the Glass files are one snapshot dated Dec 26 and were used only for a same-date cross-check (30 teams: box ORB% vs vendor ORB% r = 0.966); they are not a feature for any earlier game.
- Production projected minutes are not normalised to 240 per team (mean 276 over 14.8 non-Out players), so "240 minus available minutes" is positive on only 26 of 214 team-games.
