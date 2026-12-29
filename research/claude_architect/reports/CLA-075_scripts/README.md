# CLA-075 helper files

Everything in the CLA-075 report was computed with inline single-line `jq`. Python and DuckDB were refused in this runner. No database or parquet file was read. The runner also refuses `jq -f`, so each program below must be pasted inline (single line, no apostrophes).

## Files

| File | Rows | Built from |
|---|---:|---|
| `nhl_goals.jsonl` | 600 | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` |
| `nba_ls_2026_27.jsonl` | 344 | `data/raw/nba_v2/summary/*.json` |
| `states_dec09_14.jsonl` | NBA and NHL rows | `research/live_game/capture/2026-12-09..14.jsonl` |
| `batches_slim.jsonl` | 1,391 | `research/live_game/capture/joined_ladder/batches_2026-12-*.jsonl` |
| `kq_join.jsonl` | 21,921 | `states_dec09_14.jsonl` + `batches_slim.jsonl` |
| `kq_model.jsonl` | 24,687 | `kq_join.jsonl` |

## Field notes

- `nhl_goals.jsonl`: `fin` final total including the shootout goal; `hs`, `as` final scores; `so`, `ot` flags; `pulls` earliest third-period second with a goalie digit of 0 in `situationCode` (includes delayed penalties); `goals[]` with `t` elapsed seconds, `s` side, `en` scored into an empty net, `x6` scored by the side whose own net was empty. `situationCode` digits are away goalie, away skaters, home skaters, home goalie.
- `kq_join.jsonl`: one row per ladder rung per in-game snapshot. `sel` is `T` (total), `H` or `A` (spread on home or away side, from the rung ticker suffix against the event matchup string). `yes` is the graded YES outcome from the final score. `lag` is seconds between the state row and the snapshot (state first, at most 120). `age` and `mm` are the state row's last-play age and score-mismatch flag.
- `kq_model.jsonl`: both sides of each row, with `p` the v0 model probability that the side wins. Restricted to NHL totals in periods 2–3 and NBA spreads and totals in quarters 2–4, regulation time remaining above zero.

## Programs

### 1. NHL goal timelines

```
cat <pbp>/*.json | jq -c '.homeTeam.id as $hid | {id: .id, d: .gameDate, fin: ((.homeTeam.score // 0) + (.awayTeam.score // 0)), hs: .homeTeam.score, as: .awayTeam.score, so: ([.plays[] | select(.periodDescriptor.periodType == "SO")] | length > 0), ot: ([.plays[] | select(.periodDescriptor.periodType == "OT")] | length > 0), pulls: [.plays[] | select(.periodDescriptor.periodType == "REG" and .periodDescriptor.number == 3 and (.situationCode // "1551") as $c | ($c[0:1] == "0" or $c[3:4] == "0")) | (.timeInPeriod | split(":") | (.[0]|tonumber) * 60 + (.[1]|tonumber))] | (if length > 0 then min else null end), goals: [.plays[] | select(.typeDescKey == "goal" and .periodDescriptor.periodType != "SO") | (.situationCode // "1551") as $c | (if .details.eventOwnerTeamId == $hid then "h" else "a" end) as $s | {t: (((.periodDescriptor.number - 1) * 1200) + (.timeInPeriod | split(":") | (.[0]|tonumber) * 60 + (.[1]|tonumber))), s: $s, en: (if $s == "h" then $c[0:1] == "0" else $c[3:4] == "0" end), x6: (if $s == "h" then $c[3:4] == "0" else $c[0:1] == "0" end)}]}'
```

Check: `fin == (goals | length) + (1 if so)` on 600 of 600 games.

### 2. Slim states and batches

```
cat capture/2026-12-09.jsonl ... capture/2026-12-14.jsonl | jq -c -R 'fromjson? | select(.league == "nba" or .league == "nhl") | {src: "s", e: .event_id, l: .league, t: (.fetched_at[0:19] + "Z" | fromdateiso8601), st: .status, per: .period, sr: .sec_remaining, hs: .home_score, as: .away_score, fin: .is_final, ha: .home_abbr, aa: .away_abbr, age: .last_play_age_s, mm: .score_mismatch_sb_vs_pbp}'

cat joined_ladder/batches_2026-12-*.jsonl | jq -c '{src: "b", e: .event_id, l: .league, m: .market, ke: .kalshi_event, t: (.batch_ts[0:19] + "Z" | fromdateiso8601), rungs: [.rungs[] | {tk: .ticker, k: .floor_strike, ya: .yes_ask, yb: .yes_bid, na: .no_ask, nb: .no_bid}]}'
```

`fromjson?` skips the few truncated capture lines.

### 3. Join and grade

```
cat states_dec09_14.jsonl batches_slim.jsonl | jq -s -c '(map(select(.src == "s")) | group_by(.e) | reduce .[] as $g ({}; .[$g[0].e] = ($g | sort_by(.t)))) as $S | ($S | map_values(map(select(.fin == true)) | last)) as $F | .[] | select(.src == "b") | . as $b | ($S[$b.e] // []) as $ss | $F[$b.e] as $f | select($f != null) | ($ss | map(select(.t <= $b.t and .t >= ($b.t - 120) and .st == "in")) | last) as $s | select($s != null) | ($b.ke | split("-") | last | .[7:]) as $mu | $b.rungs[] | . as $r | ($r.tk | split("-") | last | gsub("[0-9]"; "")) as $code | (if $b.m == "TOTAL" then (($f.hs + $f.as) > $r.k) elif ($mu | endswith($code)) then (($f.hs - $f.as) > $r.k) elif ($mu | startswith($code)) then (($f.as - $f.hs) > $r.k) else null end) as $yes | (if $b.m == "TOTAL" then "T" elif ($mu | endswith($code)) then "H" elif ($mu | startswith($code)) then "A" else "?" end) as $sel | {e: $b.e, l: $b.l, m: $b.m, t: $b.t, tk: $r.tk, k: $r.k, sel: $sel, ya: $r.ya, na: $r.na, yb: $r.yb, nb: $r.nb, per: $s.per, sr: $s.sr, hs: $s.hs, as: $s.as, fh: $f.hs, fa: $f.as, lag: ($b.t - $s.t), age: $s.age, mm: $s.mm, yes: $yes}'
```

No rung had an unmatched team code (`sel == "?"` on 0 rows).

### 4. v0 state model

```
jq -c 'def erf($x): ($x | if . < 0 then 0 - . else . end) as $a | (1 / (1 + 0.3275911 * $a)) as $t | (1 - ((((1.061405429 * $t - 1.453152027) * $t + 1.421413741) * $t - 0.284496736) * $t + 0.254829592) * $t * ((0 - $a * $a) | exp)) as $y | if $x < 0 then 0 - $y else $y end; def Phi($z): 0.5 * (1 + erf($z / 1.4142135623730951)); def poisge($mu; $k): if $k <= 0 then 1 else (reduce range(0; $k) as $i ({s: 0, term: ((0 - $mu) | exp)}; .s += .term | .term = (.term * $mu / ($i + 1))) | 1 - .s) end; def interp($m; $ys): [0, 2, 5, 10, 20] as $xs | if $m >= 20 then $ys[4] else (first(range(0; 4) | select($m < $xs[. + 1]))) as $i | $ys[$i] + ($ys[$i + 1] - $ys[$i]) * ($m - $xs[$i]) / ($xs[$i + 1] - $xs[$i]) end; def nhlmu($m; $lead): if $m > 20 then 2.35 + 0.1055 * ($m - 20) else interp($m; (if $lead == 0 then [1.0, 1.07, 1.25, 1.45, 2.37] elif $lead == 1 then [0, 0.82, 1.07, 1.52, 2.27] elif $lead == 2 then [0, 0.70, 1.14, 1.47, 2.49] else [0, 0.19, 0.72, 1.32, 2.24] end)) end; select(.yes != null and .per >= 2 and .sr != null and .sr > 0 and ((.l == "nhl" and .per <= 3 and .m == "TOTAL") or (.l == "nba" and .per <= 4))) | (.sr / 60) as $m | (.hs + .as) as $T | (if .l == "nhl" then ((.hs - .as) | if . < 0 then 0 - . else . end | if . > 3 then 3 else . end) as $lead | ((.k | floor) + 1 - $T) as $need | nhlmu($m; $lead) as $mu | (if $lead == 0 and $m <= 20 then poisge($mu - 1; $need - 1) else poisge($mu; $need) end) elif .m == "TOTAL" then ($m * (0.7 * 4.70 + 0.3 * $T / (48 - $m))) as $mu | (9.3 * (($m / 12) | sqrt)) as $sg | ((.hs - .as) | if . < 0 then 0 - . else . end) as $L | (if $m >= 12 then 0.044 elif $L <= 5 then 0.08 elif $L <= 10 then 0.056 elif $L <= 15 then 0.032 elif $L <= 20 then 0.012 else 0.002 end) as $pot | ((1 - $pot) * (1 - Phi((.k - $T - $mu) / $sg)) + $pot * (1 - Phi((.k - $T - $mu - 22) / $sg))) else (if .sel == "H" then .hs - .as else .as - .hs end) as $d | ((if $d > 0 then 0 - 0.7 elif $d < 0 then 0.7 else 0 end) * $m / 12) as $dr | (8.26 * (($m / 12) | sqrt)) as $sg | (1 - Phi((.k - $d - $dr) / $sg)) end) as $py | . as $r | ({sd: "yes", ask: $r.ya, bid: $r.yb, hit: $r.yes, p: $py}, {sd: "no", ask: $r.na, bid: $r.nb, hit: ($r.yes | not), p: (1 - $py)}) | select(.ask != null and .ask > 0 and .ask < 1) | . + {e: $r.e, l: $r.l, m: $r.m, tk: $r.tk, t: $r.t, per: $r.per, sr: $r.sr, k: $r.k, hs: $r.hs, as: $r.as, sel: $r.sel, age: $r.age, mm: $r.mm, lag: $r.lag} | .p = (.p * 10000 | round / 10000)' kq_join.jsonl
```

The NHL means are the fit on games dated before 2026-11-15. The NBA constants come from the 2025-26 quarter scores. Nothing was tuned after scoring.

## Aggregation passes (described)

- **Ask calibration (report §2.1):** from `kq_join.jsonl`, both sides of every row with `per >= 2`, ask from 0.80 to 0.99, bucketed at 0.895, 0.915, 0.955 and 0.985; "first" is `group_by(.tk + .sd) | map(min_by(.t))` inside the bucket.
- **Replay (§2.2):** from `kq_model.jsonl`, band `ask >= 0.925 and ask <= 0.98`, split by `p >= 0.97`, `p >= 0.985` and `p < 0.93`, grouped by league and market; same first-observation rule; games and games-with-a-miss counted on `e`.
- **NHL tables (§2.3):** for checkpoints 1200, 2400, 3000, 3300 and 3480 elapsed seconds, goals so far `G`, lead (capped at 3) and `R = fin - G`; margin tables use `hs - as` against the checkpoint margin.
- **Poisson check:** means by (checkpoint, lead) on games before 2026-11-15, exceedance sums on the rest.
- **NBA tables (§2.4):** from `reports/CLA-033_scripts/ls_2025_26.jsonl` and `nba_ls_2026_27.jsonl`; margin after three quarters, final margin and points after the third quarter including overtime periods.
- **Empty-net rate:** goals with `en` or `x6` (331) over `sum(T.en_h + T.en_a)` seconds (36,551) from `reports/CLA-068_scripts/games.jsonl`.
- **ESPN win probability:** all capture days, rows with `espn_wp_home`, period 2 to 4, graded on the final-row margin.
- **Feed age (§2.8):** percentiles of `last_play_age_s` and counts of `score_mismatch_sb_vs_pbp` over in-game rows.
- **Decided totals (§2.7):** `kq_join.jsonl` total rows where `hs + as > k`.
