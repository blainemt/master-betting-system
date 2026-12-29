# CLA-565 scripts: cross-sport transfer of "Niche Models & Reverse-Engineered Sharp Accounts"

Run from `/workspace/master-betting`. Every number in the report came from the single-line `jq` programs below. `python3` needed approval in this runner and was not used. No database was opened. Every input row is dated before 2026-12-27, so the Dec 27+ holdout stays sealed. No new extract files were written; all inputs are panels saved by earlier briefs:

| Input | Rows | Built by |
|---|---|---|
| `research/claude_architect/reports/CLA-113_scripts/games_{mlb,ncaab,ncaaf,nhl,nba,nfl}.jsonl` | 16,734 games | CLA-113. No-vig home `po` (open) and `pc` (close), `hw`. NBA and NFL rows have no moneyline |
| `data/raw/nfl_games.csv` | nflverse 1999–2026 | Closing moneylines in columns 24/25, `result` in column 12 |
| `research/claude_architect/reports/CLA-185_scripts/featx.jsonl` | 32,368 tracked Kalshi legs (NBA/NCAAB/NHL, Dec 3–26) | CLA-185. First and last quote, `amin`, result |
| `research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl` | Placed Kalshi contracts, all sports | CLA-057 |
| `research/claude_architect/reports/CLA-284_scripts/stages/joined.jsonl` | 17,742 Kalshi NBA/NHL prop legs + sportsbook open/close fair | CLA-284 |
| `research/claude_architect/reports/CLA-194_scripts/ncaab_bk.jsonl` | 13,094 NCAAB tracked legs + DraftKings open/close fair | CLA-194 |

Short names used in the commands below: `R = research/claude_architect/reports`. Write paths out in full when pasting, because the runner refuses shell variables.

## P1. Book open-to-close move continuation and favourite calibration (report §3.1)

```
cat R/CLA-113_scripts/games_*.jsonl | jq -s -c 'def r1: (.*1000|round)/10; def r5: (.*100000|round)/100000; map(select(.po != null and .pc != null and .hw != null and .d < "2026-12-27")) | group_by(.sp) | map(. as $G | ($G|length) as $n | ($G|map(select(((.pc - .po)|fabs) > 0.0001))|length) as $nm | ($G|map(.pc - .po)) as $x | ($G|map(.hw - .pc)) as $e | ($x|add/$n) as $mx | ($e|add/$n) as $me | ([range(0;$n)] | map(($x[.] - $mx)*($e[.] - $me)) | add) as $sxy | ($x|map((. - $mx)*(. - $mx))|add) as $sxx | (if $sxx > 0 then $sxy/$sxx else null end) as $b | ($G|map(if .pc >= 0.5 then {p: .pc, po: .po, y: .hw} else {p: (1 - .pc), po: (1 - .po), y: (1 - .hw)} end)) as $F | ($F|map(select(.p >= 0.80))) as $H | ($F|map(select(.p >= 0.70 and .p < 0.80))) as $M | {sp: $G[0].sp, n: $n, moved: $nm, yrs: [($G|map(.d)|min), ($G|map(.d)|max)], brier_open: ($G|map((.hw - .po)*(.hw - .po))|add/$n|r5), brier_close: ($G|map((.hw - .pc)*(.hw - .pc))|add/$n|r5), cont_slope: (if $b then ($b*1000|round/1000) else null end), se_slope: (if $sxx > 0 then ((($e|map((. - $me)*(. - $me))|add)/($n-2)/$sxx)|sqrt*1000|round/1000) else null end), fav70_80: {n: ($M|length), hit: ($M|map(.y)|add/($M|length)|r1), p: ($M|map(.p)|add/($M|length)|r1)}, fav80: {n: ($H|length), hit: (if ($H|length) > 0 then ($H|map(.y)|add/($H|length)|r1) else null end), p: (if ($H|length) > 0 then ($H|map(.p)|add/($H|length)|r1) else null end), se: (if ($H|length) > 0 then (($H|map(.p*(1-.p))|add|sqrt)/($H|length)|r1) else null end)}}) | .[]'
```

Check values: MLB 10,453 games, slope −0.153 (SE 0.196); NCAAB 2,065, −0.050 (0.249), fav 80%+ 820 games hit 93.5 vs 91.4; NCAAF 305, −0.451 (0.322); NHL 139, +1.579 (1.819). The slope SE is the plain OLS SE (no clustering).

## P2. NFL closing moneyline favourite calibration, proportional and power devig (report §3.1)

```
jq -R -s -c 'def r1: (.*1000|round)/10; def imp($m): if $m < 0 then ((0-$m)/((0-$m)+100)) else (100/($m+100)) end; def pw($a; $b): reduce range(0;50) as $i ({lo: 1, hi: 3}; ((.lo+.hi)/2) as $k | if (pow($a;$k) + pow($b;$k)) > 1 then .lo = $k else .hi = $k end) | ((.lo+.hi)/2) as $k | pow($a;$k); split("\n") | .[1:] | map(split(",")) | map(select(length > 26 and .[24] != "" and .[25] != "" and .[12] != "" and .[12] != "0" and .[4] < "2026-12-27")) | map({d: .[4], am: (.[24]|tonumber), hm: (.[25]|tonumber), hw: (if (.[12]|tonumber) > 0 then 1 else 0 end)}) | map(imp(.hm) as $qh | imp(.am) as $qa | (if $qh >= $qa then {q1: $qh, q2: $qa, y: .hw} else {q1: $qa, q2: $qh, y: (1 - .hw)} end) + {d}) | map(. + {pro: (.q1/(.q1+.q2)), pow: pw(.q1; .q2)}) | . as $F | [[0.5,0.6],[0.6,0.7],[0.7,0.8],[0.8,0.85],[0.85,0.9],[0.9,1.01]] | map(. as $b | ($F|map(select(.pro >= $b[0] and .pro < $b[1]))) as $H | ($H|length) as $n | {band: $b[0], n: $n, hit: ($H|map(.y)|add/$n|r1), pro: ($H|map(.pro)|add/$n|r1), pow: ($H|map(.pow)|add/$n|r1), se: (($H|map(.pro*(1-.pro))|add|sqrt)/$n|r1), yrs: [($H|map(.d)|min), ($H|map(.d)|max)], post2020: ($H|map(select(.d >= "2020-01-01")) | {n: length, hit: (if length > 0 then (map(.y)|add/length|r1) else null end), pro: (if length > 0 then (map(.pro)|add/length|r1) else null end)})}) | .[]' data/raw/nfl_games.csv
```

Check values: band 0.85, 225 games, hit 90.2, proportional 87.2, power 88.9, SE 2.2; band 0.80, 349 games, hit 81.4, proportional 82.2, power 83.6.

## P3. Kalshi quote-move continuation (follow the move) by sport (report §3.2)

```
jq -s -c 'def r1: (.*1000|round)/10; def cse(f): (group_by(.d) | map(map(f)|add)) as $s | length as $n | ($s|length) as $D | (if $D > 1 then ((($s|map(.*.)|add) * $D / ($D - 1)) | sqrt) / $n else null end); map(select(.a != null and .b != null and .fa != null and .fmid != null and .y != null and (.a - .b) <= 0.05 and .d < "2026-12-27" and .mid >= 0.5)) | map(. + {mv: (.mid - .fmid)}) | map(. + {mb: (if .mv >= 0.03 then "up3" elif .mv <= -0.03 then "dn3" else "flat" end)}) | group_by([.s, .mb]) | map((map(.y - .mid)|add/length) as $mu | (map(.y - .fmid)|add/length) as $mf | {s: .[0].s, mb: .[0].mb, n: length, D: (map(.d)|unique|length), hit: (map(.y)|add/length|r1), fmid: (map(.fmid)|add/length|r1), lmid: (map(.mid)|add/length|r1), v_last: ($mu|r1), se: (cse(.y - .mid - $mu)|r1), v_first: ($mf|r1)}) | .[]' R/CLA-185_scripts/featx.jsonl
```

Check value: `{"s":"ncaab","mb":"up3","n":5121,"D":19,"hit":87.5,"fmid":71.5,"lmid":87,"v_last":0.5,"se":0.5,"v_first":16.1}`.

## P4. Shadow probe-then-maker fill by sport and side (report §3.3)

Rest one cent above the first bid (first bid = 2 × first mid − first ask); filled if the minimum ask seen reaches the resting price.

```
jq -s -c 'def r1: (.*1000|round)/10; def cse(f): (group_by(.d) | map(map(f)|add)) as $s | length as $n | ($s|length) as $D | (if $D > 1 then ((($s|map(.*.)|add) * $D / ($D - 1)) | sqrt) / $n else null end); map(select(.a != null and .b != null and .fa != null and .fmid != null and .amin != null and .y != null and (.a - .b) <= 0.05 and .d < "2026-12-27" and .fa >= 0.80 and .fa < 0.99)) | map((2*.fmid - .fa) as $fb | . + {fb: $fb, rest: ($fb + 0.01)} | . + {fill: (if .rest < .fa and .amin <= .rest then 1 else 0 end)}) | group_by([.s, .sd, .fill]) | map((map(.y - .mid)|add/length) as $mu | {s: .[0].s, sd: .[0].sd, fill: .[0].fill, n: length, hit: (map(.y)|add/length|r1), fa: (map(.fa)|add/length|r1), rest: (map(.rest)|add/length|r1), lmid: (map(.mid)|add/length|r1), v_entry: ((map(.y - (if .fill == 1 then .rest else .fa end))|add/length)|r1), v_last: ($mu|r1), se: (cse(.y - .mid - $mu)|r1)}) | .[]' R/CLA-185_scripts/featx.jsonl
```

Check value: `{"s":"nba","sd":"yes","fill":1,"n":544,"hit":82.2,"fa":87.6,"rest":85.8,"lmid":85,"v_entry":-3.6,"v_last":-2.9,"se":1.6}`.

P4b (split halves, filled legs only): same filter, then `map(select(.fill == 1)) | group_by([.s, .sd, .h])` with `h` = `h1` through Dec 14, `h2` after. Check value: NBA YES floors h1 267 legs −3.1 (SE 2.8), h2 277 legs −2.6 (SE 1.7).

## P5. Walk-forward binned recalibration of the mid (isotonic-lite) by sport (report §3.4)

Twenty bins of width 0.05 on the last mid; the offset of a bin is the sum of (result − mid) on earlier dates over (count + 200); the first three dates of each sport only train.

```
jq -s -c 'def r5: (.*100000|round)/100000; def r1: (.*1000|round)/10; def bn: ((.mid * 20)|floor); map(select(.a != null and .b != null and .y != null and (.a - .b) <= 0.05 and .d < "2026-12-27" and .mid >= 0.5 and .mid < 0.995)) | group_by(.s) | map(.[0].s as $sp | sort_by(.d) | group_by(.d) as $D | (reduce $D[] as $day ({st: {}, out: [], i: 0}; .st as $st | .out += (if .i >= 3 then [$day[] | (bn|tostring) as $k | ($st[$k] // {r: 0, n: 0}) as $c | . + {p: ((.mid + $c.r/($c.n + 200)) | if . > 0.995 then 0.995 elif . < 0.01 then 0.01 else . end)}] else [] end) | .st = (reduce $day[] as $l (.st; ($l|bn|tostring) as $k | .[$k].r = ((.[$k].r // 0) + $l.y - $l.mid) | .[$k].n = ((.[$k].n // 0) + 1))) | .i += 1) | .out) as $O | ($O|length) as $n | ($O|map(((.y - .p)*(.y - .p)) - ((.y - .mid)*(.y - .mid)))|add/$n) as $dm | {sp: $sp, n: $n, D: ($O|map(.d)|unique|length), hit: ($O|map(.y)|add/$n|r1), brier_mid: ($O|map((.y - .mid)*(.y - .mid))|add/$n|r5), brier_bin: ($O|map((.y - .p)*(.y - .p))|add/$n|r5), diff: ($dm|r5), se: (($O|group_by(.d)|map(map(((.y - .p)*(.y - .p)) - ((.y - .mid)*(.y - .mid)) - $dm)|add)|map(.*.)|add|sqrt)/$n|r5), ge85: ($O|map(select(.mid >= 0.85)) | {n: length, hit: (map(.y)|add/length|r1), mid: (map(.mid)|add/length|r1), p: (map(.p)|add/length|r1)})}) | .[]' R/CLA-185_scripts/featx.jsonl
```

Check values: NBA 13,482 legs, Brier 0.13273 (mid) vs 0.13280 (binned), diff +0.00008 (SE 0.00005); NCAAB 9,905, +0.00000 (0.00007); NHL 1,773, +0.00017 (0.00029).

## P6. Placed contracts: 50–70c zone, under 30c, and side at 80c+ by sport (report §3.5)

```
jq -s -c 'def r1: (.*1000|round)/10; def cse: (map(.y - .ask)|add/length) as $mu | (group_by(.date)|map(map(.y - .ask - $mu)|add)) as $s | ($s|length) as $D | (if $D > 1 then ((($s|map(.*.)|add) * $D / ($D - 1))|sqrt)/length else null end); def summ: {n: length, D: (map(.date)|unique|length), hit: (map(.y)|add/length|r1), ask: (map(.ask)|add/length|r1), gap: ((map(.y - .ask)|add/length)|r1), se: (cse|if . then r1 else null end)}; map(select(.ask != null and .ask > 0 and .ask < 1 and .date < "2026-12-27")) | map(. + {sp: (if .sport == "cbb" then "ncaab" elif .sport == "cfb" then "ncaaf" else .sport end)}) | . as $A | {zone5070: ($A|map(select(.ask >= 0.5 and .ask < 0.7))|group_by(.sp)|map({sp: .[0].sp} + summ)), zone5070_all: ($A|map(select(.ask >= 0.5 and .ask < 0.7))|summ), lt30: ($A|map(select(.ask < 0.3))|summ), side80: ($A|map(select(.ask >= 0.8))|group_by([.sp, .side])|map({sp: .[0].sp, sd: .[0].side} + summ)|map(select(.n >= 20)))}' R/CLA-057_scripts/dataset_a_dedup.jsonl
```

Check values: 50–70c all sports 469 contracts, hit 64.0 vs ask 61.5, +2.5 (SE 2.1); NFL YES 80c+ 141, −5.2 (SE 3.2); NCAAB YES 80c+ 235, −5.1 (SE 2.0).

A finer sport × side × band table was also run; its SE column was uncentred (sum of daily residual sums, mean not removed), so the report quotes only the P6 numbers above.

## P7. Swisstony rule (book fair − ask ≥ 3 pp) on NBA and NHL props, open and close book (report §3.6)

```
jq -s -c 'def r1: (.*1000|round)/10; def r5: (.*100000|round)/100000; def cse: (map(.y - .a)|add/length) as $mu | (group_by(.d)|map(map(.y - .a - $mu)|add)) as $s | ($s|length) as $D | (if $D > 1 then ((($s|map(.*.)|add) * $D / ($D - 1))|sqrt)/length else null end); def summ: if length == 0 then {n: 0} else {n: length, D: (map(.d)|unique|length), hit: (map(.y)|add/length|r1), ask: (map(.a)|add/length|r1), bk: (map(.bk)|add/length|r1), v_ask: (map(.y - .a)|add/length|r1), se: (cse|if . then r1 else null end)} end; map(select(.a != null and .b != null and .y != null and .w <= 0.0501 and (.amb|not) and .d < "2026-12-27")) | . as $A | ["bo", "bc"] | map(. as $k | ($A|map(select(.[$k] != null and .[$k].p != null)) | map(. + {bk: .[$k].p})) as $J | {book: $k, by_sport: ($J|group_by(.s)|map(.[0].s as $sp | {sp: $sp, n: length, brier_mid: (map((.y - .mid)*(.y - .mid))|add/length|r5), brier_book: (map((.y - .bk)*(.y - .bk))|add/length|r5), buy3: (map(select(.bk - .a >= 0.03))|summ), buy3_85: (map(select(.bk - .a >= 0.03 and .a >= 0.85))|summ), fade3_85: (map(select(.a - .bk >= 0.03 and .a >= 0.85))|summ)}))}) | .[]' R/CLA-284_scripts/stages/joined.jsonl
```

Check values: NBA close 7,780 legs, Brier mid 0.13047 vs book 0.13116; buy3 611 legs +3.6 (SE 1.6); NHL close 146 legs, no buy3 legs.

## P8. As-of version: open book vs FIRST Kalshi quote (report §3.7)

NBA props:
```
jq -s -c 'def r1: (.*1000|round)/10; def cse(f): (map(f)|add/length) as $mu | (group_by(.d)|map(map(f - $mu)|add)) as $s | ($s|length) as $D | (if $D > 1 then ((($s|map(.*.)|add) * $D / ($D - 1))|sqrt)/length else null end); def summ: if length == 0 then {n: 0} else {n: length, D: (map(.d)|unique|length), hit: (map(.y)|add/length|r1), fa: (map(.fa)|add/length|r1), fmid: (map(.fmid)|add/length|r1), lmid: (map(.mid)|add/length|r1), bo: (map(.bk)|add/length|r1), v_fa: (map(.y - .fa)|add/length|r1), se_fa: (cse(.y - .fa)|if . then r1 else null end), move: (map(.mid - .fmid)|add/length|r1)} end; map(select(.fa != null and .fmid != null and .y != null and (.amb|not) and .bo != null and .bo.p != null and .bo.snap != null and .d < "2026-12-27")) | map(. + {bk: .bo.p, gp: (.bo.p - .fmid)}) | {n: length, all: summ, gap_ge3: (map(select(.gp >= 0.03))|summ), gap_le_m3: (map(select(.gp <= -0.03))|summ), mid: (map(select(.gp > -0.03 and .gp < 0.03))|summ)}' R/CLA-284_scripts/stages/joined.jsonl
```
Check values: 561 legs; gap ≥ 3: 39 legs, +15.5 vs first ask (SE 11.6).

NCAAB game lines (first quote within 5c wide):
```
jq -s -c 'def r1: (.*1000|round)/10; def cse(f): (map(f)|add/length) as $mu | (group_by(.d)|map(map(f - $mu)|add)) as $s | ($s|length) as $D | (if $D > 1 then ((($s|map(.*.)|add) * $D / ($D - 1))|sqrt)/length else null end); def summ: if length == 0 then {n: 0} else {n: length, D: (map(.d)|unique|length), hit: (map(.y)|add/length|r1), fa: (map(.fa)|add/length|r1), fmid: (map(.fmid)|add/length|r1), lmid: (map(.mid)|add/length|r1), bo: (map(.pbo)|add/length|r1), v_fa: (map(.y - .fa)|add/length|r1), se_fa: (cse(.y - .fa)|if . then r1 else null end), v_lmid: (map(.y - .mid)|add/length|r1), se_l: (cse(.y - .mid)|if . then r1 else null end), move: (map(.mid - .fmid)|add/length|r1)} end; map(select(.fa != null and .fmid != null and .y != null and .pbo != null and .d < "2026-12-27" and (.fa - (2*.fmid - .fa)) <= 0.05)) | map(. + {gp: (.pbo - .fmid)}) | {n: length, by_c: (group_by(.c)|map({c: .[0].c, ge3: (map(select(.gp >= 0.03))|summ), le_m3: (map(select(.gp <= -0.03))|summ), rest: (map(select(.gp > -0.03 and .gp < 0.03))|summ)})), fa85_ge3: (map(select(.fa >= 0.85 and .gp >= 0.03))|summ), fa85_rest: (map(select(.fa >= 0.85 and .gp < 0.03))|summ)}' R/CLA-194_scripts/ncaab_bk.jsonl
```
Check values: 2,149 legs; totals with book ≥ 3 below Kalshi: 166 legs, +7.2 vs first ask (SE 2.4); first ask 85c+ with book ≥ 3 above: 52 legs, +0.1 (SE 2.1).

P8b (NCAAB totals split halves): same filter with `.c == "tot"`, value against the first mid, `h1` through Dec 14. Check values: book ≥ 3 below, h1 47 legs +4.6 (SE 6.6), h2 119 legs +10.0 (SE 1.6); book ≥ 3 above, h1 −2.4, h2 +14.6; agreeing legs h1 −5.8, h2 −0.8; YES side carries 151 of 166.

## Multiple-testing count

About 95 cells were read across P1–P8 (P1 4 slopes + 8 bands; P2 6 bands; P3 9; P4 11 + 10; P5 3; P6 34 + 16; P7 12; P8 3 + 9 + 2 + 6). Under the null, the expected largest |z| among 95 independent cells is about 2.9, so no single cell here clears the bar.

## Prototype

`cla565_sharp_transfer_shadow.py` writes the `cla565.sharp_transfer_shadow.v1` rows described in the report §5. It has **never been executed** (python3 needed approval). Its `--selftest` must reproduce the P4 NBA YES-floor filled-leg check value (544 legs, 82.2% hit, −2.9 pp against the last mid) from `featx.jsonl` before any other output is trusted.
