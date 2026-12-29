# CLA-531 scripts — cross-sport bench depth and continuity

Report: `../cla-531_cross_sport_transfer_bench_depth_and_continuity.md`.

- Ran 2026-12-28 01:10–01:40 PT as a Claude Architect parallel worker. Every program is an inline one-line `jq` call; `python3` was refused. No database, parquet decode or network call.
- Abbreviation in commands below: `R=/workspace/master-betting/research/claude_architect/reports` (write the absolute path when running — shell variables in redirects are refused in this runner).
- Holdout: all inputs end before 2026-12-27.

## Inputs reused

| File | From | Used for |
|---|---|---|
| `CLA-517_scripts/nhl_sk.jsonl` | CLA-517 | NHL skater-games (TOI, team, pos) |
| `CLA-517_scripts/nhl_joined.jsonl` | CLA-517 | production v3 SOG/points pmfs + outcomes |
| `CLA-068_scripts/games.jsonl`, `CLA-073_scripts/nhl_espn_odds.jsonl` | CLA-068/073 | NHL goals, DK totals (29 joinable games) |
| `CLA-081_scripts/preds.jsonl`, `feat.jsonl`, `gm.jsonl` | CLA-081 | NFL walk-forward rung probabilities with `f.olc`; closing lines |
| `CLA-062_scripts/gx.jsonl`, `att.jsonl` | CLA-062 | NCAAF games and who-sat shares |
| `CLA-525_scripts/mlb_sp_games.jsonl` | CLA-525 | team-tagged MLB starts 2023–25 |
| `CLA-063_scripts/games_pp.jsonl` | CLA-063 | MLB innings and scores 2023–25 |
| `CLA-517_scripts/mlb_asof.jsonl` | CLA-517 | as-of `bf_exp`, `k_s` |
| `CLA-255_scripts/pg_2026.jsonl` | CLA-255 | 2026 pitcher-games (all pitchers, no team) |
| `CLA-256_scripts/shadow_legs_twin_2026.jsonl` | CLA-256 | real 2026 Kalshi K ladders (bid/ask/mid, result) |

## Programs

### N1 — NHL team-game table → `nhl_tg531.jsonl` (1,200 rows)

```
jq -s -c 'group_by(.gid + "|" + .T) | map({gid: .[0].gid, d: .[0].d, T: .[0].T, pl: (map(.p)), c9: ((map(.toi) | sort | reverse | .[0:9] | add) / (map(.toi) | add)), f6: ((map(select(.pos != "D") | .toi) | sort | reverse | .[0:6] | add) / (map(select(.pos != "D") | .toi) | add))}) | group_by(.T) | map(sort_by(.d, .gid) | . as $a | [range(0; length) | . as $i | $a[$i] + {ch: (if $i == 0 then null else ($a[$i].pl - $a[$i-1].pl | length) end), np: (if $i == 0 then [] else ($a[$i].pl - $a[$i-1].pl) end)}] | . as $b | [range(0; length) | . as $i | ($b[([0, $i-10] | max):$i]) as $h | {gid: $b[$i].gid, d: $b[$i].d, T: $b[$i].T, n: $i, ch: $b[$i].ch, np: $b[$i].np, ch5: ($h[-5:] | map(.ch) | map(select(. != null)) | if length > 0 then add / length else null end), c9a: ($h | map(.c9) | if length > 0 then add / length else null end), f6a: ($h | map(.f6) | if length > 0 then add / length else null end), c9: $b[$i].c9, f6: $b[$i].f6}]) | .[][]' R/CLA-517_scripts/nhl_sk.jsonl > R/CLA-531_scripts/nhl_tg531.jsonl
```

`ch` and `np` are realised dressers (a lineup-lock proxy). `ch5`, `c9a` and `f6a` use strictly earlier games.

### N2 — NHL leg cells → `out_nhl_cells.json`

`cat R/CLA-531_scripts/nhl_tg531.jsonl R/CLA-517_scripts/nhl_joined.jsonl | jq -n -c '<program>'`. The program dispatches on `has("ch5")` and builds the CLA-517 synthetic legs:
- `sog_yes`: highest k with 1 − cdf(k−1) ≥ 0.85.
- `pts_yes`: ≥ 0.80; none qualified.
- `sog_no`: lowest k with cdf(k) ≥ 0.85.

It then computes residual = y − cp with game-clustered SE (`cm`) by `ch`, `ch5` terciles, `c9a` terciles and `ret`. The full body is the third Bash call of the session; key definitions:

```
def cm: (length) as $n | if $n == 0 then {n: 0} else (map(.r) | add / $n) as $m | (group_by(.gid) | map((map(.r - $m) | add) | . * .) | add | sqrt / $n) as $se | {n: $n, hit: ..., cp: ..., r: ($m * 1000 | round / 10), se: ($se * 1000 | round / 10)} end;
... ret: ([$t.np[] | select(. == $x.p)] | length > 0) ...
```

### N3 — NHL totals → `out_nhl_totals.json`

`cat nhl_tg531.jsonl CLA-068 games.jsonl CLA-073 nhl_espn_odds.jsonl | jq -n -c`. This dispatches on `ch5`, `hg` and `src == "espn"`, and maps team codes NJ→NJD, UTAH→UTA, LA→LAK, SJ→SJS, TB→TBL. Both teams need n ≥ 5. Combined churn buckets are 0–1, 2–3 and 4+. The DK total comparison covers only 29 games.

### F1 — NFL OL-continuity cells (`out_nfl_olc.json`) and SE (`out_nfl_olc_se.json`)

```
jq -s -c 'def mean: if length == 0 then null else add / length end; map(select(.kind == "p" and (.s < 2026 or .w <= 15) and .f.olc != null)) | [.[] | . as $r | range(0; (.ks | length) - 1) as $j | {mk: .mk, s: .s, olc: .f.olc, p0: .p0[$j], p1: .p1[$j], p2: .p2[$j], y: .y[$j], g: .g}] | map(select(.p1 >= 0.80 and .p1 <= 0.97)) | group_by(.mk) | map(. as $G | {mk: $G[0].mk, n: length, cells: ($G | group_by(if .olc <= 2 then 2 elif .olc == 3 then 3 elif .olc == 4 then 4 else 5 end) | map({olc: (if .[0].olc <= 2 then "le2" else (.[0].olc | tostring) end), n: length, games: (map(.g) | unique | length), hit: (map(.y) | mean * 1000 | round / 1000), p0: (map(.p0) | mean * 1000 | round / 1000), p1: (map(.p1) | mean * 1000 | round / 1000), r1: ((map(.y - .p1) | mean) * 1000 | round / 10), r0: ((map(.y - .p0) | mean) * 1000 | round / 10)}))})' R/CLA-081_scripts/preds.jsonl
```

The SE version restricts to `mk == "ry"`, keeps `fav`, and clusters by game `g`. It reports lo (olc ≤ 3) vs hi (olc = 5), by season, and split at `fav > 3`. The last rung (the per-player `sm` rung) is excluded via `range(0; (.ks|length) - 1)`.

### F2 — NFL team level → `out_nfl_team.json`

`cat gm.jsonl feat.jsonl | jq -n -c`. This builds `O[g|tm] = f.olc` from the feat rows and `G[g]` from the gm rows. The implied team total is `tot/2 + h*sp/2`, where `sp` is positive when home is favoured. Margin residual = team margin − h·sp. Regular season only, 2020 to 2026 week 15.

### F3 — NFL walk-forward Brier → `out_nfl_wf_brier.json`

For each class (lo/m4/hi), the shift is the mean (y − p1) on earlier seasons, applied to test seasons 2023–2026, with probabilities clipped to [0.005, 0.995]. The Brier difference uses game-clustered SE.

### C1 — NCAAF absent share → `out_ncaaf_abs.json`

`cat gx.jsonl att.jsonl | jq -n -c`. This dispatches on `hab` and `shd`. Absent share per team = mean(shp, shr, shc, shd), summed over both teams. Total residual = hs + as − t. Margin residual = (hs − as) + s, where `s` is the home spread (negative means home favoured).

### M1 — MLB bullpen state → `mlb_bp531.jsonl` (14,568 rows)

```
cat R/CLA-063_scripts/games_pp.jsonl R/CLA-525_scripts/mlb_sp_games.jsonl R/CLA-517_scripts/mlb_asof.jsonl | jq -n -c 'reduce inputs as $r ({G: {}, S: [], A: {}}; if ($r | has("hid")) then .G[($r.pk | tostring)] = $r elif ($r | has("fld")) then .S += [$r] elif ($r | has("bf_exp")) then .A[($r.gp | tostring) + "|" + ($r.pid | tostring)] = $r else . end) | . as $X | [$X.S[] | . as $s | $X.G[($s.pk | tostring)] as $g | select($g != null and $g.inn != null) | (if $s.fld == $g.hid then $g.inn else ($g.inn - (if $g.hs > $g.as then 0.6 else 0 end)) end) as $id | $X.A[($s.pk | tostring) + "|" + ($s.pid | tostring)] as $a | {y: $s.y, d: $s.d, dn: (($s.d + "T00:00:00Z" | fromdateiso8601) / 86400 | floor), t: $g.t, pk: $s.pk, pid: $s.pid, fld: $s.fld, pa: $s.pa, k: $s.k, pi: $s.pi, inn: $g.inn, bp: ([(4.25 * $id - $s.pa), 0] | max), bf_exp: ($a.bf_exp // null), k_s: ($a.k_s // null), n: ($a.n // null)}] | group_by(.fld) | map(sort_by(.t) | . as $a | [range(0; length) | . as $i | $a[$i] as $c | ($a[([0, $i - 6] | max):$i] | map(select(.dn >= $c.dn - 2))) as $h | $c + {F1: ($h | map(select(.dn == $c.dn - 1)) | map(.bp) | add // 0), F2: ($h | map(.bp) | add // 0), g2: ($h | length), gap: (if $i > 0 then ($c.dn - $a[$i - 1].dn) else null end)}]) | .[][]' > R/CLA-531_scripts/mlb_bp531.jsonl
```

Note: `group_by(.fld)` spans seasons, so the first start of a season has `gap` of several months and lands in `offday`. That affects about 30 rows per season.

### M2 — MLB mechanism (`out_mlb_mech.json`) and runs allowed (`out_mlb_runs.json`)

- **Mechanism:** BF residual `pa − bf_exp` by `g2` and F2 bands, date-clustered.
- **Runs allowed:** relative to the team-season leave-one-out mean, using `group_by([.fld, .y])`. A string concatenation of the numeric `fld` fails, which was the first attempt's error.

### M3 — MLB synthetic K floors (`out_mlb_kfloor.json`, `out_mlb_kfloor_cat.json`, `out_mlb_wf_brier.json`)

- **Bin:** `mb = floor(2 * bf_exp * k_s)`.
- **Baseline:** P(K ≥ r), r ∈ {2, 3, 4}, from seasons before the test season, with at least 100 rows per bin. Legs are kept where the baseline is 0.80–0.97.
- **Classes:** `offday` (gap ≥ 2), `prev_short` (F1 ≥ 20), `prev_mid` (F1 ≥ 10), `prev_deep` (F1 < 10).
- **Walk-forward Brier:** fit the class shifts on 2024 and score them on 2025.

### M4 — MLB vs the Kalshi mid, 2026 (`out_mlb_kalshi.json`, `out_mlb_kalshi_brier.json`)

```
cat R/CLA-525_scripts/mlb_sp_games.jsonl R/CLA-255_scripts/pg_2026.jsonl R/CLA-256_scripts/shadow_legs_twin_2026.jsonl | jq -n -c 'def dn: ((. + "T00:00:00Z") | fromdateiso8601 / 86400 | floor); def cs: ...; reduce inputs as $r ({M: {}, P: [], L: []}; if ($r | has("fld")) then (if $r.y == 2025 then .M[($r.pid | tostring)] = $r.fld else . end) elif ($r | has("game_pk") and has("pitches")) then .P += [$r] elif ($r | has("rung")) then .L += [$r] else . end) | . as $X | (reduce ($X.P[] | . as $p | $X.M[($p.pitcher | tostring)] as $tm | select($tm != null) | {k: (($tm | tostring) + "|" + ($p.game_date | dn | tostring)), pa: $p.pa}) as $q ({}; if (.[$q.k] // 0) < $q.pa then .[$q.k] = $q.pa else . end)) as $TD | [$X.L[] | select(.ask != null and .mid != null and .mid >= 0.80 and .mid <= 0.97) | ... F1: (38 - prev-day starter PA) ...]'
```

- **Team tag:** the pitcher's 2025 team. Traded pitchers are mis-tagged.
- **Prev-day starter:** the highest-PA mapped pitcher of that team on d−1.
- **Brier:** frozen shifts f1h +0.012, f1m −0.004, f1l −0.016, no-record −0.010, applied to the mid.

## Traps found

- An object value of the form `key: $x < "str"` fails to compile (`unexpected '<'`); wrap it in parentheses.
- `mlb_sp_games.fld` is numeric, so `.fld + ""` fails; group on `[.fld, .y]`.
- The NHL production points pmf never rates 1+ points at 80% or more, so there are no `pts_yes` legs at that floor.
- The NHL `c9` range is very narrow (terciles 0.603 / 0.616): deployment is structurally similar across teams.
- `games_pp.jsonl` and the starter extracts stop at 2025. There is no 2026 MLB schedule on disk, so 2026 team tags need the 2025 mapping (77% of legs got a previous-day record).
