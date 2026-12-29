# CLA-381 scripts: picks-site features translated into leg-selection rules

Run on 2026-12-27, 8:48–9:20 PM PT, Claude Architect parallel worker 6. Python was refused in this runner (`python3 -c "print(1)"` returned "requires approval"), so every number in the report came from the inline `jq` one-liners below, run from the repo root against extracts saved by earlier briefs. `cla381_leg_rules.py` is a reference port of the rules and has **not been executed**.

Holdout lock: every program filters `slate <= "2026-12-26"` (or `.d <= "2026-12-26"`). No Dec 27+ result was read.

## Inputs (all read-only, all produced by earlier briefs)

| file | rows | what |
|---|---|---|
| `../CLA-283_scripts/cards_v2.jsonl` | 15,790 (14,480 through Dec 26) | tracked Kalshi legs Dec 3–27 as `pick_card.v2` cards: bid, ask, width, mid anchor, production model, grade, L5/L10/L20 light, result |
| `../CLA-283_scripts/cards_ledger.jsonl` | 8,857 ticket-legs | placed legs Dec 1–26 (all sports), anchor = ask − 1c (every row is `ask_only`) |
| `../CLA-193_scripts/ncaab_tot_lights.jsonl` | 6,160 | tracked NCAAB total legs: mid `m`, ask `a`, model `c`, two-team last-10 side rate `h/n`, result `y` |
| `../CLA-283_scripts/in_dabble.jsonl` | 419 (380 with `cal_p`) | graded Dabble NBA legs Oct 21–Dec 25 with builder `cal_p`, L5/L10/L20 at the Dabble line, `in16` |

Folds everywhere: A = slates up to Dec 16, B = Dec 17–26 (Dabble: split at the median slate date, Nov 29). SE is clustered by slate date (sum of residuals per date, root of the sum of squares, over n); P1-game also clusters by game.

## P1 tracked NBA, 85–97c tight mid: light, edge, grade, class by fold

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.result)|add)/$n*1000|round/10), mid: ((map(.anchor_p)|add)/$n*1000|round/10), dpp: (((map(.result - .anchor_p)|add)/$n)*1000|round/10), se: ((group_by(.slate) | map((map(.result - .anchor_p)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10), brier: ((map((.anchor_p - .result)*(.anchor_p - .result))|add)/$n*10000|round/10000)} end; map(select(.slate <= "2026-12-26" and .sport == "nba" and .quote_state == "tight" and .width_c != null and .width_c <= 5 and .anchor_p >= 0.85 and .anchor_p < 0.97)) | map(. + {fold: (if .slate <= "2026-12-16" then "A_train" else "B_test" end), eb: ((.model_p - .anchor_p) as $e | if $e < -0.02 then "e1_lt-2" elif $e < 0.02 then "e2_flat" elif $e < 0.05 then "e3_2to5" else "e4_ge5" end)}) | group_by(.fold) | map({fold: .[0].fold, all: summ, light: (group_by(.light) | map({k: .[0].light, v: summ})), edge: (group_by(.eb) | map({k: .[0].eb, v: summ})), grade: (group_by(.grade) | map({k: .[0].grade, v: summ})), cls: (group_by(.cls) | map({k: .[0].cls, v: summ}))})' research/claude_architect/reports/CLA-283_scripts/cards_v2.jsonl
```

Golden: A all n 3199 hit 91.1 mid 90.2; B all n 2846 hit 91.0 mid 90.4; red A −0.3 (758), red B +1.3 (658).

## P2 placed unique legs by class × band × fold

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.result)|add)/$n*1000|round/10), p: ((map(.anchor_p)|add)/$n*1000|round/10), dpp: (((map(.result - .anchor_p)|add)/$n)*1000|round/10), se: ((group_by(.slate) | map((map(.result - .anchor_p)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10)} end; map(select(.slate <= "2026-12-26" and .result != null and .anchor_p != null)) | group_by(.leg) | map(.[0]) | map(. + {fold: (if .slate <= "2026-12-16" then "A" else "B" end), band: (.anchor_p as $p | if $p < 0.80 then "b0_lt80" elif $p < 0.85 then "b1_80" elif $p < 0.90 then "b2_85" elif $p < 0.96 then "b3_90" elif $p < 0.98 then "b4_96" else "b5_98" end)}) | group_by(.cls) | map({cls: .[0].cls, n: length, cells: (group_by(.band) | map({band: .[0].band, A: (map(select(.fold=="A"))|summ), B: (map(select(.fold=="B"))|summ)}))})' research/claude_architect/reports/CLA-283_scripts/cards_ledger.jsonl
```

Golden: PROT_YES b3_90 B n 249 hit 86.3 p 92.1; PROT_YES b4_96 B 42/42.

## P3 placed legs 80c+ by model-minus-anchor edge bucket

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.result)|add)/$n*1000|round/10), p: ((map(.anchor_p)|add)/$n*1000|round/10), model: ((map(.model_p)|add)/$n*1000|round/10), dpp: (((map(.result - .anchor_p)|add)/$n)*1000|round/10), se: ((group_by(.slate) | map((map(.result - .anchor_p)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10)} end; map(select(.slate <= "2026-12-26" and .result != null and .anchor_p != null and .model_p != null and .anchor_p >= 0.80)) | group_by(.leg) | map(.[0]) | map(. + {fold: (if .slate <= "2026-12-16" then "A" else "B" end), eb: ((.model_p - .anchor_p) as $e | if $e < -0.02 then "e1_neg" elif $e < 0.02 then "e2_flat" elif $e < 0.05 then "e3_2to5" else "e4_ge5" end), grp: (if (.cls|startswith("GAME")) then .sport + "_GAME" else "PROP_" + .cls end)}) | group_by(.grp) | map({g: .[0].grp, cells: (group_by(.eb) | map({eb: .[0].eb, A: (map(select(.fold=="A"))|summ), B: (map(select(.fold=="B"))|summ)}))})' research/claude_architect/reports/CLA-283_scripts/cards_ledger.jsonl
```

Golden: cbb_GAME e4_ge5 A n 45 hit 73.3 p 86.5 model 94.4.

## P4 NCAAB tracked totals 80–98c: model edge, two-team light, side

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.y)|add)/$n*1000|round/10), mid: ((map(.m)|add)/$n*1000|round/10), model: ((map(.c)|add)/$n*1000|round/10), dpp: (((map(.y - .m)|add)/$n)*1000|round/10), se: ((group_by(.d) | map((map(.y - .m)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10), brier_mid: ((map((.m - .y)*(.m - .y))|add)/$n*10000|round/10000), brier_minp: ((map(([.m, .c]|min) as $q | ($q - .y)*($q - .y))|add)/$n*10000|round/10000)} end; map(select(.d <= "2026-12-26" and .m != null and .c != null and .m >= 0.80 and .m < 0.98 and (.a - .m) <= 0.025)) | map(. + {fold: (if .d <= "2026-12-16" then "A" else "B" end), eb: ((.c - .m) as $e | if $e < -0.02 then "e1_neg" elif $e < 0.02 then "e2_flat" elif $e < 0.05 then "e3_2to5" else "e4_ge5" end), lt: (if .n < 10 then "l0_thin" elif (.h / .n) >= 0.9 then "l3_green" elif (.h / .n) >= 0.7 then "l2_yellow" else "l1_red" end)}) | group_by(.fold) | map({fold: .[0].fold, all: summ, edge: (group_by(.eb) | map({k: .[0].eb, v: summ})), light: (group_by(.lt) | map({k: .[0].lt, v: summ})), side: (group_by(.sd) | map({k: .[0].sd, v: summ}))})' research/claude_architect/reports/CLA-193_scripts/ncaab_tot_lights.jsonl
```

Golden: A all n 2843 hit 88.9 mid 89.1 Brier mid 0.0965 vs min(model, mid) 0.0987; red A −4.0 (166), red B −8.8 (41).

## P5 Dabble graded legs by L10 light and builder band

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.y)|add)/$n*1000|round/10), p: ((map(.cal_p)|add)/$n*1000|round/10), dpp: (((map(.y - .cal_p)|add)/$n)*1000|round/10), se: ((group_by(.slate) | map((map(.y - .cal_p)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10), brier: ((map((.cal_p - .y)*(.cal_p - .y))|add)/$n*10000|round/10000)} end; map(select(.cal_p != null and .y != null)) | (map(.slate) | unique) as $ds | ($ds | length) as $nd | ($ds[($nd/2|floor)]) as $cut | {dates: [$ds[0], $cut, $ds[-1]], nd: $nd, sports: (group_by(.sport) | map({(.[0].sport): length}) | add), in16: (group_by(.in16) | map({k: .[0].in16, v: summ})), folds: (map(. + {fold: (if .slate < $cut then "A" else "B" end), lt: (if .n10 < 10 then "l0_thin" elif (.h10 / .n10) >= 0.8 then "l3_green" elif (.h10 / .n10) >= 0.5 then "l2_yellow" else "l1_red" end), pb: (if .cal_p < 0.6 then "p1_lt60" elif .cal_p < 0.7 then "p2_60" elif .cal_p < 0.8 then "p3_70" else "p4_80" end)}) | group_by(.fold) | map({fold: .[0].fold, all: summ, light: (group_by(.lt) | map({k: .[0].lt, v: summ})), band: (group_by(.pb) | map({k: .[0].pb, v: summ})), side: (group_by(.side) | map({k: .[0].side, v: summ}))}))}' research/claude_architect/reports/CLA-283_scripts/in_dabble.jsonl
```

Golden: in16 n 372 hit 60.8 builder 63.3; fold A 57.5 vs 64.2 (212), fold B 64.9 vs 62.1 (168).

## P6 tracked NBA 85–97c ask by quote width

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.result)|add)/$n*1000|round/10), mid: ((map((.ask + .bid)/2)|add)/$n*1000|round/10), ask: ((map(.ask)|add)/$n*1000|round/10), d_mid: (((map(.result - (.ask + .bid)/2)|add)/$n)*1000|round/10), d_ask: (((map(.result - .ask)|add)/$n)*1000|round/10), se: ((group_by(.slate) | map((map(.result - (.ask + .bid)/2)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10)} end; map(select(.slate <= "2026-12-26" and .sport == "nba" and .result != null and .ask != null and .bid != null and .ask >= 0.85 and .ask < 0.98)) | map(. + {wb: (((.ask - .bid)*100 | round) as $w | if $w <= 1 then "w1" elif $w == 2 then "w2" elif $w == 3 then "w3" elif $w <= 5 then "w4_5" elif $w <= 10 then "w6_10" else "w11p" end), fold: (if .slate <= "2026-12-16" then "A" else "B" end)}) | group_by(.wb) | map({wb: .[0].wb, A: (map(select(.fold=="A"))|summ), B: (map(select(.fold=="B"))|summ)})' research/claude_architect/reports/CLA-283_scripts/cards_v2.jsonl
```

## P7 worst-acceptable ask table (multiplier-waste budget)

```
jq -c '[0.85,0.88,0.90,0.92,0.94,0.95,0.96,0.97] | map(. as $q | {q: $q, cmax_w10_w20_w35: ([0.10,0.20,0.35] | map(. as $w | [range(0;99)] | map((. / 100)) | map(select(. >= $q)) | map(select(((. / $q)|log) <= $w * ((1 / .)|log))) | max)), w_at_plus1_2_3c: ([1,2,3] | map(($q + . / 100) as $c | if $c >= 0.995 then null else (((($c / $q)|log) / ((1 / $c)|log))*100|round/100) end))})' <<< '{}'
```

## P8 tracked NBA 80–98c by number of prior games in the L10 window

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.result)|add)/$n*1000|round/10), mid: ((map(.anchor_p)|add)/$n*1000|round/10), dpp: (((map(.result - .anchor_p)|add)/$n)*1000|round/10), se: ((group_by(.slate) | map((map(.result - .anchor_p)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10), games: (map(.game)|unique|length), players: (map(.unit)|unique|length)} end; map(select(.slate <= "2026-12-26" and .sport == "nba" and .quote_state == "tight" and .width_c != null and .width_c <= 5 and .anchor_p >= 0.80 and .anchor_p < 0.98 and .result != null)) | map(. + {hist: ((.l10[1] // 0) as $k | if $k == 0 then "h0_none" elif $k < 5 then "h1_1to4" elif $k < 10 then "h2_5to9" else "h3_10" end), fold: (if .slate <= "2026-12-16" then "A" else "B" end)}) | group_by(.hist) | map({h: .[0].hist, A: (map(select(.fold=="A"))|summ), B: (map(select(.fold=="B"))|summ), byc: (group_by(.cls) | map({k: .[0].cls, v: summ}))})' research/claude_architect/reports/CLA-283_scripts/cards_v2.jsonl
```

## P9 top-16 per slate replay (one leg per player, three per game, width ≤ 3c, mid 85–97.9c)

```
jq -s -c 'def pick16(f): sort_by(0 - .anchor_p, .ticker) | reduce .[] as $r ({p: [], u: {}, g: {}}; if (.p|length) >= 16 then . elif ($r|f|not) then . elif (.u[$r.unit] // 0) >= 1 then . elif (.g[$r.game] // 0) >= 3 then . else .p += [$r] | .u[$r.unit] = 1 | .g[$r.game] = ((.g[$r.game] // 0) + 1) end) | .p; def sc: {n: length, hits: (map(.result)|add), exp: ((map(.anchor_p)|add)*10|round/10), allhit: (if length == 16 and (map(.result)|add) == 16 then 1 else 0 end)}; map(select(.slate <= "2026-12-26" and .sport == "nba" and .quote_state == "tight" and .width_c != null and .width_c <= 3 and .anchor_p >= 0.85 and .anchor_p < 0.98 and .result != null)) | group_by(.slate) | map({d: .[0].slate, v0: (pick16(true)|sc), v1_thin: (pick16((.l10[1] // 0) >= 10)|sc), v2_red: (pick16(.light != "red")|sc), v3_both: (pick16(((.l10[1] // 0) >= 10) and .light != "red")|sc), v4_cap96: (pick16(.anchor_p < 0.96)|sc)}) | {slates: length, fold: (group_by(.d <= "2026-12-16") | map({A_is: .[0].d, n: length, v0: ([.[].v0.hits]|add), v0n: ([.[].v0.n]|add), v0exp: ([.[].v0.exp]|add), v0all: ([.[].v0.allhit]|add), v1: ([.[].v1_thin.hits]|add), v1n: ([.[].v1_thin.n]|add), v2: ([.[].v2_red.hits]|add), v2n: ([.[].v2_red.n]|add), v3: ([.[].v3_both.hits]|add), v3n: ([.[].v3_both.n]|add), v4: ([.[].v4_cap96.hits]|add), v4n: ([.[].v4_cap96.n]|add), v4exp: ([.[].v4_cap96.exp]|add)})), per: map([.d, .v0.n, .v0.hits, .v1_thin.hits, .v2_red.hits, .v3_both.hits])}' research/claude_architect/reports/CLA-283_scripts/cards_v2.jsonl
```

Golden: Dec 3–16 v0 117/122, v4 120/122; Dec 17–26 v0 93/97, v4 95/97.

## P10 tracked tight (≤ 3c) legs, all sports, calibration by mid band

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.result)|add)/$n*1000|round/10), mid: ((map(.anchor_p)|add)/$n*1000|round/10), dpp: (((map(.result - .anchor_p)|add)/$n)*1000|round/10), se: ((group_by(.slate) | map((map(.result - .anchor_p)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10)} end; map(select(.slate <= "2026-12-26" and .quote_state == "tight" and .width_c != null and .width_c <= 3 and .anchor_p >= 0.85 and .result != null)) | map(. + {band: (.anchor_p as $p | if $p < 0.90 then "85" elif $p < 0.93 then "90" elif $p < 0.96 then "93" elif $p < 0.98 then "96" else "98" end), fold: (if .slate <= "2026-12-16" then "A" else "B" end)}) | group_by(.band) | map({band: .[0].band, A: (map(select(.fold=="A"))|summ), B: (map(select(.fold=="B"))|summ), yes: (map(select(.side=="yes"))|summ), no: (map(select(.side=="no"))|summ)})' research/claude_architect/reports/CLA-283_scripts/cards_v2.jsonl
```

## P11 placed legs by first failing card-v3 rule

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.result)|add)/$n*1000|round/10), p: ((map(.anchor_p)|add)/$n*1000|round/10), dpp: (((map(.result - .anchor_p)|add)/$n)*1000|round/10), se: ((group_by(.slate) | map((map(.result - .anchor_p)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10)} end; map(select(.slate <= "2026-12-26" and .result != null and .anchor_p != null)) | group_by(.leg) | map(.[0]) | map(. + {why: (if .cls == "NO_CEIL" then "v1_no_ceiling" elif .sport == "cbb" then "v2_ncaab_live_excluded" elif .anchor_p < 0.85 then "v3_under85" elif .anchor_p >= 0.98 then "v4_98plus" elif (.cls == "PROT_YES" and .anchor_p < 0.96) then "v5_prot_under96" elif (.cls == "STD_YES" and (.slate >= "2026-12-21")) then "v6_std_yes_on_prot_dates" elif (.model_p != null and (.model_p - .anchor_p) >= 0.05) then "v7_model_over_mid5" elif (.width_c != null and .width_c > 5) then "v8_wide" else "PASS" end), fold: (if .slate <= "2026-12-16" then "A" else "B" end), q: .quote_state}) | group_by(.why) | map({why: .[0].why, all: summ, A: (map(select(.fold=="A"))|summ), B: (map(select(.fold=="B"))|summ), qs: (group_by(.q) | map({(.[0].q): length}) | add)})' research/claude_architect/reports/CLA-283_scripts/cards_ledger.jsonl
```

Golden: PASS n 697 hit 91.2 p 89.6; v5 n 449 hit 85.7 p 89.9; v2 n 634 hit 82.3 p 84.3.

## P12 placed game-line legs 80–98c, pooled, date- and game-clustered

```
jq -s -c 'def summ: (length) as $n | if $n == 0 then {n: 0} else {n: $n, hit: ((map(.result)|add)/$n*1000|round/10), p: ((map(.anchor_p)|add)/$n*1000|round/10), dpp: (((map(.result - .anchor_p)|add)/$n)*1000|round/10), se_date: ((group_by(.slate) | map((map(.result - .anchor_p)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10), se_game: ((group_by(.game) | map((map(.result - .anchor_p)|add)) | map(.*.) | add | sqrt)/$n*1000|round/10), games: (map(.game)|unique|length), dates: (map(.slate)|unique|length)} end; map(select(.slate <= "2026-12-26" and .result != null and .anchor_p != null and (.cls|startswith("GAME")) and .anchor_p >= 0.80 and .anchor_p < 0.98)) | group_by(.leg) | map(.[0]) | map(. + {mt: (.ticker | split("-")[0] | if test("TOTAL") then "total" elif test("SPREAD") then "spread" elif test("GAME") then "winner" else "other" end), hi: (.anchor_p >= 0.90)}) | {total_no_core_live: (map(select(.mt=="total" and .side=="no" and .sport != "cbb"))|summ), total_no_cbb: (map(select(.mt=="total" and .side=="no" and .sport == "cbb"))|summ), total_yes_all: (map(select(.mt=="total" and .side=="yes"))|summ), spread_no_noncbb: (map(select(.mt=="spread" and .side=="no" and .sport != "cbb"))|summ), winner_yes_all: (map(select(.mt=="winner" and .side=="yes"))|summ), total_no_core_by_band: (map(select(.mt=="total" and .side=="no" and .sport != "cbb")) | group_by(.hi) | map({ge90: .[0].hi, v: summ}))}' research/claude_architect/reports/CLA-283_scripts/cards_ledger.jsonl
```

Golden: total_no_core_live n 120 hit 95.0 p 87.2, SE date 3.7, SE game 2.7, 59 games, 9 dates.

Note: the `total` match includes `TEAMTOTAL` series (team totals), so "total NO" here means game or team total NO.

## Traps met in this run

- `group_by(.anchor_p >= 0.90)` fails to parse inside an object; compute the boolean as a field first (`hi`).
- `((.ask - .bid)*100 | round) as $w | …` must be wrapped in parentheses when used as an object value.
- `cards_v2.jsonl` has rows with null `anchor_p` (non-tight quotes); guard before sorting or subtracting.
- Every `cards_ledger.jsonl` row is `ask_only`, so its anchor is ask − 1c, not a mid, and width filters are inert there.
