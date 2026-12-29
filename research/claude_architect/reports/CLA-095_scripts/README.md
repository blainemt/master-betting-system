# CLA-095 scripts and extracts

Everything here was produced on 2026-12-26 with single-line `jq` programs (Python and DuckDB are refused in the
parallel runner). All inputs are files already in the repo. Nothing here touches a database or the network.

## Files

| File | Rows | What it is | Built from |
|---|---:|---|---|
| `um_leaderboard.jsonl` | 88 | Public Umpire Metrics career table: `name`, `key` (letters-only lower-case name), `yrs`, `g` plate games, `bum_grade`, `call_g`, `sell_g`, `close_pct`, `all_pct`, `blown_g`. **A snapshot through 2026-09-27: never a pre-game feature for any earlier game.** | `research/discovery/reddit_alpha/raw/um_leaderboard.md` |
| `ump_games_20250704.jsonl` | 15 | Plate umpire and the three base umpires per game, series game number, score | `research/mlb_specialist/samples/sched.json` |
| `takes_20250704.jsonl` | 2,267 | One row per taken pitch: `cs` (called strike), `d` signed edge distance in inches (positive = true strike), `edge` (`in`, `out`, `top`, `bot`, batter-relative), count, pitcher, batter, catcher | `CLA-070_scripts/sc_slim.jsonl` |
| `takes_scored_logo_20250704.jsonl` | 2,267 | Same rows plus `p` (league called-strike probability from a curve fitted on the other 14 games), `g` (league accuracy), `gc` (capped at 0.995), `ok` | `takes_20250704.jsonl` |
| `game_outcomes_20250704.jsonl` | 15 | Pitches, plate appearances, strikeouts, walks, starter ids and starter lines per game | `CLA-070_scripts/sc_slim.jsonl` |
| `join_20250704.jsonl` | 15 | The prototype join: game, plate umpire, public career numbers (`pub`), rebuilt single-game numbers (`loc`), outcomes (`out`), closing total, next-day plate umpire by the rotation rule | all of the above plus `CLA-086_scripts/mlb_feat.jsonl` |
| `cla095_ump_join_proto.py` | - | Python port for the multi-season build. **Never executed.** | - |

## Geometry used

```
dx   = |plate_x| - 0.70833                      feet outside the 17-inch plate (negative inside)
dy   = max(sz_bot - plate_z, plate_z - sz_top)  feet outside the vertical zone (negative inside)
dist = max(dx, dy)                         if dx <= 0 and dy <= 0
     = sqrt(max(dx,0)^2 + max(dy,0)^2)     otherwise            (rounded corners)
d    = 1.45 - 12 * dist                    inches; d > 0 means some part of the ball touches the zone
edge = horizontal if dx > dy (in if the pitch is on the batter's side of the plate, else out)
       vertical otherwise (top if plate_z - sz_top > sz_bot - plate_z, else bot)
```

Two proxies differ from the public method and matter: location is Statcast's front-of-plate value, not mid-plate,
and the vertical zone is Statcast `sz_top`/`sz_bot`, not 27.0%-53.5% of batter height. League-relative numbers
(CALL, SELL, called strikes above expected) are still valid because the curve is fitted on the same proxy.
Accuracy against the zone, extra and squeezed strike counts and BUM Raw are not comparable to the public site.

## Programs (run from the repo root; each is one line)

Leaderboard parse:

```
jq -R -c 'capture("^\\| (?<rk>[0-9]+) \\| \\[(?<name>[^\\]]+)\\]\\([^)]*\\) \\| (?<yrs>[0-9]+) \\| (?<g>[0-9]+) \\| (?<grade>[^ ]+) \\| (?<call>[-+0-9.]+) \\| (?<sell>[-+0-9.]+) \\| (?<close>[0-9.]+)% \\| (?<all>[0-9.]+)% \\| (?<blown>[0-9.]+) \\|") | {rk: (.rk|tonumber), name, key: (.name | ascii_downcase | gsub("[^a-z]"; "")), yrs: (.yrs|tonumber), g: (.g|tonumber), bum_grade: (.grade | capture("(?<n>[0-9]+)$") | .n | tonumber), call_g: (.call|tonumber), sell_g: (.sell|tonumber), close_pct: (.close|tonumber), all_pct: (.all|tonumber), blown_g: (.blown|tonumber)}' research/discovery/reddit_alpha/raw/um_leaderboard.md
```

Takes with signed edge distance:

```
jq -c 'select(.d == "ball" or .d == "blocked_ball" or .d == "called_strike") | select(.px != "" and .pz != "" and .szt != "" and .szb != "") | (.px|tonumber) as $x | (.pz|tonumber) as $z | (.szt|tonumber) as $t | (.szb|tonumber) as $b | ((if $x < 0 then 0 - $x else $x end) - 0.70833) as $dx | (if ($b - $z) > ($z - $t) then ($b - $z) else ($z - $t) end) as $dy | (if ($dx <= 0 and $dy <= 0) then (if $dx > $dy then $dx else $dy end) else (((if $dx > 0 then $dx*$dx else 0 end) + (if $dy > 0 then $dy*$dy else 0 end)) | sqrt) end) as $dist | {gp, ab: (.ab|tonumber), pn: (.pn|tonumber), pit, bat, c, st, pth, pt, b, s, inn, tb, cs: (if .d == "called_strike" then 1 else 0 end), d: (((1.45 - 12*$dist) * 1000 | round) / 1000), edge: (if $dx > $dy then (if (($x < 0) == (.st == "R")) then "in" else "out" end) else (if ($z - $t) > ($b - $z) then "top" else "bot" end) end)}' research/claude_architect/reports/CLA-070_scripts/sc_slim.jsonl
```

Logistic difficulty curve by edge (Newton, 30 steps), leave-one-game-out scoring:

```
jq -s -c 'def sg($x): 1 / (1 + ((0 - $x) | exp)); def fit($rows): reduce range(0; 30) as $i ([0, 1]; . as $th | ($rows | map(. as $r | sg($th[0] + $th[1] * $r.d) as $p | {g0: ($r.cs - $p), g1: (($r.cs - $p) * $r.d), w: ($p * (1 - $p)), d: $r.d}) | {g0: (map(.g0)|add), g1: (map(.g1)|add), h00: (map(.w)|add), h01: (map(.w * .d)|add), h11: (map(.w * .d * .d)|add)}) as $s | (($s.h00 * $s.h11) - ($s.h01 * $s.h01)) as $det | [$th[0] + (($s.h11 * $s.g0 - $s.h01 * $s.g1) / $det), $th[1] + (($s.h00 * $s.g1 - $s.h01 * $s.g0) / $det)]); . as $all | ($all | map(select(.d > -6 and .d < 6))) as $f | ($all | map(.gp) | unique) | map(. as $g | (["in", "out", "top", "bot"] | map(. as $e | {key: $e, value: fit($f | map(select(.edge == $e and .gp != $g)))}) | from_entries) as $th | ($all | map(select(.gp == $g)) | map(. as $r | sg($th[$r.edge][0] + $th[$r.edge][1] * $r.d) as $p | (if $r.d > 0 then $p else 1 - $p end) as $gg | (if $gg > 0.995 then 0.995 else $gg end) as $gc | $r + {p: $p, g: $gg, gc: $gc, ok: (if ($r.cs == 1) == ($r.d > 0) then 1 else 0 end)})) | .[]) | .[]' research/claude_architect/reports/CLA-095_scripts/takes_20250704.jsonl
```

Per-game metrics (inside the join program): `call = sum(ok - g)`; `sell = sum(cs - p)` over rows with `d <= 0 and g < 0.9`;
`csae = sum(cs - p)` over all takes; `bum_raw = 100 * (1 - sum over misses of -ln(1 - gc) / sum over all takes of (1 - gc) * -ln(1 - gc))`.

Totals sensitivity (density of the final total at the cap, 6,352 games with a clean close):

```
jq -s -c 'map(select(.tl != null and .tot != null)) as $g | ($g|length) as $n | [4.5, 5.5, 6.5, 7.5] | map(. as $k | ($g | map(select(.tot <= ((.tl + $k) | floor))) | length) as $h | ($g | map(select(.tot == ((.tl + $k) | floor))) | length) as $lo | ($g | map(select(.tot == (((.tl + $k) | floor) + 1))) | length) as $hi | {k: $k, n: $n, hit: ($h / $n), dens_per_run: (($lo + $hi) / 2 / $n)}) | .[]' research/claude_architect/reports/CLA-086_scripts/mlb_feat.jsonl
```

Strikeout-rung sensitivity: from `research/mlb_specialist/backtests/k_outs_results_raw_v2nolu.json`, `pmf(k) = base_rate(k) - base_rate(k+1)`
and the change in `P(K >= k)` for a 1% change in the strikeout rate is `k * pmf(k)` percentage points (Poisson-mixture identity).

## Traps found

- `jq` treats `null + number` as the number, so a mean over a column with one missing value divides by the wrong count
  (the Athletics game has no closing total in `mlb_feat.jsonl`; the correct mean close for the day is 123 / 14 = 8.79).
- The public leaderboard is a career snapshot taken after the sample date. Joining it to 2025-07-04 proves the key works; it is not a backtest.
- `research/freebuff_runs/fbq529_work/sc_agg/ug_*.parquet` has a `umpire` column that is empty (Savant never fills it) and no pitch
  locations. The plate umpire is in `fbq529_work/games_*.parquet` (`hp_ump_id`, `hp_ump`), which is zstd parquet and unreadable without Python.

## Second pass (same evening): verification programs and new extracts

New files:

| File | Rows | What it is | Built from |
|---|---:|---|---|
| `count_state_20250704.jsonl` | 13 | Per count `b-s`: plate appearances that passed through it (`n`), how many ended in a strikeout (`k`) or a walk (`bb`); last row `all` | `CLA-070_scripts/sc_slim.jsonl` |
| `take_counts_20250704.jsonl` | 12 | Per count: `takes`, `close` (league accuracy under 0.9), `ctb` (close true balls), `w` = sum of p(1 - p) | `takes_scored_logo_20250704.jsonl` |

Public table spread and CALL/SELL correlation (all 88 and the 72 with 100+ games):

```
jq -s -c 'def st($u): ($u|length) as $n | ($u|map(.call_g)|add/$n) as $mc | ($u|map(.sell_g)|add/$n) as $ms | ($u|map((.call_g - $mc)*(.call_g - $mc))|add/($n - 1)) as $vc | ($u|map((.sell_g - $ms)*(.sell_g - $ms))|add/($n - 1)) as $vs | ($u|map((.call_g - $mc)*(.sell_g - $ms))|add/($n - 1)) as $cv | {n:$n, sd_call:($vc|sqrt), sd_sell:($vs|sqrt), r:($cv/(($vc*$vs)|sqrt)), slope_sell_on_call:($cv/$vc)}; {all: st(.), g100: st(map(select(.g >= 100)))}' research/claude_architect/reports/CLA-095_scripts/um_leaderboard.jsonl
```

Join correlations, spreads and day means (recomputed from the saved join):

```
jq -s -c 'def mean: add/length; def cor($a;$b): ($a|mean) as $ma | ($b|mean) as $mb | ([range(0;($a|length))] | map(($a[.] - $ma)*($b[.] - $mb)) | add) as $sab | ($a|map((. - $ma)*(. - $ma))|add) as $saa | ($b|map((. - $mb)*(. - $mb))|add) as $sbb | $sab/(($saa*$sbb)|sqrt); def sd: mean as $m | (map((. - $m)*(. - $m))|add/(length - 1)|sqrt); {n: length, r_call: cor(map(.loc.call); map(.pub.call_g)), r_sell: cor(map(.loc.sell); map(.pub.sell_g)), r_bum: cor(map(.loc.bum_raw); map(.pub.bum_grade)), sd_call: (map(.loc.call)|sd), sd_sell: (map(.loc.sell)|sd), sd_csae: (map(.loc.csae)|sd), k: (map(.out.k)|mean), bb: (map(.out.bb)|mean), pa: (map(.out.pa)|mean), runs: (map(.runs)|mean)}' research/claude_architect/reports/CLA-095_scripts/join_20250704.jsonl
```

Binomial noise per game (CALL, SELL, CSAE) from the scored takes:

```
jq -s -c 'group_by(.gp) | map({n: length, vcall: (map(.g * (1 - .g))|add), vsell: (map(select(.d <= 0 and .g < 0.9) | .p * (1 - .p))|add), vcsae: (map(.p * (1 - .p))|add)}) | {games: length, takes: (map(.n)|add), noise_sd_call: ((map(.vcall)|add/length)|sqrt), noise_sd_sell: ((map(.vsell)|add/length)|sqrt), noise_sd_csae: ((map(.vcsae)|add/length)|sqrt)}' research/claude_architect/reports/CLA-095_scripts/takes_scored_logo_20250704.jsonl
```

Called strikes above expected by count class (report section 4.5, first table):

```
jq -s -c 'map(. + {cl: (if (.s|tonumber) == 2 then "two_strike" elif (.b|tonumber) == 3 then "three_ball" elif ((.b|tonumber) == 0 and (.s|tonumber) == 0) then "first_pitch" else "other" end)}) | group_by(.cl) | map({cl: .[0].cl, n: length, cs: (map(.cs)|add), exp: (map(.p)|add), resid: (map(.cs - .p)|add), sd: ((map(.p * (1 - .p))|add)|sqrt), close: (map(select(.g < 0.9))|length), close_resid: (map(select(.g < 0.9) | .cs - .p)|add), close_sd: ((map(select(.g < 0.9) | .p * (1 - .p))|add)|sqrt)}) | map(. + {z: (.resid / .sd), close_z: (.close_resid / .close_sd), per100close: (100 * .close_resid / .close)}) | .[]' research/claude_architect/reports/CLA-095_scripts/takes_scored_logo_20250704.jsonl
```

Takes by count (writes `take_counts_20250704.jsonl`):

```
jq -s -c 'group_by((.b|tostring) + "-" + (.s|tostring)) | map({c: ((.[0].b|tostring) + "-" + (.[0].s|tostring)), takes: length, close: (map(select(.g < 0.9))|length), ctb: (map(select(.g < 0.9 and .d <= 0))|length), w: (map(.p * (1 - .p))|add)}) | .[]' research/claude_architect/reports/CLA-095_scripts/takes_scored_logo_20250704.jsonl
```

Strikeouts and walks by count passed through (writes `count_state_20250704.jsonl`):

```
jq -s -c 'group_by([.gp, .ab]) | map({cts: (map(.b + "-" + .s) | unique), k: (if any(.[]; .ev == "strikeout" or .ev == "strikeout_double_play") then 1 else 0 end), bb: (if any(.[]; .ev == "walk") then 1 else 0 end)}) | . as $pa | [range(0;4)] as $bs | [range(0;3)] as $ss | [ $bs[] as $b | $ss[] as $s | (($b|tostring) + "-" + ($s|tostring)) as $c | ($pa | map(select(any(.cts[]; . == $c)))) as $m | {c: $c, n: ($m|length), k: ($m|map(.k)|add), bb: ($m|map(.bb)|add)} ] | .[], {c: "all", n: ($pa|length), k: ($pa|map(.k)|add), bb: ($pa|map(.bb)|add)}' research/claude_architect/reports/CLA-070_scripts/sc_slim.jsonl
```

Strikeouts and walks per flipped call, with leverage shares and noise (section 4.5, second and third tables; section 5.2 count rows):

```
cat research/claude_architect/reports/CLA-095_scripts/count_state_20250704.jsonl research/claude_architect/reports/CLA-095_scripts/take_counts_20250704.jsonl | jq -s -c '(map(select(.n != null and .c != "all")) | reduce .[] as $r ({}; .[$r.c] = $r)) as $st | (map(select(.takes != null))) as $tk | def pk($b; $s): if $s >= 3 then 1 elif $b >= 4 then 0 else ($st[(($b|tostring) + "-" + ($s|tostring))] | (.k / .n)) end; def pbb($b; $s): if $b >= 4 then 1 elif $s >= 3 then 0 else ($st[(($b|tostring) + "-" + ($s|tostring))] | (.bb / .n)) end; ($tk | map((.c | split("-") | map(tonumber)) as $bs | . + {dk: (pk($bs[0]; $bs[1] + 1) - pk($bs[0] + 1; $bs[1])), dbb: (pbb($bs[0]; $bs[1] + 1) - pbb($bs[0] + 1; $bs[1]))})) as $t | {dk_close: (($t | map(.close * .dk) | add) / ($t | map(.close) | add)), dbb_close: (($t | map(.close * .dbb) | add) / ($t | map(.close) | add)), dk_ctb: (($t | map(.ctb * .dk) | add) / ($t | map(.ctb) | add)), dbb_ctb: (($t | map(.ctb * .dbb) | add) / ($t | map(.ctb) | add)), dk_w: (($t | map(.w * .dk) | add) / ($t | map(.w) | add)), dbb_w: (($t | map(.w * .dbb) | add) / ($t | map(.w) | add)), noise_var_cs_per_game: (($t | map(.w) | add) / 15), noise_var_klev_per_game: (($t | map(.w * .dk * .dk) | add) / 15), share2s_close: (($t | map(select(.c | endswith("-2")) | .close) | add) / ($t | map(.close) | add)), share2s_klev: (($t | map(select(.c | endswith("-2")) | .close * .dk) | add) / ($t | map(.close * .dk) | add)), share3b_bblev: (($t | map(select(.c | startswith("3-")) | .close * .dbb) | add) / ($t | map(.close * .dbb) | add)), w2s_per_game: (($t | map(select(.c | endswith("-2")) | .w) | add) / 15)}'
```

FBQ-833 wide-umpire cell, placebo, thresholds and rung table (sections 6.4 and 6.5):

```
jq -c '.k_market | {th: .feature_thresholds_prior_2023_2025.ump_zone_expansion_index, high_alt: (.rung_families.high_alt | {n, player_games, games, hit_rate, mean_mid, mean_ask, brier_mid}), wide: (.candidate_cells.wide_ump_high_rung | {n, player_games, games, hit_rate, mean_mid, mean_ask, brier_mid, roi_post_fee}), narrow: (.placebo.wide_ump_high_rung | {n, player_games, games, hit_rate, mean_mid, mean_ask, brier_mid}), by_k: (.by_k_line | to_entries | map({k: (.key|tonumber), n: .value.n, hit: .value.hit_rate, mid: .value.mean_mid, ask: .value.mean_ask, b_mid: .value.brier_mid, b_base: .value.brier_p_yes_K_BASE}) | sort_by(.k))}' research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json
jq -c '[.k_sweep[] | select(.fold == "F3") | {c: .candidate, g: .gain_brier}]' research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json
```

FBQ-529 season table (section 6.5):

```
jq -c '.historical_season_wf | .[] | {test, n_test, actual_mean_k, base_brier: .NB2_BASE.brier_pooled, mech_brier: .NB2_MECH.brier_pooled, prior_brier: .NB2_BASE.brier_league_prior, hit2: .NB2_BASE.hit_by_k["2"].hit, hit3: .NB2_BASE.hit_by_k["3"].hit, hit8: .NB2_BASE.hit_by_k["8"].hit, hit9: .NB2_BASE.hit_by_k["9"].hit, base_p2: .NB2_BASE.hit_by_k["2"].pred_mean, mech_p2: .NB2_MECH.hit_by_k["2"].pred_mean}' research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.json
```

Tail-total walk-forward classes (section 6.4 check; `p1` is the column the report calls "mean predicted"):

```
grep -h -E "\"c\":\"R0[5-9]\"" research/claude_architect/reports/CLA-086_scripts/mlb_wf_legs.jsonl | jq -s -c 'group_by(.c) | map({c: .[0].c, n: length, hit: (map(.y)|add/length), p1: (map(.p1)|add/length), b1: (map((.p1 - .y)*(.p1 - .y))|add/length)}) | .[]'
```

Traps found in the second pass:

- FBQ-833's candidate sweep (`k_sweep`) reports the Brier gain of "base model plus one candidate" over the training-season base rate, so every
  candidate passes with nearly the same gain. Do not read a `pass_fold: true` there as support for the candidate.
- FBQ-833's `ump_zone_expansion_index` is not centred: its 2023-2025 mean is -0.016 and 74% of 2026 high-rung legs sit above the prior 60th
  percentile. A "wide umpire" cell built on those cut-offs holds most of the season.
- The Kalshi rung table in FBQ-833 covers only pitchers quoted at that rung, so its hit rates differ from all-starts rates (2+ is 89.1% there, 90.7% over all 2026 starts).
- A two-strike check in jq must come before the three-ball check, or 3-2 counts land in the three-ball class.
