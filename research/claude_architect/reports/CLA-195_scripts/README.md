# CLA-195 scripts — reverse-engineered top-trader rules

Everything in the report was computed with single-line `jq` programs (Python and DuckDB are refused in the parallel runner). No new data extracts were written; the programs read panels saved by earlier briefs. Paths are relative to `research/claude_architect/reports/`. Run from the repository root with the path prefix added.

`cla195_top_trader_shadow.py` is a prototype that has **never been executed**. Its `--selftest` must reproduce P8 below before anything else is trusted.

Shared helper used in several programs (date-clustered standard error of a residual that has already had its mean removed):

```
def cse(f): (group_by(.d) | map(map(f)|add)) as $s | length as $n | ($s|length) as $D | (if $D > 1 then ((($s|map(.*.)|add) * $D / ($D - 1)) | sqrt) / $n else null end);
```

## P1. Price-band table by side (report 4.1)

```
cat CLA-174_scripts/panel_ft.jsonl CLA-174_scripts/panel_dec26.jsonl | jq -s -c 'def band: (if .a < 0.10 then "00-10" elif .a < 0.30 then "10-30" elif .a < 0.50 then "30-50" elif .a < 0.60 then "50-60" elif .a < 0.70 then "60-70" elif .a < 0.80 then "70-80" elif .a < 0.90 then "80-90" elif .a < 0.95 then "90-95" elif .a < 0.98 then "95-98" else "98+" end); map(select(.a != null and .b != null and .y != null and (.a - .b) <= 0.05)) | group_by([.sd, band]) | map({sd: .[0].sd, band: (.[0]|band), n: length, hit: ((map(.y)|add)/length*1000|round/10), ask: ((map(.a)|add)/length*1000|round/10), bid: ((map(.b)|add)/length*1000|round/10), taker_pp: (((map(.y)|add)-(map(.a)|add))/length*1000|round/10), maker_pp: (((map(.y)|add)-(map(.b)|add))/length*1000|round/10), roi_taker_pct: (((map(.y/.a)|add)/length - 1)*1000|round/10)}) | .[]'
```

Check values: 29,766 tight legs (NBA 14,505; NCAAB 12,892; NHL 2,369). NO 90–95c: 4,171 legs, hit 91.8, ask 92.0. YES 98c+: 349 legs, hit 99.1.

## P2. Mirrored longshot table (report 4.2)

```
cat CLA-174_scripts/panel_ft.jsonl CLA-174_scripts/panel_dec26.jsonl | jq -s -c 'def cse(f): (group_by(.d) | map(map(f)|add)) as $s | length as $n | ($s|length) as $D | (if $D > 1 then ((($s|map(.*.)|add) * $D / ($D - 1)) | sqrt) / $n else null end); def r1: (.*1000|round)/10; def r2: (.*10000|round)/100; def cb: if .cm < 0.03 then "a_1-3c" elif .cm < 0.07 then "b_3-7c" elif .cm < 0.10 then "c_7-10c" elif .cm < 0.20 then "d_10-20c" elif .cm < 0.30 then "e_20-30c" else "f_30-50c" end; map(select(.a != null and .b != null and (.a - .b) <= 0.05 and ((.a + .b)/2) >= 0.5) | {d, sp, ls: (if .sd == "no" then "yes_longshot" else "no_longshot" end), w: (1 - .y), cm: (1 - ((.a + .b)/2)), ct: (1 - .b), cmk: (1 - .a)}) | group_by([.ls, cb]) | map((map(.w - .cm)|add/length) as $mu | {ls: .[0].ls, band: (.[0]|cb), n: length, win: (map(.w)|add/length|r2), mid: (map(.cm)|add/length|r2), taker_px: (map(.ct)|add/length|r2), maker_px: (map(.cmk)|add/length|r2), v_mid: ($mu|r2), se: (cse(.w - .cm - $mu)|r2), taker_roi_pct: (((map(.w)|add) / (map(.ct)|add) - 1)|r1), maker_roi_pct: (((map(.w)|add) / (map(.cmk)|add) - 1)|r1)}) | .[]'
```

Check values: 29,441 rows. YES longshot 3–7c: 3,264 legs, win 4.69, mid 4.72, SE 0.33.

## P3. Sport, zone, side, window table (report 4.1 and 4.3)

Same input. Windows: `1train` through Dec 14, `2test` Dec 15–25, `3hold` Dec 26. Output columns: sport, zone, side, window, legs, dates, hit, ask, bid, against ask, against mid, SE.

```
... | jq -s -c '<cse> def r1: (.*1000|round)/10; def win: if .d <= "2026-12-14" then "1train" elif .d <= "2026-12-25" then "2test" else "3hold" end; def zone: if .a >= 0.9 then "90+" elif .a >= 0.7 then "70-90" elif .a >= 0.5 then "50-70" else "lt50" end; map(select(.a != null and .b != null and (.a - .b) <= 0.05) | . + {m: ((.a + .b)/2)}) | map(select(.a >= 0.5)) | group_by([.sp, zone, .sd, win]) | map((map(.y - .m)|add/length) as $mu | [.[0].sp, (.[0]|zone), .[0].sd, (.[0]|win), length, (map(.d)|unique|length), ((map(.y)|add)/length|r1), ((map(.a)|add)/length|r1), ((map(.b)|add)/length|r1), ((map(.y - .a)|add)/length|r1), ($mu|r1), (cse(.y - .m - $mu) | if . then r1 else null end)]) | .[]'
```

Check value: `["nba","90+","no","2test",1653,7,93.9,93.8,91.9,0,1,0.7]`.

## P4. Walk-forward side offset against the mid (report 4.3)

First three slates of each sport only train. Offset for a side = sum of (result − mid) on earlier slates / (count + 200).

```
cat CLA-174_scripts/panel_ft.jsonl CLA-174_scripts/panel_dec26.jsonl | jq -s -c 'def r1: (.*1000|round)/10; def r5: (.*100000|round)/100000; map(select(.a != null and .b != null and .a >= 0.9 and (.a - .b) <= 0.05) | . + {m: ((.a + .b)/2)}) | group_by(.sp)[] | .[0].sp as $sp | (sort_by(.d) | group_by(.d)) as $D | [foreach $D[] as $day ({s: {yes: {r: 0, n: 0}, no: {r: 0, n: 0}}, out: [], i: 0}; .s as $s | .out = (if .i >= 3 then [$day[] | . + {dl: ($s[.sd].r / ($s[.sd].n + 200))} | . + {p: (.m + .dl | if . > 0.995 then 0.995 elif . < 0.01 then 0.01 else . end)}] else [] end) | .s = (reduce $day[] as $l (.s; .[$l.sd].r += ($l.y - $l.m) | .[$l.sd].n += 1)) | .i += 1; .out[])] | (map(((.y - .p)*(.y - .p)) - ((.y - .m)*(.y - .m)))|add/length) as $dm | {sp: $sp, n: length, D: (map(.d)|unique|length), brier_mid: (map((.y - .m)*(.y - .m))|add/length|r5), brier_side: (map((.y - .p)*(.y - .p))|add/length|r5), diff: ($dm|r5), se: ((group_by(.d) | map(map(((.y - .p)*(.y - .p)) - ((.y - .m)*(.y - .m)) - $dm)|add) | map(.*.)|add|sqrt) / length | r5)}'
```

Check values: NBA 4,128 legs, 0.06689 against 0.06694; NCAAB 4,809 legs, 0.05345 against 0.05355. The NHL group has no YES legs at 90c+, so any `min`/`max` over YES offsets returns null; the report's NHL row was run on NO legs only (513 legs, 0.06388 against 0.06400).

## P5. NCAAB moneyline, book minus Kalshi (report 4.4)

Join `CLA-113_scripts/games_ncaab.jsonl` (has `hw`, `pc` = no-vig home close, `po` = open) to moneyline rows of `CLA-090_scripts/legs_fl.jsonl` on `gid`. Team side: strip `^KXNCAAMBGAME-[0-9]{2}[A-Z]{3}[0-9]{2}` from `.e`; the ticker suffix is home if the remainder ends with it, away if it starts with it. Book probability = `pc` (home) or `1 − pc` (away), flipped for NO legs. Moneyline rows carry no `d` field, so use `.tip[0:10]` if a clustered error is wanted.

Check values: 381 joined legs, orientation agrees with the result on 98.2%, Brier mid 0.1418, book 0.1468, 4 legs with edge of 3+ pp.

## P6. NCAAB spreads, book minus Kalshi (report 4.4)

Residual pool: `hm + sc` for games dated before 2026-12-03 (1,417 games). Team code is the ticker suffix with trailing digits removed.

```
cat CLA-113_scripts/games_ncaab.jsonl CLA-090_scripts/legs_fl.jsonl | jq -c -n '<cse> def cl($S; $x): ($S | bsearch($x - 0.000001)) as $i | if $i < 0 then (0 - 1 - $i) else $i end; reduce inputs as $r ({g: {}, legs: []}; if ($r|has("hw")) then .g[$r.g] = $r elif ($r.m == "spread") then .legs += [$r] else . end) | .g as $g | ([$g[] | select(.d < "2026-12-03" and .hm != null and .sc != null) | (.hm + .sc)] | sort) as $S | ($S|length) as $NS | [.legs[] | . as $l | $g[$l.gid] as $gm | select($gm != null and $gm.sc != null and $l.la != null and $l.lm != null and $l.thr != null) | ($l.e | sub("^KXNCAAMBSPREAD-[0-9]{2}[A-Z]{3}[0-9]{2}"; "")) as $ev | ($l.tk | split("-") | last | sub("[0-9]+$"; "")) as $code | (if ($ev|endswith($code)) and (($ev|startswith($code))|not) then "h" elif ($ev|startswith($code)) and (($ev|endswith($code))|not) then "a" else null end) as $ha | select($ha != null) | (if $ha == "h" then (1 - (cl($S; $l.thr + $gm.sc + 0.000002) / $NS)) else (cl($S; $gm.sc - $l.thr) / $NS) end) as $py | {d: $l.tip[0:10], sd: $l.sd, a: $l.la, m: $l.lm, y: $l.hit, bk: (if $l.sd == "yes" then $py else 1 - $py end)}] | <bucket summaries on (.bk - .a)>'
```

Check values: 5,350 legs; all: hit 84.7, ask 85.3, mid 84.4, book 84.2, Brier 0.1096 against 0.1118; edge ≥ 0.03: 317 legs, hit 67.8, ask 70.7, book 76.7.

## P7. NCAAB totals, book minus Kalshi (report 4.4)

`CLA-119_scripts/kal_tot2.jsonl`; book probability is `ptab`, ask `la`, mid `lm`, result `hit`, distance `off`. Buckets on `ptab − la`. Check values: 6,137 legs; edge ≥ 0.03: 81 legs, hit 69.1, ask 73.4, book 77.6; ask ≥ 0.9 and book ≥ ask: 259 legs, hit 94.6, ask 92.3.

## P8. Tail totals at 25+ points, game-clustered (report 4.5)

```
cat CLA-119_scripts/kal_tot2.jsonl | jq -s -c 'def r1: (.*1000|round)/10; def gse(f): (group_by(.gid) | map(map(f)|add)) as $s | length as $n | ($s|length) as $G | ((($s|map(.*.)|add) * $G / ($G - 1)) | sqrt) / $n; def summ: (map(.hit - .la)|add/length) as $mu | {legs: length, games: (map(.gid)|unique|length), hits: (map(.hit)|add), hit: (map(.hit)|add/length|r1), ask: (map(.la)|add/length|r1), v_ask: ($mu|r1), se_game: (gse(.hit - .la - $mu)|r1), one_per_game: (group_by(.gid) | map(min_by(.off|fabs)) | {n: length, hits: (map(.hit)|add), ask: (map(.la)|add/length|r1)})}; map(select(.ptab != null and .la != null and .lm != null and .hit != null and (.off|fabs) >= 25)) | {book_ge_ask: (map(select(.ptab >= .la))|summ), book_lt_ask: (map(select(.ptab < .la))|summ)}'
```

Check values: book ≥ ask 105 legs, 84 games, 103 hits, ask 94.2, +3.9 (SE 1.4), one per game 82 of 84; book < ask 685 legs, 361 games, 650 hits, ask 96.9, −2.0 (SE 1.2), one per game 342 of 361. Median Kalshi quote lead is 53 minutes before the tip.

## P9. Six-sport stale against refreshed tail legs (report 4.4)

`CLA-113_scripts/steam_legs.jsonl`, streamed with `jq -c -n 'reduce inputs …'`, keyed by sport, `p0 >= 0.9` and the bucket of `p1 − p0` (≥ 0.03, ≤ −0.03, between). Check value: NCAAB, `p0` 0.90+, refreshed 3+ pp higher: 615 legs, hit 95.9, stale 91.3.

## P10. Placed legs: stake, conviction, band (report 4.6, 4.7, 4.9)

`CLA-177_scripts/tl.jsonl`. Keep rows with `a != null`, `a < 0.995`, outcome `hit` or `miss`, sport in nba/nfl/nhl/cbb/cfb/mlb (13,139 ticket-legs). Unique legs: `group_by([.m, .s]) | map(.[0])` (7,670). Class: `*PROT` series = protected YES; side NO = ceiling; otherwise standard YES. Windows split at Dec 14. Check values: 528 tickets, $1,295.36, top 5% of tickets 29.9% of dollars; ticket-legs at 90c+ hit 91.5% dollar-weighted and equal-weighted against 92.9c; unique protected YES legs at 90–95c: 199 legs, 83.9% against 92.0c.

## P11. Sixteen legs, one per game, by side (report 4.3)

```
cat CLA-183_scripts/wf.jsonl | jq -s -c 'def r1: (.*1000|round)/10; def pick($flt; $nc): map(select(if $nc then .sp != "ncaab" else true end) | select(if $flt == "any" then true else .sd == $flt end)) | group_by(.d) | map((group_by(.g) | map(max_by(.m)) | sort_by(0 - .m) | .[0:16]) as $t | {d: .[0].d, k: ($t|length), h: ($t|map(.y)|add), mid: ($t|map(.m)|add)}) | {slates: length, legs: (map(.k)|add), hit: ((map(.h)|add) / (map(.k)|add) | r1), mean_mid: ((map(.mid)|add) / (map(.k)|add) | r1), perfect: (map(select(.h == .k))|length), misses: ((map(.k)|add) - (map(.h)|add))}; {all_sports: {any: pick("any"; false), no_only: pick("no"; false), yes_only: pick("yes"; false)}, ex_ncaab: {any: pick("any"; true), no_only: pick("no"; true), yes_only: pick("yes"; true)}}'
```

Check values: all sports, any side: 15 slates, 220 legs, 97.7%, 5 misses, 10 clean slates.

## P12. Dabble (report 4.8)

`CLA-088_scripts/legs_u.jsonl`, rows with `hit != null`. `q` is Dabble no-vig, `pe` the builder estimate, `pinn // book` the sharp number. Pass field accessors to helper functions as filters (`def summ(f)`), not as `$f` values, or jq stops with "Cannot index array". Check values: 565 legs with `q`; `q` 80%+: 99 legs, hit 91.9, mean 87.7; `pe − q >= 0.03`: 38 legs, hit 47.4.

## P13. RFQ observations (report 4.10)

`CLA-079_scripts/obs.jsonl`: 672 rows; 136 with two or more quotes (lists are sorted best first); median second-best over best 1.111; 116 of 117 fills with a quote list took the best; no ticker has two `src == "quote"` rows.

## Traps met in this run

- A jq object value of the form `key: (a - b)/60` fails to compile; wrap the whole expression in one more pair of parentheses.
- `legs_fl.jsonl` moneyline and spread rows have no `d`; a date-clustered error silently reports one cluster unless `.tip[0:10]` is used.
- The book close is later than the Kalshi quote in every book comparison here. Do not present P8 as a tradeable result.
