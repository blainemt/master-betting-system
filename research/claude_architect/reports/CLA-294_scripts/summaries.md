# CLA-294 summary and scoring programs

Each program is a single-quoted one-line `jq` call run from the repo root on 2026-12-27. `S` stands for `research/claude_architect/reports/CLA-294_scripts`. Headline outputs are copied from the runs.

## 1. Slip summary (cap 1 and cap ladder), `jq -s -c` on `S/b_ranked_bt.jsonl`

```
def r4: (. * 10000 | round) / 10000; def st: (group_by(.d)) as $S | {slates: ($S | length), legs: length, hits: (map(.y) | add), perfect: ($S | map(select((map(.y) | add) == length)) | length), hit: ((map(.y) | add) / length | r4), mid: ((map(.mid) | add) / length | r4), model: ((map(.c) | add) / length | r4), brier_mid: ((map((.mid - .y) * (.mid - .y)) | add) / length | r4), brier_model: ((map((.c - .y) * (.c - .y)) | add) / length | r4)}; {n: length, cap1: {mid: (map(select(.cap1_mid)) | st), model: (map(select(.cap1_model)) | st), edge: (map(select(.cap1_edge)) | st)}, ladder: {mid: (map(select(.in_top16_mid)) | st), model: (map(select(.in_top16_model)) | st), edge: (map(select(.in_top16_edge)) | st)}, caps: (group_by(.d) | map({d: .[0].d, n: length, games: (map(.g) | unique | length), cm: .[0].slip_cap_mid, cc: .[0].slip_cap_model, ce: .[0].slip_cap_edge}))}
```

| Variant | Rule | Slates | Legs | Hits | Perfect | Hit | Mean mid | Mean model | Brier mid | Brier model |
|---|---|---|---|---|---|---|---|---|---|---|
| cap 1 | mid | 14 | 224 | 219 | 9 | 0.9777 | 0.9781 | 0.9540 | 0.0219 | 0.0256 |
| cap 1 | model | 14 | 224 | 207 | 4 | 0.9241 | 0.9315 | 0.9838 | 0.0680 | 0.0741 |
| cap 1 | edge | 14 | 224 | 172 | 1 | 0.7679 | 0.7902 | 0.9261 | 0.1639 | 0.2014 |
| ladder | mid | 15 | 240 | 235 | 10 | 0.9792 | 0.9776 | 0.9553 | 0.0205 | 0.0239 |
| ladder | model | 15 | 240 | 223 | 5 | 0.9292 | 0.9341 | 0.9831 | 0.0635 | 0.0692 |
| ladder | edge | 15 | 240 | 187 | 1 | 0.7792 | 0.7981 | 0.9255 | 0.1568 | 0.1919 |

Caps: every slate fills at cap 1 except 2026-12-14 (16 legs, 7 games: no slip) and 2026-12-25 (5 games: cap 4).

## 2. Thirteen-slate parity with CLA-204 and the Dec 25 / Dec 26 slips, `jq -s -c` on `S/b_ranked_bt.jsonl`

```
def r4: (. * 10000 | round) / 10000; def st: {legs: length, hits: (map(.y) | add), mid: ((map(.mid) | add) / length | r4), model: ((map(.c) | add) / length | r4), minmid: (map(.mid) | min), pa: ((map(.a | log) | add) | exp | r4)}; (map(select(.d < "2026-12-26"))) as $A | {parity13: {mid: ($A | map(select(.cap1_mid)) | {legs: length, hits: (map(.y) | add), perfect: (group_by(.d) | map(select((map(.y) | add) == length)) | length)}), model: ($A | map(select(.cap1_model)) | {legs: length, hits: (map(.y) | add), perfect: (group_by(.d) | map(select((map(.y) | add) == length)) | length)}), edge: ($A | map(select(.cap1_edge)) | {legs: length, hits: (map(.y) | add), perfect: (group_by(.d) | map(select((map(.y) | add) == length)) | length)})}, dec26: (map(select(.d == "2026-12-26")) | {mid: (map(select(.in_top16_mid)) | st), model: (map(select(.in_top16_model)) | st), edge: (map(select(.in_top16_edge)) | st), miss_mid: (map(select(.in_top16_mid and .y == 0) | {tk, sd, a, mid, c}))}), dec25: (map(select(.d == "2026-12-25")) | {mid: (map(select(.in_top16_mid)) | st), model: (map(select(.in_top16_model)) | st), edge: (map(select(.in_top16_edge)) | st)})}
```

- Parity (13 slates before Dec 26, cap 1): mid 204 of 208, 9 perfect; model 192, 4 perfect; edge 156, 0 perfect. Identical to the CLA-204 golden values.
- Dec 26: mid 15 of 16 (mean mid 0.9659, product of asks 0.6801; the miss is `KXNBAREB-26DEC26PORWAS-PORJMORANT1-8` NO at ask 0.98); model 15 of 16; edge 16 of 16 (mean mid 0.8997, product of asks 0.2137).
- Dec 25 (cap 4): mid 16 of 16, model 16 of 16, edge 15 of 16.

## 3. Label scorecard, `jq -s -c` on `S/a_labels_bt.jsonl`

```
def r4: (. * 10000 | round) / 10000; def sc: (group_by(.d) | map({n: length, s: (map(.y - .mid) | add)})) as $D | (length) as $n | ((map(.y - .mid) | add) / $n) as $mu | {n: $n, dates: ($D | length), hit: ((map(.y) | add) / $n | r4), mid: ((map(.mid) | add) / $n | r4), model: ((map(.c) | add) / $n | r4), hit_minus_mid_pp: ($mu * 100 | r4), se_pp: ((($D | map((.s - .n * $mu) * (.s - .n * $mu)) | add) | sqrt) / $n * 100 | r4), brier_mid: ((map((.mid - .y) * (.mid - .y)) | add) / $n | r4), brier_model: ((map((.c - .y) * (.c - .y)) | add) / $n | r4)}; map(select(.tight)) | (map(. + {per: (if .d < "2026-12-26" then "dec08_25" else "dec26" end)})) | (group_by([.per, .label]) | map({per: .[0].per, label: .[0].label} + sc)), (map(select(.mid >= 0.9)) | group_by([.per, .label]) | map({per: .[0].per, label: .[0].label, band: "mid90"} + sc)), (map(select(.mid >= 0.9)) | group_by([.per, .cls]) | map({per: .[0].per, cls: .[0].cls, band: "mid90"} + sc)) | .[]
```

| Period | Label | n | Dates | Hit | Mid | Model | Hit − mid (pp) | SE (pp) | Brier mid | Brier model |
|---|---|---|---|---|---|---|---|---|---|---|
| Dec 8–25 | AGREE | 5,299 | 15 | 0.9370 | 0.9340 | 0.9385 | +0.29 | 0.22 | 0.0585 | 0.0586 |
| Dec 8–25 | MODEL_ALERT | 388 | 14 | 0.7397 | 0.7752 | 0.9292 | −3.56 | 2.04 | 0.1850 | 0.2293 |
| Dec 8–25 | MODEL_HIGH | 565 | 14 | 0.8761 | 0.8918 | 0.9657 | −1.57 | 1.23 | 0.1058 | 0.1153 |
| Dec 8–25 | MODEL_LOW | 976 | 14 | 0.9406 | 0.9429 | 0.8341 | −0.24 | 0.61 | 0.0553 | 0.0691 |
| Dec 26 | AGREE | 1,236 | 1 | 0.8422 | 0.8280 | 0.8353 | +1.43 | one date | 0.1270 | 0.1266 |
| Dec 26 | MODEL_HIGH | 2 | 1 | 0 | 0.6225 | 0.6740 | −62.25 | one date | 0.3876 | 0.4543 |

Mid 90c+ only: AGREE 4,864 legs +0.06 pp (SE 0.22); MODEL_HIGH 276 legs +2.26 (1.28); MODEL_LOW 976 legs −0.24 (0.61); Dec 26 AGREE 330 legs +1.45. By class at mid 90c+, Dec 8–25: LINE_no 2,349 legs +0.09 (0.59); LINE_yes 1,087 +0.42 (0.85); NO_PROP 2,096 +0.26 (0.64); YES_PROP 584 −0.88 (0.60). Dec 26: NO_PROP 263 +1.79; STD_YES 67 +0.10. The SE on a single date prints as 0 and is not an error estimate. Dec 26 has no MODEL_ALERT leg.

## 4. Placed legs by ask-based label, `jq -s -c` on `research/loss_autopsy/legs_all.jsonl`

```
def r4: (. * 10000 | round) / 10000; def lab: (.cal_p // .model_p) as $p | if $p == null then "NO_MODEL" elif ($p >= 0.9 and .ask < 0.85) then "MODEL_ALERT" elif (($p - .ask) | r4) >= 0.05 then "MODEL_HIGH" elif (($p - .ask) | r4) <= (0 - 0.05) then "MODEL_LOW" else "AGREE" end; def sc: (group_by(.d) | map({n: length, s: (map(.y - .a) | add)})) as $D | (length) as $n | ((map(.y - .a) | add) / $n) as $mu | {n: $n, dates: ($D | length), hit: ((map(.y) | add) / $n | r4), ask: ((map(.a) | add) / $n | r4), model: ((map(.c // 0) | add) / $n | r4), hit_minus_ask_pp: ($mu * 100 | r4), se_pp: ((($D | map((.s - .n * $mu) * (.s - .n * $mu)) | add) | sqrt) / $n * 100 | r4), brier_ask: ((map((.a - .y) * (.a - .y)) | add) / $n | r4)}; map(select((.result == "hit" or .result == "miss") and .ask != null) | {k: (.ticker + "|" + .side + "|" + .slate_date), d: .slate_date, sp: .sport, a: .ask, c: (.cal_p // .model_p), y: (if .result == "hit" then 1 else 0 end), label: lab}) | unique_by(.k) | (group_by(.label) | map({label: .[0].label} + sc)), (map(select(.a >= 0.9)) | group_by(.label) | map({label: .[0].label, band: "ask90"} + sc)), (map(select(.a >= 0.9) | . + {h: (if .d < "2026-12-14" then "h1" else "h2" end)}) | group_by([.h, .label]) | map({h: .[0].h, label: .[0].label, band: "ask90"} + sc)) | .[]
```

| Band | Label | n | Dates | Hit | Ask | Hit − ask (pp) | SE (pp) | Brier ask |
|---|---|---|---|---|---|---|---|---|
| all | AGREE | 3,724 | 15 | 0.8692 | 0.8757 | −0.65 | 0.65 | 0.1084 |
| all | MODEL_ALERT | 13 | 4 | 0.9231 | 0.8100 | +11.31 | 7.33 | 0.0870 |
| all | MODEL_HIGH | 171 | 7 | 0.7135 | 0.7464 | −3.30 | 6.13 | 0.2162 |
| all | MODEL_LOW | 249 | 8 | 0.8956 | 0.9045 | −0.89 | 1.53 | 0.0908 |
| all | NO_MODEL | 469 | 5 | 0.8422 | 0.8382 | +0.40 | 0.79 | 0.1214 |
| ask 90c+ | AGREE | 1,694 | 15 | 0.9138 | 0.9274 | −1.36 | 0.57 | 0.0783 |
| ask 90c+ | MODEL_HIGH | 13 | 4 | 0.6923 | 0.9138 | −22.15 | 14.05 | 0.2660 |
| ask 90c+ | MODEL_LOW | 163 | 8 | 0.9325 | 0.9286 | +0.39 | 0.86 | 0.0627 |
| ask 90c+ | NO_MODEL | 173 | 5 | 0.9422 | 0.9271 | +1.51 | 1.40 | 0.0551 |

Halves at ask 90c+ (h1 = before Dec 14): AGREE h1 536 legs −0.54 (0.93), h2 1,158 legs −1.74 (0.58); MODEL_HIGH h1 12 legs −24.67 (14.03), h2 1 leg; MODEL_LOW h1 103 +0.68 (1.28), h2 60 −0.10 (1.03); NO_MODEL h1 93 −1.01 (1.97), h2 80 +4.45 (1.41). The `model` column counts a missing model as 0, so it is meaningless on NO_MODEL rows.

## 5. Wind scorecard on windy games (the `def cl(f)` form), `jq -s -c` on `S/c_wind_wf.jsonl`

```
def r4: (. * 10000 | round) / 10000; def cl(f): (group_by(.g) | map({n: length, s: (map(f) | add)})) as $D | (length) as $n | ((map(f) | add) / $n) as $mu | {mean: ($mu * 100000 | round | . / 100000), se: ((($D | map((.s - .n * $mu) * (.s - .n * $mu)) | add) | sqrt) / $n * 100000 | round | . / 100000)}; def cell: {n: length, hit: ((map(.y) | add) / length | r4), pp: ((map(.pp) | add) / length | r4), pw: ((map(.pw) | add) / length | r4), d_brier: (cl(((.pw - .y) * (.pw - .y)) - ((.pp - .y) * (.pp - .y))))}; map(select(.w == 1)) | (group_by([.sd, .K]) | map({sd: .[0].sd, K: .[0].K, per: "2006_2026"} + cell)), (map(. + {per: (if .s <= 2015 then "2006_2015" else "2016_2026" end)}) | map(select(.K == 17.5)) | group_by([.per, .sd]) | map({sd: .[0].sd, K: 17.5, per: .[0].per} + cell)) | .[]
```

An earlier form `def cl($f)` failed with "Cannot index array with string": a `$`-parameter is evaluated once against the whole array. The filter-parameter form above is the one that ran.

| Side | K | Period | n | Hit | Pooled table | Wind table | Brier change (wind − pooled) | SE |
|---|---|---|---|---|---|---|---|---|
| NO Over | 10.5 | 2006–2026 | 466 | 0.8348 | 0.7600 | 0.8063 | −0.00423 | 0.00164 |
| NO Over | 14.5 | 2006–2026 | 466 | 0.8884 | 0.8366 | 0.8540 | −0.00124 | 0.00057 |
| NO Over | 17.5 | 2006–2026 | 466 | 0.9227 | 0.8815 | 0.9019 | −0.00108 | 0.00054 |
| NO Over | 21.5 | 2006–2026 | 466 | 0.9528 | 0.9246 | 0.9353 | −0.00043 | 0.00022 |
| YES Over | 10.5 | 2006–2026 | 466 | 0.7425 | 0.7896 | 0.7342 | −0.00157 | 0.00224 |
| YES Over | 14.5 | 2006–2026 | 466 | 0.8262 | 0.8747 | 0.8340 | −0.00176 | 0.00141 |
| YES Over | 17.5 | 2006–2026 | 466 | 0.8884 | 0.9201 | 0.8872 | −0.00074 | 0.00095 |
| YES Over | 21.5 | 2006–2026 | 466 | 0.9399 | 0.9597 | 0.9367 | −0.00019 | 0.00049 |
| NO Over | 17.5 | 2006–2015 | 262 | 0.9275 | 0.8787 | 0.8957 | −0.00128 | 0.00057 |
| YES Over | 17.5 | 2006–2015 | 262 | 0.8855 | 0.9217 | 0.8855 | −0.00093 | 0.00140 |
| NO Over | 17.5 | 2016–2026 | 204 | 0.9167 | 0.8851 | 0.9100 | −0.00083 | 0.00099 |
| YES Over | 17.5 | 2016–2026 | 204 | 0.8922 | 0.9180 | 0.8895 | −0.00049 | 0.00121 |

File totals: 30,360 legs, 3,795 games, 466 windy, no null wind-table probability. Calm games at K 17.5: NO Over 3,329 legs hit 0.8883 (pooled 0.8820); YES Over hit 0.9219 (pooled 0.9199).

## 6. Per-slate slip results and paired t-statistics, `jq -s -c` on `S/b_ranked_bt.jsonl`

```
def r4: (. * 10000 | round) / 10000; def tt: (length) as $n | ((add) / $n) as $m | ((map((. - $m) * (. - $m)) | add) / ($n - 1) | sqrt) as $sd | {n: $n, mean: ($m | r4), sd: ($sd | r4), t: ($m / ($sd / ($n | sqrt)) | r4)}; group_by(.d) | map(select(.[0].slip_cap_mid != null) | {d: .[0].d, cap: .[0].slip_cap_mid, hm: (map(select(.in_top16_mid) | .y) | add), hc: (map(select(.in_top16_model) | .y) | add), he: (map(select(.in_top16_edge) | .y) | add), em: (map(select(.in_top16_mid) | .mid) | add | r4), ee: (map(select(.in_top16_edge) | .mid) | add | r4), pm: (map(select(.in_top16_mid) | (.a | log)) | add | exp | r4), pe: (map(select(.in_top16_edge) | (.a | log)) | add | exp | r4)}) | {slates: ., mid_minus_edge: (map(.hm - .he) | tt), mid_minus_model: (map(.hm - .hc) | tt), mid_minus_expected: (map(.hm - .em) | tt), edge_minus_expected: (map(.he - .ee) | tt), ret_mid: (map(if .hm == 16 then (10 / .pm) else 0 end) | add | r4), ret_edge: (map(if .he == 16 then (10 / .pe) else 0 end) | add | r4), staked: (length * 10)}
```

Fifteen slates. Hits per 16-leg slip, mid / model / edge: Dec 8 16/13/12; Dec 9 16/15/12; Dec 10 15/16/14; Dec 11 16/14/12; Dec 12 16/14/9; Dec 13 16/15/9; Dec 16 16/14/12; Dec 17 16/16/11; Dec 18 15/15/12; Dec 19 16/16/12; Dec 21 16/16/14; Dec 22 15/13/13; Dec 23 15/15/14; Dec 25 16/16/15; Dec 26 15/15/16.

- mid − edge: mean 3.2 hits per slip, SD 2.2424, t 5.53.
- mid − model: mean 0.8, SD 1.1464, t 2.70.
- mid slip hits − sum of its mids: mean +0.0253, t 0.20.
- edge slip hits − sum of its mids: mean −0.3027, t −0.76.
- $10 per slip paid at the product of posted asks on a perfect slip: mid $125.06 on $150 staked; edge $46.79 on $150 (one perfect slip, Dec 26).

## 7. MLB home side at the close, `jq -s -c` on `R/CLA-113_scripts/games_mlb.jsonl`

```
def r4: (. * 10000 | round) / 10000; map(select(.pc != null and .hw != null)) | (group_by(.fk) | map({n: length, s: (map(.hw - .pc) | add)})) as $D | (length) as $n | ((map(.hw - .pc) | add) / $n) as $mu | {n: $n, months: ($D | length), home_win: ((map(.hw) | add) / $n | r4), home_close: ((map(.pc) | add) / $n | r4), resid_pp: ($mu * 100 | r4), se_pp: ((($D | map((.s - .n * $mu) * (.s - .n * $mu)) | add) | sqrt) / $n * 100 | r4)}
```

10,453 games in 33 months: home win 0.5343, home closing probability 0.5331, residual +0.12 pp (month-clustered SE 0.47).

## 8. Ticket-audit aggregate, `jq -s -c` on `S/g_ticket_audit_replay.jsonl`

```
def r4: (. * 10000 | round) / 10000; def agg: {tickets: length, dates: (map(.slate_date) | unique | length), legs: (map(.n_legs) | add), exp_miss: (map(.exp_miss_ask) | add | r4), misses: (map(.misses) | add), all_hit: (map(select(.misses == 0)) | length), sum_p_all: (map(.p_all_ask) | add | r4), std_yes: (map(.n_std_yes) | add), prot_yes: (map(.n_prot_yes) | add), excl: (map(.n_excluded_sport) | add)}; {all: agg, flagged: (map(select(.flagged)) | agg), clean: (map(select(.flagged | not)) | agg), h1_flagged: (map(select(.flagged and .slate_date < "2026-12-14")) | agg), h2_flagged: (map(select(.flagged and .slate_date >= "2026-12-14")) | agg), h1_clean: (map(select((.flagged | not) and .slate_date < "2026-12-14")) | agg), h2_clean: (map(select((.flagged | not) and .slate_date >= "2026-12-14")) | agg), dmin: (map(.slate_date) | min), dmax: (map(.slate_date) | max)}
```

| Group | Tickets | Dates | Ticket-legs | Expected misses at ask | Actual misses | All-hit tickets | Sum of product of asks | STD_YES legs | PROT_YES legs | Excluded-sport legs |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 177 | 16 | 6,445 | 855.16 | 939 | 1 | 6.5394 | 1,352 | 660 | 1,041 |
| flagged | 71 | 6 | 2,264 | 352.59 | 376 | 0 | 1.2600 | 778 | 39 | 689 |
| clean | 106 | 15 | 4,181 | 502.57 | 563 | 1 | 5.2794 | 574 | 621 | 352 |
| flagged, before Dec 14 | 54 | 4 | 1,621 | 265.10 | 297 | 0 | 1.0871 | 639 | 0 | 672 |
| flagged, Dec 14 on | 17 | 2 | 643 | 87.49 | 79 | 0 | 0.1729 | 139 | 39 | 17 |
| clean, before Dec 14 | 38 | 8 | 1,212 | 145.44 | 149 | 1 | 3.3078 | 264 | 0 | 223 |
| clean, Dec 14 on | 68 | 7 | 2,969 | 357.13 | 414 | 0 | 1.9716 | 310 | 621 | 129 |

Slates run 2026-12-01 to 2026-12-25. Tickets share legs, so the ticket-leg counts are not independent results.

## 9. Dec 27 seed summary, `jq -s -c` on `S/shadow_legs_2026-12-27.jsonl`

```
def r4: (. * 10000 | round) / 10000; {n: length, top_mid: (map(select(.in_top16_mid)) | {n: length, games: (map(.event_id) | unique | length), players: (map(.player) | unique | length), cap: .[0].slip_cap_mid, cls: (group_by(.leg_class) | map({k: .[0].leg_class, n: length})), sp: (group_by(.sport) | map({k: .[0].sport, n: length})), meanmid: ((map(.mid) | add) / length | r4), minmid: (map(.mid) | min), p_all_mid: (map(.mid | log) | add | exp | r4), p_all_ask: (map(.ask | log) | add | exp | r4), exp_miss: (map(1 - .mid) | add | r4)}), top_edge: (map(select(.in_top16_edge)) | {n: length, meanmid: ((map(.mid) | add) / length | r4), p_all_mid: (map(.mid | log) | add | exp | r4), exp_miss: (map(1 - .mid) | add | r4)}), overlap: (map(select(.in_top16_mid and .in_top16_edge)) | length), high: (map(select(.alert_label == "MODEL_HIGH") | {leg_id, ask, mid, cal_p}))}
```

1,310 ungraded rows (1,305 AGREE, 3 MODEL_HIGH, 2 NO_TIGHT_QUOTE; 861 NO_PROP, 449 STD_YES; 19 games; no quote at or after tip). Mid slip: 16 legs, 16 games, 16 players, cap 1, 13 NO_PROP and 3 STD_YES, 12 NBA and 4 NHL, mean mid 0.9597, lowest mid 0.935, product of mids 0.5171, product of asks 0.6199, expected misses 0.645. Edge slip: mean mid 0.8994, product of mids 0.1831, expected misses 1.61. The two slips share no leg. Latest quote in the mid slip: 2026-12-27T17:05:52Z.
