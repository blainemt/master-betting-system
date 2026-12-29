# CLA-225 helper files: 8+ defender box rate prototype (NFL-09)

Read-only against repo data. Everything here was produced by single-line `jq` programs (plus `od` for the parquet bytes); `python3` and DuckDB were refused in the runner. No database was opened. Run from the repo root. `D` stands for `research/claude_architect/reports/CLA-225_scripts` and must be typed in full where shell variables are refused.

Report: `research/claude_architect/reports/cla-225_implementation_prototype_8_defender_box_rate.md`.

## Files

| File | Rows | Content |
|---|---:|---|
| `box8_rate.py` | — | Python port of P-A and P-B (stdlib only). **Never executed** |
| `test_box8_rate.py` | 19 tests | pytest file for the port. **Never executed**; expected values are the jq outputs below |
| `tests/fixture_runs.jsonl` | 319 | Synthetic charted runs, NGS rows, two target games, three candidates |
| `tests/expected_shadow_fixture.jsonl` | 6 | P-A output on the fixture (31 keys, 18 features) |
| `tests/expected_final_fixture.jsonl` | 6 | P-A then P-B with the production minimum of 8 defences (20 features, z null) |
| `tests/expected_final_min2.jsonl` | 6 | P-A then P-B with a minimum of 2 defences (z = ±1, defence flags) |
| `tests/fixture_mut_future.jsonl`, `tests/out_mut_future.jsonl` | 319 / 6 | Every run and NGS row from week 12 on corrupted; output identical to expected |
| `tests/fixture_mut_sameweek.jsonl`, `tests/out_mut_sameweek.jsonl` | 296 / 6 | Week-10 runs removed; week-10 rows identical, week-12 rows differ |
| `tests/fixture_nosource.jsonl` | 5 | Schedule and candidates only |
| `sched_upcoming.jsonl` | 26 | NFL games of 2026 weeks 16–17 not yet kicked off at 6:01 AM PT Dec 27 |
| `cand_upcoming.jsonl` | 58 | Running backs with 20+ carries over their team's last four games |
| `shadow_nfl09_upcoming.jsonl` | 98 | P-A output for those games (stage A, 18 features) |
| `shadow_nfl09_upcoming_final.jsonl` | 98 | **The feed**: P-A then P-B (20 features). Every row `NO_BOX_SOURCE` |
| `pq_pages.jsonl`, `tactical_box.jsonl`, `README_decode.md` | 103 / 8,134 | Byte-level decode of `nfl_tactical_features.parquet` (see `README_decode.md`) |
| `legs225.jsonl` | 19,785 | CLA-135 rushing legs 2023–2025 plus `d8`, `dbox`, `p8`, `ryoe`, `npr`, `spr` (null on 9,652 unmatched rows) |
| `legs225c.jsonl` | 10,133 | Matched legs plus week-centred `d8z`, `dboxz`, `p8z`, `bxz`, `wk_d8_mean` |
| `wf_real.jsonl` | 42 | Walk-forward on raw columns (kept as evidence of the level-break artefact) |
| `wf_robust.jsonl` | 72 | Raw columns, weeks 1+ and 5+, spread control and spread + yards-per-carry control (two-stage) |
| `wf_centred.jsonl` | 28 | **Main table**: week-centred columns, 7 classes × 4 features |
| `wf_pooled.jsonl` | 16 | Over-orientation pooled rungs, 4 rung groups × 2 features × 2 controls |

## Input contract for P-A

One JSONL stream, routed on `src`.

| `src` | Fields |
|---|---|
| `run` | `g` (nflverse game id), `t` (season × 100 + week), `off`, `def`, `pid` (GSIS id), `box` (FTN `n_defense_box` or null), `yds`, `down`, `togo`, `yl` (`yardline_100`), `sd` (score differential) |
| `ngs` | `pid`, `t`, `att`, `pct8` (NGS `percent_attempts_gte_eight_defenders`, 0–100). Week-0 rows are dropped |
| `sched` | `g`, `s`, `w`, `t`, `away`, `home`, `gameday`, `kickoff_utc`; optional `espn_event_id`, `spread_line` (positive = home favoured) |
| `cand` | `pid`, `nm`, `tm`, `pos` |

A designed run is play-by-play `rush_attempt = 1`, `qb_kneel = 0`, `qb_scramble = 0`, `two_point_attempt = 0`, rusher id present, left-joined to FTN on (`nflverse_game_id`, `nflverse_play_id`). `runs_from_nflverse()` in `box8_rate.py` is the adapter (unexecuted).

## P-A. Features and shadow rows

Parameters at the top of the program: `KP` 40, `KD` 30, `WP` 8, `WD` 6, `MINL` 200, `MU0` 0.20, `HI` 0.30, `LO` 0.12.

```
cat INPUT.jsonl | jq -c -n 'def lgt: (. / (1 - .)) | log; def sig: 1 / (1 + ((0 - .) | exp)); def r6: if . == null then null else ((. * 1000000 | round) / 1000000) end; def sm(f): (map(f) | add) // 0; def nk: ascii_downcase | gsub("[^a-z]"; ""); def clampmu: if . < 0.02 then 0.02 elif . > 0.6 then 0.6 else . end; def win($rows; $n): ($rows | group_by(.g) | sort_by(.[0].t) | .[(0 - $n):] | flatten); def stats($rows; $mu; $mun; $K): {runs: ($rows | length), ch: ($rows | sm(.ch)), b8: ($rows | sm(.b8)), chn: ($rows | sm(.ch * .neu)), b8n: ($rows | sm(.b8 * .neu)), y8: ($rows | sm(.yds * .b8)), y7: ($rows | sm(.yds * (.ch - .b8))), games: ($rows | map(.g) | unique | length)} | . + {rate: ((.b8 + $K * $mu) / (.ch + $K)), rate_n: ((.b8n + $K * $mun) / (.chn + $K)), raw: (if .ch > 0 then (.b8 / .ch) else null end), unch: (if .runs > 0 then (1 - .ch / .runs) else null end)}; 40 as $KP | 30 as $KD | 8 as $WP | 6 as $WD | 200 as $MINL | 0.20 as $MU0 | 0.30 as $HI | 0.12 as $LO | [inputs] as $in | ($in | map(select(.src == "run") | (if .box != null and .box >= 4 and .box <= 11 then 1 else 0 end) as $ch | . + {ch: $ch, b8: (if $ch == 1 and .box >= 8 then 1 else 0 end), neu: (if (.down == 1 or .down == 2) and .togo >= 5 and .yl > 10 and ((.sd | fabs) <= 8) then 1 else 0 end)})) as $runs | ($in | map(select(.src == "ngs" and (.t % 100) > 0 and .att != null and .pct8 != null))) as $ngs | ($in | map(select(.src == "sched")))[] as $gm | ($runs | map(select(.t < $gm.t))) as $pr | ($pr | sm(.ch)) as $lch | ($pr | sm(.ch * .neu)) as $lchn | (if $lch >= $MINL then (($pr | sm(.b8)) / $lch | clampmu) else $MU0 end) as $mu | (if $lchn >= $MINL then (($pr | sm(.b8 * .neu)) / $lchn | clampmu) else $mu end) as $mun | ($in | map(select(.src == "cand" and (.tm == $gm.away or .tm == $gm.home))))[] as $c | (if $c.tm == $gm.away then $gm.home else $gm.away end) as $opp | stats(win($pr | map(select(.pid == $c.pid)); $WP); $mu; $mun; $KP) as $P | stats(win($pr | map(select(.def == $opp)); $WD); $mu; $mun; $KD) as $D | stats(win($pr | map(select(.off == $c.tm)); $WD); $mu; $mun; $KD) as $O | ($ngs | map(select(.pid == $c.pid and .t < $gm.t)) | sort_by(.t) | .[(0 - $WP):]) as $ng | (($pr | length) > 0) as $has | (if $has then ((($P.rate | lgt) + ($D.rate | lgt) - ($mu | lgt)) | sig) else null end) as $bx | (if ($has | not) then "NO_BOX_SOURCE" elif $D.ch == 0 then "NO_DEF_HISTORY" elif $P.ch == 0 then "NO_PLAYER_HISTORY" elif ($P.ch < 20 or $D.ch < 60) then "THIN" else "OK" end) as $st | {schema_version: "cla225.nfl09.v1", feature_set: "nfl09_box8_rate", mode: "shadow", generated_at_utc: (now | floor | todateiso8601), sport: "NFL", game_id: $gm.g, season: $gm.s, week: $gm.w, gameday: $gm.gameday, kickoff_utc: $gm.kickoff_utc, espn_event_id: ($gm.espn_event_id // null), kalshi_teams: ($gm.away + $gm.home), team: $c.tm, opponent: $opp, home_away: (if $c.tm == $gm.home then "home" else "away" end), team_fav_pts: (if $gm.spread_line == null then null elif $c.tm == $gm.home then $gm.spread_line else (0 - $gm.spread_line) end), player_id: $c.pid, player_name: $c.nm, player_key: ($c.nm | nk), position: $c.pos, status: $st, box_tier: (if $has then "charted" else "none" end), asof_through_week_code: ($pr | map(.t) | max), features: {mu: (if $has then ($mu | r6) else null end), mu_neutral: (if $has then ($mun | r6) else null end), league_charted_asof: $lch, p_box8_rate_asof: (if $has then ($P.rate | r6) else null end), p_box8_raw_asof: ($P.raw | r6), p_box8_carries_asof: $P.ch, p_window_games: $P.games, p_uncharted_share: ($P.unch | r6), p_ypc_box8_delta_asof: (if $P.b8 >= 10 and ($P.ch - $P.b8) >= 20 then (($P.y8 / $P.b8) - ($P.y7 / ($P.ch - $P.b8)) | r6) else null end), p_ngs8_rate_asof: (if ($ng | sm(.att)) > 0 then (($ng | sm(.att * .pct8 / 100)) / ($ng | sm(.att)) | r6) else null end), p_ngs8_weeks: ($ng | length), d_box8_rate_asof: (if $has then ($D.rate | r6) else null end), d_box8_neutral_asof: (if $has then ($D.rate_n | r6) else null end), d_box8_charted_asof: $D.ch, d_window_games: $D.games, d_uncharted_share: ($D.unch | r6), o_box8_rate_asof: (if $has then ($O.rate | r6) else null end), box8_exp: ($bx | r6)}, flags: [(if $st == "OK" and $bx >= $HI then "BOX8_HIGH" else empty end), (if $st == "OK" and $bx <= $LO then "BOX8_LOW" else empty end), (if $st == "THIN" or $st == "NO_PLAYER_HISTORY" then "BOX8_THIN" else empty end), (if $has and ((($P.unch // 0) > 0.05) or (($D.unch // 0) > 0.05)) then "BOX8_CHART_GAP" else empty end)], applies_to: ["rb_rushing_yards", "rb_rushing_attempts", "rb_longest_rush"], promoted: false, action: "NONE", leg_adjust_pp: 0, max_stake_change_usd: 0, notes: "shadow only; never changes a leg, a rung or a stake"}' > STAGE_A.jsonl
```

Runs made: `INPUT` = `D/tests/fixture_runs.jsonl` → `D/tests/expected_shadow_fixture.jsonl`; the two mutated fixtures → `D/tests/out_mut_*.jsonl`; `cat D/sched_upcoming.jsonl D/cand_upcoming.jsonl` → `D/shadow_nfl09_upcoming.jsonl`.

"Strictly before" is `t < target t`, so a Thursday game never feeds a Sunday game of the same week. That is conservative (no team plays twice in a week) and costs at most one slate of league share.

## P-B. Week-centred defence rate and defence flags

`MINT` is 8 in production and 2 for `expected_final_min2.jsonl`.

```
jq -s -c '8 as $MINT | (0 - 0.45) as $ZLO | 0.35 as $ZHI | group_by([.season, .week])[] | (unique_by(.opponent) | map(select(.features.d_box8_rate_asof != null and .features.d_box8_charted_asof > 0) | .features.d_box8_rate_asof)) as $v | ($v | length) as $n | (if $n > 0 then ($v | add / $n) else null end) as $m | (if $n > 0 then ($v | map((. - $m) * (. - $m)) | add / $n | sqrt) else null end) as $sd | .[] | (if $n >= $MINT and $sd > 0 and .features.d_box8_rate_asof != null and .features.d_box8_charted_asof > 0 then ((.features.d_box8_rate_asof - $m) / $sd | . * 1000000 | round | . / 1000000) else null end) as $z | .features.d_box8_z_week = $z | .features.d_week_defences = $n | .flags += [(if $z != null and .features.d_box8_charted_asof >= 60 and $z <= $ZLO then "BOX8_DEF_LIGHT" else empty end), (if $z != null and .features.d_box8_charted_asof >= 60 and $z >= $ZHI then "BOX8_DEF_HEAVY" else empty end)]' STAGE_A.jsonl > FINAL.jsonl
```

The z uses only as-of rates of defences on the same slate, so it is known before kickoff. Feed only the candidates of one slate build at a time: a defence with no candidate opposite it is not in the mean.

## Tests (jq reference; all pass)

| Test | Check | Result |
|---|---|---|
| T01 | P-A on the fixture reproduces the six hand-checked rows (report §5.2) | pass |
| T02–T10, T14–T16 | Read off `expected_shadow_fixture.jsonl`: uncharted exclusion (64 charted of 88 runs), 8-game cap with 9 prior games, 6-game defence window, shrinkage 24/104 and 18/78, league share 0.20 at 180 charted and 0.15 at 220, `box8_exp` 0.264706, yards split −3 and null, neutral 12/54, no-history fallback, NGS week-0 drop, flags, 31 keys | pass |
| T11 | Corrupt all rows from week 12 on: six rows identical | pass |
| T12 | Remove week-10 runs: week-10 rows identical; week-12 rows differ (positive control) | pass |
| T13 | No run rows: 98 of 98 upcoming rows `NO_BOX_SOURCE`, rates null, no flags | pass |
| T18 | P-B with 2 defences and minimum 8: z null, no defence flag | pass |
| T19 | P-B with minimum 2: z = +1 / −1; `BOX8_DEF_LIGHT` on P2 (72 charted); no `BOX8_DEF_HEAVY` on P1 (48 charted) | pass |

Comparison programs (compare element by element; see the slice trap below):

```
jq -s -c 'map(del(.generated_at_utc) | tojson) | {t11_future_rows_ignored: ([range(0; 6) as $i | .[$i] == .[$i + 6]] | all), n: length}' D/tests/expected_shadow_fixture.jsonl D/tests/out_mut_future.jsonl
jq -s -c 'map(del(.generated_at_utc) | tojson) | {t12_week10_rows_unchanged: ([range(0; 3) as $i | .[$i] == .[$i + 6]] | all), week12_rows_differ_positive_control: ([range(3; 6) as $i | .[$i] != .[$i + 6]] | all)}' D/tests/expected_shadow_fixture.jsonl D/tests/out_mut_sameweek.jsonl
```

**jq slice trap.** In this jq build `.[3:6] == .[9:12]` returned `true` for two slices of the same slurped array whose elements differed. Never compare slices of one array; compare elements or `tojson` strings.

## Extracts

```
grep -E "^2026_1[67]_" data/raw/nfl_games.csv | jq -R -c 'split(",") | select(.[8] == "") | ((.[4] + "T" + .[6] + ":00Z" | fromdateiso8601) + 18000) as $k | select($k > now) | {src: "sched", g: .[0], s: (.[1] | tonumber), w: (.[3] | tonumber), t: ((.[1] | tonumber) * 100 + (.[3] | tonumber)), away: .[7], home: .[9], gameday: .[4], gametime_et: .[6], kickoff_utc: ($k | todateiso8601), espn_event_id: .[20], ftn_game_id: .[21], spread_line: (.[26] | tonumber), total_line: (.[29] | tonumber)}' > D/sched_upcoming.jsonl
```

The `+ 18000` is Eastern Standard Time; it is an hour wrong before November.

```
jq -s -c '(map(select(.s == 2026))) as $pg | ($pg | group_by(.tm) | map({key: .[0].tm, value: (map(.s * 100 + .w) | unique | .[-4:])}) | from_entries) as $tw | $pg | map(select(.pos == "RB" and (.car // 0) > 0)) | group_by(.pid)[] | (sort_by(.w) | .[-1]) as $l | ($tw[$l.tm] // []) as $ts | (map(select(.tm == $l.tm and ((.s * 100 + .w) as $t | ($ts | index($t)) != null)))) as $rows | (($rows | map(.car) | add) // 0) as $c4 | select($c4 >= 20) | {src: "cand", pid: $l.pid, nm: $l.nm, tm: $l.tm, pos: "RB", car4: $c4, ry4: (($rows | map(.ry) | add) // 0), games4: ($rows | length), team_last_t: ($ts | max)}' research/claude_architect/reports/CLA-066_scripts/pg.jsonl > D/cand_upcoming.jsonl
```

`CLA-066_scripts/pg.jsonl` holds 2026 only (4,399 rows through week 16) on Dec 27; no roster status is attached, so an injured back can appear.

## Week-centring of the decoded columns (`legs225c.jsonl`)

```
cat D/tactical_box.jsonl D/legs225.jsonl | jq -c -n 'def msd(f): (map(f) | add / length) as $m | {m: $m, sd: (map((f - $m) * (f - $m)) | add / length | sqrt), n: length}; [inputs] as $in | ($in | map(select(has("tot")))) as $tb | ($tb | unique_by(.g + "|" + .opp) | group_by(.s * 100 + .w) | map({key: (.[0].s * 100 + .[0].w | tostring), value: {d: msd(.d8), b: msd(.dbox)}}) | from_entries) as $DW | ($tb | map(select(.p8 != 20)) | unique_by(.g + "|" + .pid) | group_by(.s * 100 + .w) | map({key: (.[0].s * 100 + .[0].w | tostring), value: msd(.p8)}) | from_entries) as $PW | $in[] | select(has("c") and .d8 != null) | (.s * 100 + .w | tostring) as $k | $DW[$k] as $dw | $PW[$k] as $pw | (if $dw != null and $dw.d.sd > 0 and $dw.d.n >= 8 then ((.d8 - $dw.d.m) / $dw.d.sd) else null end) as $dz | (if $dw != null and $dw.b.sd > 0 and $dw.b.n >= 8 then ((.dbox - $dw.b.m) / $dw.b.sd) else null end) as $bz | (if .p8 != 20 and $pw != null and $pw.sd > 0 and $pw.n >= 8 then ((.p8 - $pw.m) / $pw.sd) else null end) as $pz | . + {d8z: $dz, dboxz: $bz, p8z: $pz, bxz: (if $dz != null and $pz != null then ($dz + $pz) else null end), wk_d8_mean: ($dw.d.m // null)}' > D/legs225c.jsonl
```

`d8z` = defence stacked rate minus that week's mean over the distinct defences in the parquet, over its standard deviation (week 1 is constant at 0.20, so it is null). `p8z` = the same for the NGS prior over players with an NGS history. `bxz = d8z + p8z`.

## W. Walk-forward harness (`wf_centred.jsonl`)

Per class and feature: rows `{s, wk, y, q, l = logit(clamp q), f = fav / 6, x}`. For each test season S in 2024, 2025: train on seasons before S; standardise x on the training fold; control = offset + intercept + spread slope; feature model adds a slope on x with ridge 1; thirds from the training fold; Brier difference clustered by season-week. All-sample slope: unpenalised three-parameter Newton with a season-week cluster sandwich. `fav` null is treated as 0.

```
jq -s -c 'def sig: 1 / (1 + ((0 - .) | exp)); def clamp: if . < 0.002 then 0.002 elif . > 0.998 then 0.998 else . end; def lgt: (. / (1 - .)) | log; def inv3($m): ($m[0][0] * ($m[1][1] * $m[2][2] - $m[1][2] * $m[2][1]) - $m[0][1] * ($m[1][0] * $m[2][2] - $m[1][2] * $m[2][0]) + $m[0][2] * ($m[1][0] * $m[2][1] - $m[1][1] * $m[2][0])) as $d | [[($m[1][1] * $m[2][2] - $m[1][2] * $m[2][1]), ($m[0][2] * $m[2][1] - $m[0][1] * $m[2][2]), ($m[0][1] * $m[1][2] - $m[0][2] * $m[1][1])], [($m[1][2] * $m[2][0] - $m[1][0] * $m[2][2]), ($m[0][0] * $m[2][2] - $m[0][2] * $m[2][0]), ($m[0][2] * $m[1][0] - $m[0][0] * $m[1][2])], [($m[1][0] * $m[2][1] - $m[1][1] * $m[2][0]), ($m[0][1] * $m[2][0] - $m[0][0] * $m[2][1]), ($m[0][0] * $m[1][1] - $m[0][1] * $m[1][0])]] | map(map(. / $d)); def pr($r; $b): (($r.l + $b[0] + $b[1] * $r.v[1] + $b[2] * $r.v[2]) | sig); def fit($rows; $lam): reduce range(0; 12) as $it ([0, 0, 0]; . as $b | ($rows | reduce .[] as $r ({g: [0, 0, 0], h: [[0, 0, 0], [0, 0, 0], [0, 0, 0]]}; pr($r; $b) as $q | ($r.y - $q) as $e | ($q * (1 - $q)) as $w | . as $st | {g: [range(0; 3) as $i | $st.g[$i] + $e * $r.v[$i]], h: [range(0; 3) as $i | [range(0; 3) as $j | $st.h[$i][$j] + $w * $r.v[$i] * $r.v[$j]]]})) as $S | inv3([range(0; 3) as $i | [range(0; 3) as $j | $S.h[$i][$j] + (if $i == $j then $lam[$i] else 0 end)]]) as $V | [range(0; 3) as $i | $b[$i] + ([range(0; 3) as $j | $V[$i][$j] * ($S.g[$j] - $lam[$j] * $b[$j])] | add)]); def r6: (. * 1000000 | round) / 1000000; [2024, 2025] as $SE | . as $all | (["FL75", ["F87", "F75"]], ["F87", ["F87"]], ["F75", ["F75"]], ["C90", ["C90"]], ["C97", ["C97"]], ["B100", ["B100"]], ["M50", ["M50"]]) as [$set, $cs] | ("d8z", "dboxz", "p8z", "bxz") as $f | ($all | map(select((.c as $c | $cs | index($c)) != null and .[$f] != null) | {s, wk: (.s * 100 + .w), y, q, l: (.q | clamp | lgt), f: ((.fav // 0) / 6), x: .[$f]})) as $R | [$SE[] as $S | ($R | map(select(.s < $S))) as $tr | ($R | map(select(.s == $S))) as $te | select(($tr | length) > 60 and ($te | length) > 0) | (($tr | map(.x) | add) / ($tr | length)) as $m | (($tr | map((.x - $m) * (.x - $m)) | add) / ($tr | length) | sqrt) as $sd | select($sd > 0) | ($tr | map(. + {v: [1, .f, ((.x - $m) / $sd)]})) as $trv | fit($trv | map(.v[2] = 0); [0, 0, 1000000000]) as $bc | fit($trv; [0, 0, 1]) as $bf | ($tr | map(.x) | sort) as $xs | $xs[(($xs | length) / 3 | floor)] as $lo | $xs[(($xs | length) * 2 / 3 | floor)] as $hi | $te[] | . + {v: [1, .f, ((.x - $m) / $sd)]} | . as $r | pr($r; [$bc[0], $bc[1], 0]) as $pc | pr($r; $bf) as $pf | {s, wk, y, q, j: (if .x < $lo then 0 elif .x < $hi then 1 else 2 end), pc: $pc, pf: $pf, bf: $bf[2], lo: $lo, hi: $hi, d: ((($pf - .y) * ($pf - .y)) - (($pc - .y) * ($pc - .y)))}] as $P | select(($P | length) > 0) | ($P | length) as $N | (($P | map(.d) | add) / $N) as $mm | ($P | group_by(.wk) | map({n: length, sd: (map(.d) | add)})) as $cl | ($cl | length) as $C | ((($C / ($C - 1)) * ($cl | map((.sd - .n * $mm) * (.sd - .n * $mm)) | add) | sqrt) / $N) as $se | (($R | map(.x) | add) / ($R | length)) as $m | (($R | map((.x - $m) * (.x - $m)) | add) / ($R | length) | sqrt) as $sd | ($R | map(. + {v: [1, .f, ((.x - $m) / $sd)]})) as $Rv | fit($Rv; [0, 0, 0]) as $b | ($Rv | reduce .[] as $r ({h: [[0, 0, 0], [0, 0, 0], [0, 0, 0]], cl: {}}; pr($r; $b) as $q | ($r.y - $q) as $e | ($q * (1 - $q)) as $w | ($r.wk | tostring) as $k | . as $st | {h: [range(0; 3) as $i | [range(0; 3) as $j | $st.h[$i][$j] + $w * $r.v[$i] * $r.v[$j]]], cl: ($st.cl | .[$k] = [range(0; 3) as $i | (($st.cl[$k] // [0, 0, 0])[$i]) + $e * $r.v[$i]])})) as $T | inv3($T.h) as $V | ($T.cl | to_entries | map(.value)) as $sc | ($sc | length) as $C2 | ([1, 2] | map(. as $row | (($C2 / ($C2 - 1)) * ($sc | map(($V[$row][0] * .[0] + $V[$row][1] * .[1] + $V[$row][2] * .[2]) | . * .) | add) | sqrt))) as $ses | {set: $set, f: $f, Nall: ($R | length), N: $N, weeks: $C, hit: (($P | map(.y) | add) / $N | r6), exp_raw: (($P | map(.q) | add) / $N | r6), br_raw: (($P | map((.q - .y) * (.q - .y)) | add) / $N | r6), br_ctrl: (($P | map((.pc - .y) * (.pc - .y)) | add) / $N | r6), br_feat: (($P | map((.pf - .y) * (.pf - .y)) | add) / $N | r6), dB: ($mm | r6), se: ($se | r6), z: (if $se > 0 then ($mm / $se | . * 100 | round | . / 100) else null end), b_fav: ($b[1] | r6), z_fav: ($b[1] / $ses[0] | . * 100 | round | . / 100), b_x: ($b[2] | r6), se_x: ($ses[1] | r6), z_x: ($b[2] / $ses[1] | . * 100 | round | . / 100), folds: [($P | group_by(.s)[] | [.[0].s, length, (.[0].bf | r6), ((map(.d) | add) / length | r6)])], terc: [range(0; 3) as $j | ($P | map(select(.j == $j))) as $t | select(($t | length) > 0) | [$j, ($t | length), (($t | map(.y) | add) / ($t | length) | r6), (($t | map(.q) | add) / ($t | length) | r6), (($t | map(.pc) | add) / ($t | length) | r6)]]}' D/legs225c.jsonl > D/wf_centred.jsonl
```

Output fields: `folds` = [season, n, fitted slope, Brier change]; `terc` = [third, n, hit, mean baseline, mean control].

Variants (same program, these edits only):

- **`wf_real.jsonl`** (raw columns): input `D/legs225.jsonl`; `$all` = `map(select(.d8 != null) | . + {p8x: (if .p8 != 20 then .p8 else null end), bxl: (if .p8 != 20 then ((.p8 / 100 | cl2 | lgt) + (.d8 | lgt)) else null end)})` with `def cl2: if . < 0.02 then 0.02 elif . > 0.8 then 0.8 else . end;`; features `("d8", "dbox", "p8", "p8x", "bxl", "ix")`.
- **`wf_pooled.jsonl`**: `$all` = `(map((.c | startswith("C")) as $no | . + {yo: (if $no then 1 - .y else .y end), qo: (if $no then 1 - .q else .q end)}) | unique_by(.g + "|" + .pid + "|" + (.k | tostring)))`; sets `(["POOL", 0, 999], ["PLOW", 0, 40], ["PMID", 50, 75], ["PHIGH", 100, 999]) as [$set, $k0, $k1]` selecting `.k >= $k0 and .k <= $k1`; `y: .yo, q: .qo`; a loop `("fav", "ypc") as $ctl` with `f: (if $ctl == "fav" then ((.fav // 0) / 6) else ((.d_ypc8 - 4.35) / 0.51) end)`; features `("d8z", "bxz")`.
- **`wf_robust.jsonl`**: raw columns, loops `(1, 5) as $wmin` and `("fav", "favypc") as $ctl`; two-stage fit (stage 1 = intercept + spread + standardised `d_ypc8`, the last switched off by a 1e9 ridge under `fav`; stage 2 = intercept + feature slope on the stage-1 linear predictor as offset). No all-sample slope.

Harness check before use: on `CLA-135_scripts/legs135.jsonl`, set FL75, feature `bi`, seasons 2023–2026, it returns Brier change −0.000426 (z −1.28) and slope z −3.02; the CLA-135 README golden values are −0.000427 (z −1.27) and z −3.02.

## Golden values

- Fixture: 319 rows; `expected_shadow_fixture.jsonl` P1 week 10: `p_box8_rate_asof` 0.230769, `d_box8_rate_asof` 0.230769, `d_box8_neutral_asof` 0.222222, `box8_exp` 0.264706, `p_ngs8_rate_asof` 0.25; P2 week 10: 0.117647, 0.117647, 0.090909, 0.06639; week 12 `mu` 0.15, P1 `box8_exp` 0.289718.
- Upcoming feed: 98 rows, 26 games, 58 players, 40 rows in week 16 and 58 in week 17, all `NO_BOX_SOURCE`, no duplicate (game, player).
- Decoded parquet: 8,134 rows, 561 games, 597 players; `d8` mean by season from week 5 on: 0.1805 / 0.1114 / 0.1027; NGS prior mean by season: 20.26 / 20.69 / 23.02; 82.6% of rows carry the 20.0 default.
- `legs225c.jsonl`: 10,133 rows; `d8z` on 10,099, `p8z` on 7,022, `bxz` on 6,988.
- `wf_centred.jsonl`: F87 × `d8z` N 403, hit 0.905707, Brier change +0.001488; M50 × `d8z` Brier change −0.001619 (z −2.96), slope −0.183743 (z −3.39).
- `wf_pooled.jsonl`: POOL × `d8z` × spread control: 7,380 rows, test 5,275, Brier change −0.000463 (z −2.43), slope −0.150032 (z −3.33); with the yards-per-carry control −0.000473 (z −2.25), slope z −3.23.

## Known gaps

- No 2026 box count is on disk, so the feed is empty of rates. Nothing here was run on raw FTN or NGS files.
- The decoded columns are the COS-061 builder's definitions, not this prototype's (report §3.2).
- No market price is in the rushing panel; the baseline is the CLA-081 model.
- The Python files have never run.
