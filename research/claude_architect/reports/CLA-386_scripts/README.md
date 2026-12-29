# CLA-386 scripts and programs

Written 2026-12-27, about 20:52 to 21:20 PST, by Claude Architect Worker 2. Research only.

`python3` was refused in this session (`python3 -c "print(1)"` needs approval), so **every number in the report comes from the inline `jq` programs below**. `cla386_leg_rules.py` is a port of the rules. It has **not been executed**; the `selftest()` check values in it are taken from the jq outputs below.

No database was opened. Inputs are earlier CLA extracts (all jq-readable JSONL):

| File | Rows | Use |
|---|---:|---|
| `../CLA-113_scripts/games_nfl.jsonl` | 3,256 games, 2015 to Dec 25, 2026 | NFL closing total `tc`, final `ft` |
| `../CLA-113_scripts/games_mlb.jsonl` | 10,453 games, 2021 to 2025 | MLB effective closing total `tc`, final `ft` |
| `../CLA-113_scripts/games_nba.jsonl` | 344 games, Oct 20 to Dec 25, 2026 | NBA envelope audit |
| `../CLA-288_scripts/placed_game_line_legs.jsonl` | 873 placed total/spread legs, Dec 1 to 25 | real-leg check |
| `../CLA-288_scripts/ladder_shadow_rows.jsonl` | 294 tight rungs at 85c+, Dec 26 18:25 UTC snapshot | worked examples (prices only; no results opened) |
| `../CLA-182_scripts/panel.jsonl` | 31,103 tracker legs, Dec 3 to 25 | EXT-003 side and band check |

## P1. NFL residual grid and walk-forward minimum distance (season folds 2018 to 2026)

```
jq -s -c '[.[] | select(.tc != null and .ft != null) | . + {s: (.g[0:4]|tonumber), r: (.ft - .tc)}] as $G | [range(8;26) | . + 0.25] as $D | {n: ($G|length), grid: [$D[] as $d | {d: $d, ceil: (([$G[] | select(.r < $d)] | length) / ($G|length) * 1000 | round / 10), floor: (([$G[] | select(.r > (0 - $d))] | length) / ($G|length) * 1000 | round / 10)}], wf: [range(2018;2027) as $s | ([$G[] | select(.s < $s)]) as $T | ([$G[] | select(.s == $s)]) as $V | {s: $s, nv: ($V|length), d90c: ([$D[] as $d | select(([$T[] | select(.r < $d)]|length)/($T|length) >= 0.90) | $d] | min), d95c: ([$D[] as $d | select(([$T[] | select(.r < $d)]|length)/($T|length) >= 0.95) | $d] | min), d90f: ([$D[] as $d | select(([$T[] | select(.r > (0 - $d))]|length)/($T|length) >= 0.90) | $d] | min)} | . as $o | . + {hit90c: (([$V[] | select(.r < $o.d90c)]|length)/($V|length)*1000|round/10), hit95c: (([$V[] | select(.r < $o.d95c)]|length)/($V|length)*1000|round/10), hit90f: (([$V[] | select(.r > (0 - $o.d90f))]|length)/($V|length)*1000|round/10)}]}' research/claude_architect/reports/CLA-113_scripts/games_nfl.jsonl
```

Check values: n 3256; ceiling hit at d 12.25 = 81.6, 17.25 = 89.6, 18.25 = 90.8, 24.25 = 95.4; floor at 16.25 = 91.0. Walk-forward d90c = 17.25 (2018 to 2020) then 18.25 (2021 to 2026).

## P2. Walk-forward distance rule with Brier (NFL and MLB; same program, change the file)

The training hit rate at the chosen distance is the prediction.

```
jq -s -c '[.[] | select(.tc != null and .ft != null) | . + {s: (if .sp == "nfl" then (.g[0:4]|tonumber) else (.d[0:4]|tonumber) end), r: (.ft - .tc)}] as $G | ($G[0].sp) as $sp | (if $sp == "nfl" then [range(8;30) | . + 0.25] else [range(2;12) | (. + 0.25), (. + 0.75)] end) as $D | (if $sp == "nfl" then [range(2018;2027)] else [range(2022;2026)] end) as $S | [ ("ceil","floor") as $cls | (0.90, 0.95) as $tg | [ $S[] as $s | ([$G[] | select(.s < $s)]) as $T | ([$G[] | select(.s == $s)]) as $V | ([$D[] as $d | {d: $d, p: ((if $cls == "ceil" then ([$T[] | select(.r < $d)]|length) else ([$T[] | select(.r > (0 - $d))]|length) end) / ($T|length))} | select(.p >= $tg)] | min_by(.d)) as $ch | $V[] | {p: $ch.p, dist: $ch.d, y: (if $cls == "ceil" then (if .r < $ch.d then 1 else 0 end) else (if .r > (0 - $ch.d) then 1 else 0 end) end), d: .d} ] | {cls: $cls, target: $tg, n: length, dates: ([.[].d]|unique|length), dists: ([.[].dist]|unique), mean_p: ([.[].p]|add/length*1000|round/10), hit: ([.[].y]|add/length*1000|round/10), brier: ([.[] | (.p - .y)*(.p - .y)]|add/length*10000|round/10000)} ] | {sport: $sp, rows: .}' research/claude_architect/reports/CLA-113_scripts/games_nfl.jsonl
```

Check values, NFL: ceiling 90 → n 2455, 535 dates, distances [17.25, 18.25], mean p 90.6, hit 90.3, Brier 0.0879; ceiling 95 → [23.25, 24.25], 95.4 / 94.9 / 0.0480; floor 90 → [16.25, 17.25], 90.9 / 92.1 / 0.0726; floor 95 → [20.25 to 22.25], 95.4 / 96.2 / 0.0369.
MLB (`games_mlb.jsonl`): ceiling 90 → n 8665, 685 dates, [6.25, 6.75], 91.1 / 91.1 / 0.0806; ceiling 95 → [8.75], 95.5 / 95.6 / 0.0416; floor 90 → [4.75, 5.25], 91.4 / 91.5 / 0.0775; floor 95 → [5.75, 6.25], 95.6 / 95.4 / 0.0435.

## P3. Live NFL booster envelope (line at least 58.5 and margin at least 12) against history

```
jq -s -c '[.[] | select(.tc != null and .ft != null) | . + {s: (.g[0:4]|tonumber)} | . + {L: ([58.5, ((.tc + 12 - 0.5) | ceil) + 0.5] | max)} | . + {dd: (.L - .tc), hit: (if .ft < .L then 1 else 0 end), band: (if .tc < 42 then "a_lt42" elif .tc < 47 then "b_42_47" else "c_ge47" end)}] as $G | {all: {n: ($G|length), hit: ([$G[].hit]|add/length*1000|round/10), mean_dd: ([$G[].dd]|add/length*10|round/10)}, by_band: ($G | group_by(.band) | map({band: .[0].band, n: length, hit: ([.[].hit]|add/length*1000|round/10), mean_dd: ([.[].dd]|add/length*10|round/10), min12_bind: ([.[] | select(.dd < 12.9)]|length)})), recent: ([$G[] | select(.s >= 2021)] | {n: length, hit: ([.[].hit]|add/length*1000|round/10)}), dd12only: ([$G[] | select(.dd < 12.9)] | {n: length, hit: ([.[].hit]|add/length*1000|round/10)})}' research/claude_architect/reports/CLA-113_scripts/games_nfl.jsonl
```

Check values: all 3256 hit 85.0 (mean distance 14.5); close under 42: 717 hit 91.2; 42 to 47: 1396 hit 85.0; 47+: 1143 hit 81.3; margin-12 binding: 1418 hit 81.2; 2021+: 1652 hit 85.4.

## P4. NBA envelope (line at least 255.5 and margin at least 25), 2026-27

```
jq -s -c '[.[] | select(.tc != null and .ft != null) | . + {r: (.ft - .tc), L: ([255.5, ((.tc + 25 - 0.5) | ceil) + 0.5] | max)} | . + {dd: (.L - .tc), hit: (if .ft < .L then 1 else 0 end)}] as $G | {n: ($G|length), sd: (([$G[].r] | (add/length) as $m | map((. - $m)*(. - $m)) | add/length | sqrt)*10|round/10), env_hit: ([$G[].hit]|add/length*1000|round/10), env_mean_dd: ([$G[].dd]|add/length*10|round/10), grid: [ (15.25,18.25,20.25,22.25,25.25,28.25,30.25) as $d | {d: $d, ceil: (([$G[] | select(.r < $d)]|length)/($G|length)*1000|round/10), miss_n: ([$G[] | select(.r >= $d)]|length)}]}' research/claude_architect/reports/CLA-113_scripts/games_nba.jsonl
```

Check values: n 344, residual SD 17.4, envelope hit 95.6 (mean distance 30.7); d 22.25 → 90.7, 25.25 → 93.3.

## P5. Fixed-distance hit by closing-total band

NFL (d 18.25 ceiling, 24.25 ceiling, 16.25 floor):

```
jq -s -c '[.[] | select(.tc != null and .ft != null) | . + {r: (.ft - .tc), band: (if .tc < 42 then "a_lt42" elif .tc < 47 then "b_42_47" else "c_ge47" end)}] | group_by(.band) | map({band: .[0].band, n: length, c18: ([.[] | select(.r < 18.25)]|length/(1)) , c24: ([.[] | select(.r < 24.25)]|length), f16: ([.[] | select(.r > -16.25)]|length)} | . + {c18p: (.c18/.n*1000|round/10), c24p: (.c24/.n*1000|round/10), f16p: (.f16/.n*1000|round/10)} | del(.c18,.c24,.f16))' research/claude_architect/reports/CLA-113_scripts/games_nfl.jsonl
```

Check: under 42: 90.7 / 95.3 / 93.9; 42 to 47: 90.6 / 95.3 / 90.5; 47+: 91.1 / 95.7 / 89.9.
MLB uses bands under 7.75, 7.75 to 8.75, 8.75+ and distances 6.75 / 8.25 ceiling, 5.25 floor. Check: 92.2 / 94.9 / 95.5; 91.9 / 94.8 / 92.5; 90.6 / 94.4 / 90.5.

## P6. Placed game-line legs, pregame, by series, side and ask band

```
jq -s -c '[.[] | select(.in_game == false and .ask != null and (.result == "hit" or .result == "miss")) | . + {y: (if .result == "hit" then 1 else 0 end), b: (if .ask < 0.85 then "a_lt85" elif .ask < 0.90 then "b_85_90" elif .ask < 0.95 then "c_90_95" else "d_95p" end)}] | group_by([.series, .side, .b]) | map({k: (.[0].series + " " + .[0].side + " " + .[0].b), n: length, dates: ([.[].date]|unique|length), hit: ([.[].y]|add/length*1000|round/10), ask: ([.[].ask]|add/length*1000|round/10), brier_ask: ([.[] | (.ask - .y)*(.ask - .y)]|add/length*10000|round/10000)}) | .[]' research/claude_architect/reports/CLA-288_scripts/placed_game_line_legs.jsonl
```

Aggregate at 85c+ (NCAAB against the rest) and worst date: see the report, section 4.4. The program is the same with `grp` = (NCAAMB or live_core) + side + (90p or 85_90), plus `worst_date` from `group_by(.date)`.

## P7. EXT-003 side check on tight legs (width 5c or less, mid at least 0.85), date-clustered SE

```
jq -s -c 'def cl(f): (group_by(.d) | map({s: (map(f)|add), n: length})) as $c | ($c|map(.s)|add) as $S | ($c|map(.n)|add) as $N | ($S/$N) as $m | {n: $N, dates: ($c|length), mean_pp: ($m*1000|round/10), se_pp: ((($c | map((.s - $m*.n)*(.s - $m*.n)) | add) | sqrt) / $N * 1000 | round/10)}; [.[] | select(.mid != null and .mid >= 0.85 and .w <= 0.05)] as $P | [("1_early","2_late") as $h | ("no","yes") as $sd | {h: $h, sd: $sd} + ([$P[] | select(.sd == $sd and ((.d <= "2026-12-14") == ($h == "1_early")))] | cl(.y - .mid))] + [("no","yes") as $sd | {h: "all", sd: $sd} + ([$P[] | select(.sd == $sd)] | cl(.y - .mid)), ({h: "all", sd: ("by_sport_" + $sd)} + {x: ([$P[] | select(.sd == $sd)] | group_by(.s) | map({s: .[0].s} + cl(.y - .mid)))})]' research/claude_architect/reports/CLA-182_scripts/panel.jsonl
```

Check: NO all 10,411 legs, 20 dates, +0.2 pp (SE 0.2); YES all 4,249, 21 dates, +0.4 (SE 0.7); early/late NO +0.1 / +0.4, YES +0.5 / +0.3.

## P8. Price bands by side and half (EXT-003 band claim)

```
jq -s -c '[.[] | select(.mid != null and .mid >= 0.50 and .w <= 0.05) | . + {h: (if .d <= "2026-12-14" then "1_early" else "2_late" end), b: (if .mid < 0.70 then "50_70" elif .mid < 0.85 then "70_85" elif .mid < 0.90 then "85_90" elif .mid < 0.95 then "90_95" elif .mid < 0.98 then "95_98" else "98p" end)}] | group_by([.b, .sd, .h]) | map({k: (.[0].b + " " + .[0].sd + " " + .[0].h), n: length, dates: ([.[].d]|unique|length), hit: ([.[].y]|add/length*1000|round/10), mid: ([.[].mid]|add/length*1000|round/10), ask: ([.[].a]|add/length*1000|round/10), dB_mid_minus_ask_e4: (([.[] | ((.mid - .y)*(.mid - .y)) - ((.a - .y)*(.a - .y))]|add/length)*100000|round/10)}) | .[]' research/claude_architect/reports/CLA-182_scripts/panel.jsonl
```

## P9. Worked-example rungs (Dec 26 snapshot, NFL totals at distance 17.5+ and width 4c or less)

```
jq -c 'select(.sport == "nfl" and .market == "total" and .dist >= 17.5 and (.ask - .bid) <= 0.04) | {t: .ticker, sd: .side, c: .leg_class, line: .line, ctr: .center, dist: .dist, bid: .bid, ask: .ask, pe: .p_engine, pf: .p_live_formula}' research/claude_architect/reports/CLA-288_scripts/ladder_shadow_rows.jsonl
```

40 rows. Prices only; no result for any of these games was opened (Dec 27+ results are the sealed holdout).
