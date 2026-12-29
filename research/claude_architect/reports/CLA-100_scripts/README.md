# CLA-100 helper files

Everything in the CLA-100 report was computed with inline single-line `jq`. Python and DuckDB were refused in this runner. No database or parquet file was read. The programs below were run by hand on 2026-12-26; paste them inline (the runner refuses `jq -f`). Paths are relative to the repo root. `R=research/claude_architect/reports`.

## Files

| File | Rows | Built from |
|---|---:|---|
| `nba_margin.json` | 1 object, 1,577 games | `CLA-033_scripts/ls_2025_26.jsonl` + `CLA-075_scripts/nba_ls_2026_27.jsonl` |
| `nba_agg.txt` | 384 lines | streaming pass over the leg table (program 3) |
| `nba_best.txt` | 32 lines | streaming pass over the leg table (program 4) |
| `mlb_innings.jsonl` | 7,288 | `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json` |

`nba_live_legs.jsonl` (341,719 rows, 59 MB) was deleted after aggregation. Program 2 rebuilds it in under two minutes. Do not slurp it with `jq -s` (the process is killed); use `jq -n` with `reduce inputs`.

## Line formats

- `nba_agg.txt`: `family|season|stat|side|...  legs  hit  mean_p  brier`. Families: `cal` (key ends checkpoint and bucket: b90, c95, d97, e99), `blow` and `blowS` (stars only; key ends in the Q3 margin band), `foul` (key ends checkpoint and tier t0/t1/t2). Season A = 2025-26 (fit), B = 2026-27 (test). Checkpoint 0/1/2 = end of Q1 / half / end of Q3. Side Y = YES floor, N = NO ceiling. Only legs with raw p of 0.90 or more.
- `nba_best.txt`: `season|stat|side|checkpoint  legs  games  hits  games_with_a_miss  hit  mean_p  mean_need_or_room`. One leg per player, stat, side and checkpoint: the lowest raw p in [0.97, 0.995].

## Programs

### 1. Margin lookup

```
cat $R/CLA-033_scripts/ls_2025_26.jsonl $R/CLA-075_scripts/nba_ls_2026_27.jsonl | jq -s -c 'reduce .[] as $g ({}; .[$g.id] = (($g.c[0].ls) as $h | ($g.c[1].ls) as $a | {h: (($h[0] + $h[1]) - ($a[0] + $a[1])), q3: (($h[0] + $h[1] + $h[2]) - ($a[0] + $a[1] + $a[2])), ot: (($h | length) > 4)}))' > $R/CLA-100_scripts/nba_margin.json
```

### 2. Leg table (frozen CLA-033 parameters, fixed rung grid)

```
cat $R/CLA-100_scripts/nba_margin.json $R/CLA-033_scripts/rows.jsonl | jq -c -n 'def nbtail($m; $k; $r): if $r <= 0 then 1 else (1 - (reduce range(0; $r) as $j ({t: pow($k / ($k + $m); $k), s: 0}; .s += .t | .t = .t * ($j + $k) / ($j + 1) * $m / ($k + $m)) | .s)) end; def ab: if . == null then null elif . < 0 then 0 - . else . end; input as $M | inputs | . as $r | ($M[$r.g]) as $mg | ({st: "reb", x: $r.reb, mu: $r.muR, T: $r.R, sh: [0.273, 0.527, 0.781], k: [20, 10, 5], L: [4, 6, 8, 10, 12, 14, 16], mn: 3}, {st: "ast", x: $r.ast, mu: $r.muA, T: $r.A, sh: [0.288, 0.535, 0.805], k: [1000, 1000, 1000], L: [2, 4, 6, 8, 10, 12, 14], mn: 2}, {st: "pts", x: $r.pts, mu: $r.muP, T: $r.P, sh: [0.266, 0.515, 0.781], k: [8, 4, 4], L: [10, 15, 20, 25, 30, 35, 40], mn: 8}) as $s | select($s.mu >= $s.mn) | range(0; 3) as $c | ($s.x[0:($c + 1)] | add) as $x | $s.sh[$c] as $sh | ((1 - $sh) * ($s.mu * 8 + $x) / (8 + $sh)) as $mr | ($r.pf[0:($c + 1)] | add) as $pf | $s.L[] as $L | select($x < $L) | ($L - $x) as $need | nbtail($mr; $s.k[$c]; $need) as $py | (if $s.T >= $L then 1 else 0 end) as $y | ({sd: "Y", p: $py, y: $y}, {sd: "N", p: (1 - $py), y: (1 - $y)}) | select(.p >= 0.85 and .p <= 0.9995) | . + {sn: $r.s, g: $r.g, d: $r.d[0:10], id: $r.id, st: $s.st, c: $c, L: $L, x: $x, need: $need, mr: ($mr * 100 | round / 100), mu: ($s.mu * 10 | round / 10), pf: $pf, mh: ($mg.h | ab), m3: ($mg.q3 | ab), rem: ($s.T - $x)} | .p = (.p * 10000 | round / 10000)' > $R/CLA-100_scripts/nba_live_legs.jsonl
```

Assists use k = 1000 as a Poisson stand-in. `need` is the distance from the banked count to the rung for both sides.

### 3. Reliability, blowout and foul aggregates (streaming)

```
jq -n -c 'def bk: if . < 0.95 then "b90" elif . < 0.97 then "c95" elif . < 0.99 then "d97" else "e99" end; def m3b: if . == null then "na" elif . < 10 then "a0_9" elif . < 15 then "b10_14" elif . < 20 then "c15_19" else "d20p" end; def tier($c; $pf): if $pf >= ($c + 3) then "t2" elif $pf >= ($c + 2) then "t1" else "t0" end; def star: if .st == "pts" then .mu >= 18 elif .st == "reb" then .mu >= 7 else .mu >= 5 end; reduce (inputs | select(.p >= 0.90)) as $r ({}; ([("cal|" + $r.sn + "|" + $r.st + "|" + $r.sd + "|" + ($r.c | tostring) + "|" + ($r.p | bk)), (if $r.c == 2 then ("blow|" + $r.sn + "|" + $r.st + "|" + $r.sd + "|" + ($r.m3 | m3b)) else empty end), (if ($r.c == 2 and ($r | star)) then ("blowS|" + $r.sn + "|" + $r.st + "|" + $r.sd + "|" + ($r.m3 | m3b)) else empty end), ("foul|" + $r.sn + "|" + $r.st + "|" + $r.sd + "|" + ($r.c | tostring) + "|" + tier($r.c; $r.pf))]) as $ks | reduce $ks[] as $k (.; .[$k].n += 1 | .[$k].y += $r.y | .[$k].p += $r.p | .[$k].b += (($r.p - $r.y) * ($r.p - $r.y)))) | to_entries | sort_by(.key) | .[] | [.key, .value.n, (.value.y / .value.n * 1000 | round / 1000), (.value.p / .value.n * 1000 | round / 1000), (.value.b / .value.n * 10000 | round / 10000)] | map(tostring) | join(" ")' $R/CLA-100_scripts/nba_live_legs.jsonl > $R/CLA-100_scripts/nba_agg.txt
```

### 4. Tightest qualifying rung per player, stat, side, checkpoint (streaming)

Relies on the leg table order (player-game, stat, checkpoint, rung, side).

```
jq -n -c 'def flush($cur): if $cur == null then . else ($cur.sn + "|" + $cur.st + "|" + $cur.sd + "|" + ($cur.c | tostring)) as $k | .acc[$k].n += 1 | .acc[$k].y += $cur.y | .acc[$k].p += $cur.p | .acc[$k].gs[$cur.g] = 1 | .acc[$k].need += $cur.need | (if $cur.y == 0 then .acc[$k].mg[$cur.g] = 1 else . end) end; reduce (inputs | select(.p >= 0.97 and .p <= 0.995)) as $r ({Y: null, N: null, acc: {}}; ($r.g + $r.id + $r.st + ($r.c | tostring)) as $key | .[$r.sd] as $cur | if ($cur != null and $cur.key == $key) then (if $r.p < $cur.p then .[$r.sd] = ($r + {key: $key}) else . end) else (flush($cur) | .[$r.sd] = ($r + {key: $key})) end) | flush(.Y) | flush(.N) | .acc | to_entries | sort_by(.key) | .[] | [.key, .value.n, (.value.gs | length), .value.y, ((.value.mg // {}) | length), (.value.y / .value.n * 10000 | round / 10000), (.value.p / .value.n * 10000 | round / 10000), (.value.need / .value.n * 100 | round / 100)] | map(tostring) | join(" ")' $R/CLA-100_scripts/nba_live_legs.jsonl > $R/CLA-100_scripts/nba_best.txt
```

### 5. MLB innings

```
cat research/freebuff_runs/fbq530_work/raw/sched_2023.json research/freebuff_runs/fbq530_work/raw/sched_2024.json research/freebuff_runs/fbq530_work/raw/sched_2025.json | jq -c '.dates[] | .date as $d | .games[] | select(.gameType == "R" and .status.codedGameState == "F" and (.linescore.innings | length) >= 9) | {pk: .gamePk, d: $d, si: (.linescore.scheduledInnings // 9), h: [.linescore.innings[] | (.home.runs // 0)], a: [.linescore.innings[] | (.away.runs // 0)], hs: .teams.home.score, as: .teams.away.score}' > $R/CLA-100_scripts/mlb_innings.jsonl
```

Tables (remaining runs after innings 5 to 8, all games and by state; fit = 2023 and 2024, test = 2025):

```
jq -s -c '[.[] | . as $g | ($g.d[0:4]) as $y | range(5; 9) as $k | (($g.h[0:$k] | add) + ($g.a[0:$k] | add)) as $T | (($g.h[0:$k] | add) - ($g.a[0:$k] | add)) as $dm | {f: (if $y == "2025" then "test" else "fit" end), k: $k, R: ($g.hs + $g.as - $T), ld: ($dm | if . < 0 then 0 - . else . end | if . > 5 then 5 else . end), hl: (if $dm > 0 then "H" elif $dm < 0 then "A" else "T" end), lost: (if $dm == 0 then 0 elif (($dm > 0) == ($g.hs > $g.as)) then 0 else 1 end)}] | (group_by(.f + (.k | tostring)) | map({t: "all", f: .[0].f, k: .[0].k, n: length, mean: ((map(.R) | add) / length * 100 | round / 100), ge: [range(1; 11) as $r | (map(select(.R >= $r)) | length)]})), (map(select(.k >= 6)) | group_by(.f + (.k | tostring) + .hl + (.ld | tostring)) | map({t: "lead", f: .[0].f, k: .[0].k, hl: .[0].hl, ld: .[0].ld, n: length, lost: (map(.lost) | add), mean: ((map(.R) | add) / length * 100 | round / 100), ge: [range(1; 9) as $r | (map(select(.R >= $r)) | length)]})) | .[] | tojson' $R/CLA-100_scripts/mlb_innings.jsonl
```

`ge[i]` is the number of games with at least i + 1 further runs. `ld` is capped at 5. `hl` is which side leads (H, A) or T for tied.

### 6. NHL remaining goals and empty-net goals by lead

```
jq -s -c '[.[] | . as $g | (if $g.d < "2026-11-15" then "fit" else "test" end) as $f | (2400, 3000, 3300, 3420, 3480) as $t | ([$g.goals[] | select(.t <= $t)]) as $pre | ($pre | length) as $G | (([$pre[] | select(.s == "h")] | length) - ([$pre[] | select(.s == "a")] | length)) as $dm | ($dm | if . < 0 then 0 - . else . end | if . > 3 then 3 else . end) as $ld | {f: $f, t: $t, ld: $ld, R: ($g.fin - $G), en: ([$g.goals[] | select(.t > $t and .t <= 3600 and (.en or .x6))] | length), en6: ([$g.goals[] | select(.t > $t and .t <= 3600 and .x6)] | length)}] | (group_by((.t | tostring) + (.ld | tostring) + .f) | map({t: .[0].t, ld: .[0].ld, f: .[0].f, n: length, mean: ((map(.R) | add) / length * 100 | round / 100), ge: [range(1; 7) as $r | (map(select(.R >= $r)) | length)], engames: (map(select(.en > 0)) | length), engoals: (map(.en) | add), x6goals: (map(.en6) | add)})) | .[] | tojson' $R/CLA-075_scripts/nhl_goals.jsonl
```

### 7. NCAAB fit-quantile rooms tested on later games

```
jq -s -c 'def ab: if . < 0 then 0 - . else . end; def mb: if . <= 3 then "a0_3" elif . <= 7 then "b4_7" elif . <= 12 then "c8_12" elif . <= 19 then "d13_19" else "e20p" end; def q($p): sort | .[((length * $p) | ceil) - 1]; [.[] | select(.m10 != null and .m5 != null and .m2 != null and .tot != null) | . as $g | (if $g.day < "2026-12-01" then "fit" else "test" end) as $f | (["half", $g.half], ["m10", $g.m10], ["m5", $g.m5], ["m2", $g.m2]) as $mk | ($mk[1][0] - $mk[1][1]) as $dm | {f: $f, k: $mk[0], mb: ($dm | ab | mb), R: ($g.tot - $mk[1][0] - $mk[1][1]), lost: (if $dm == 0 then null elif (($dm > 0) == (($g.fin[0] - $g.fin[1]) > 0)) then 0 else 1 end), sw: ((($g.fin[0] - $g.fin[1]) - $dm) * (if $dm >= 0 then 1 else 0 - 1 end))}] | group_by(.k + .mb) | map((map(select(.f == "fit"))) as $F | (map(select(.f == "test"))) as $T | ($F | map(.R) | q(0.98)) as $r98 | ($F | map(.R) | q(0.03)) as $r03 | ($F | map(0 - .sw) | q(0.98)) as $s98 | {k: .[0].k, mb: .[0].mb, nfit: ($F | length), ntest: ($T | length), meanR: (($F | map(.R) | add) / ($F | length) | round), r98: $r98, test_no_over_hit: ($T | map(select(.R <= $r98)) | length), r03: $r03, test_yes_over_hit: ($T | map(select(.R >= $r03)) | length), swing98: $s98, test_swing_hit: ($T | map(select((0 - .sw) <= $s98)) | length), lost_fit: ($F | map(.lost // 0) | add), lost_test: ($T | map(.lost // 0) | add)}) | .[] | tojson' $R/CLA-099_scripts/ncaab_live_base.jsonl
```

### 8. Real-ticket post-tip legs

```
jq -s -c 'map(select(.ask != null and .ask >= 0.85 and .ask < 1 and (.result == "hit" or .result == "miss") and .lead_h != null)) | map(. + {ph: (if .lead_h >= 0 then "pre" else "live" end), kind: (if (.player // null) != null then "prop" else "game" end), y: (if .result == "hit" then 1 else 0 end)}) | group_by(.ticker + .side + .placed[0:10]) | map(min_by(.placed)) | (group_by(.sport + .ph + .kind + .side) | map({sp: .[0].sport, ph: .[0].ph, kind: .[0].kind, side: .[0].side, n: length, hits: (map(.y) | add), ev: (map(.event_id) | unique | length), evmiss: (map(select(.y == 0) | .event_id) | unique | length), ask: ((map(.ask) | add) / length * 1000 | round / 1000)})) | .[] | tojson' research/loss_autopsy/legs_all.jsonl
```

`lead_h` is hours from placement to scheduled tip (`research/loss_autopsy/build_legs.py:272-279`); negative means the game had started.

## Other passes (described)

- **NBA game rules by season (report 2.6):** both line-score files; lead after Q3 and at half, Q4-plus-overtime points, second-half points, swing against the leader; counts per season.
- **Pace (2.5):** `CLA-099_scripts/nba_live_base.jsonl` and `ncaab_live_base.jsonl`; ordinary least squares slope of the later span's deviation from its pre-game share on the earlier span's deviation (shares 0.75 / 0.25 and 0.5 / 0.5 for the NBA, 0.47 / 0.53 for NCAAB, overtime games dropped for NCAAB).
- **NCAAF (2.10):** `CLA-062_scripts/gx.jsonl`, split at the 60th percentile of game dates (2026-11-21).
- **NFL (2.10):** `cat research/live_game/capture/2026-12-*.jsonl | grep -a nfl | jq -c -R 'fromjson? | select(.league == "nfl") ...'`; per event the first period-3 row, the first period-4 row and the final row.
- **Room table (3.3):** smallest r with negative-binomial tail P(R >= r) at or below 0.01, by expected remainder and checkpoint dispersion.
- **Wilson intervals:** z = 1.96 on counts.
