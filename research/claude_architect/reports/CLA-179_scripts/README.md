# CLA-179 scripts and extracts

Everything here was run as single-line inline `jq` from the repo root on Dec 27 2026, 1:17–1:40 AM PT. The runner refuses `python3` and `duckdb`, so no Python was executed. Nothing opens a database, parquet file or network resource. `R=research/claude_architect/reports`.

## Files

| File | Rows | What it is |
|---|---|---|
| `wf_plc.jsonl` | 3,179 | Placed unique settled Kalshi contracts at ask 0.90–0.99 (Oct 21 – Dec 26). Fields: `sp`, `sd`, `d`, `a` ask, `y` hit, `g` game, `t` ticker, `ser`, `cl` class letter, `cell` (`cl|sp`), `bp` blueprint class flag, `hold` (Dec 26 fold), and the cell's state on earlier dates: `pn` legs, `pd` slates, `pb` mean (hit − ask) |
| `trk_nba_role.jsonl` | 9,547 | Tracked NBA prop legs at ask 0.80+ (Dec 3 – 25, last pre-tip quote) with CLA-074 as-of role class `rc` (A, B, C, or U = no as-of row), `a`, `b` bid, `cp`, `mp`, `y`, `th` rung, `mk` market |
| `cla179_booster_engine_shadow.py` | | Prototype of the shadow engine in report section 3. **Never executed.** |

Class letters (from CLA-171): A `*PROT` YES prop, B standard YES prop, C prop NO, D total YES, E total NO, F spread YES, G spread NO, H/I moneyline.

## 1. Build `wf_plc.jsonl` (report 2.1, 2.2)

```
cat $R/CLA-171_scripts/plc_cls.jsonl $R/CLA-171_scripts/dec26_legs.jsonl | jq -s -c 'map(select(.a!=null and .a>=0.90 and .a<1 and (.y==0 or .y==1))) | map({sp, sd, d, a, y, g, t, ser, cl: (.cl[0:1]), hold: (.hold // false)} | . + {cell: (.cl + "|" + .sp), bp: ((.cl | IN("A","C","D","E","G")) and (.sp != "ncaab"))}) | sort_by(.d) | group_by(.d) as $days | reduce $days[] as $g ({st: {}, out: []}; .st as $st | .out += ($g | map(. as $r | ($st[$r.cell] // {n:0, s:0, dn:0}) as $c | $r + {pn: $c.n, pb: (if $c.n > 0 then $c.s / $c.n else null end), pd: $c.dn})) | reduce $g[] as $r (.; .st[$r.cell] = ((.st[$r.cell] // {n:0,s:0,dn:0}) | .n += 1 | .s += ($r.y - $r.a))) | reduce ($g | map(.cell) | unique)[] as $c (.; .st[$c].dn += 1)) | .out[]' > $R/CLA-179_scripts/wf_plc.jsonl
```

Point-in-time guard: a date's legs are scored against `.st` before any of that date's legs are added to it.

## 2. Policies and contrasts (report 2.1)

Shared definitions used by every pass on `wf_plc.jsonl`:

```
def mean: if length==0 then null else add/length end;
def vet: (.bp and .pn >= 60 and .pd >= 4 and .pb >= (0 - 0.015));
def p3: (if .pb == null then .a else ([[(.a + (.pn/(.pn+100)) * .pb), 0.995]|min, 0.5]|max) end);
def summ: . as $c | ($c|group_by(.d)) as $gs | ($c|map(.y - .a)|mean) as $m | {n: ($c|length), dates: ($gs|length), hit: ($c|map(.y)|mean), ask: ($c|map(.a)|mean), diff: $m, cse: ((((($gs|map((map(.y - .a - $m)|add) as $r | $r*$r)|add) * ($gs|length) / (($gs|length) - 1))|sqrt)/($c|length)), brier_ask: ($c|map((.a - .y)*(.a - .y))|mean)};
def ctr(f): . as $rows | ($rows | map(select(f))) as $H | ($rows | map(select(f|not))) as $O | (($H | map(.y - .a) | mean)) as $mh | (($O | map(.y - .a) | mean)) as $mo | ($rows | group_by(.d) | map(map(if f then ((.y - .a) - $mh) / ($H | length) else (0 - ((.y - .a) - $mo) / ($O | length)) end) | add)) as $ci | ($ci | length) as $C | (($ci | map(. * .) | add) * $C / ($C - 1) | sqrt) as $se | {nH: ($H|length), dH: $mh, nO: ($O|length), dO: $mo, diff: ($mh - $mo), se: $se, z: (($mh - $mo) / $se)};
```

`summ` is applied to the whole file, to `select(.bp)`, `select(.bp|not)`, `select(vet)`, `select(vet|not)` and by period (`.hold`, then `.d` before Dec 1, before Dec 15, later). `ctr(.bp)` and `ctr(vet)` give the contrasts; the grid replaces 60 and −0.015 with (30, 60, 100, 150) × (−0.03, −0.015, 0, 0.005). When pasted inline the definitions go on one line.

Golden values: all 3,179 legs hit 0.9242 at ask 0.9298; blueprint 2,231 / 0.9265 / 0.9308; vetted 1,359 / 0.9330 / 0.9291; complement 1,820 / 0.9176 / 0.9304; `ctr(.bp)` +0.0046 (se 0.0097); `ctr(vet)` +0.0167 (se 0.0101, z 1.65); December only +0.0283 (z 2.22); without class A +0.0076; without class A and NCAAB +0.0047; any-class track record +0.0192 (z 1.94); Brier ask 0.06970, `p3` 0.06967; Dec 26 vetted 49 of 50.

## 3. Miss clustering (report 2.6)

```
jq -s -c 'def c2: . * (. - 1) / 2; def pairs: . as $rows | ($rows|group_by(.d)) as $D | (reduce $D[] as $day ({so: 0, se: 0, co: 0, ce: 0, M: 0, E: 0}; ($day|group_by(.g)|map({M: (map(1 - .y)|add), S: (map(1 - .a)|add), Q2: (map((1 - .a)*(1 - .a))|add)})) as $G | ($G|map(.M)|add) as $Md | ($G|map(.S)|add) as $Sd | .so += ($G|map(.M|c2)|add) | .se += ($G|map((.S*.S - .Q2)/2)|add) | .co += (($Md|c2) - ($G|map(.M|c2)|add)) | .ce += (($Sd*$Sd - ($G|map(.S*.S)|add))/2) | .M += $Md | .E += $Sd)) | . + {n: ($rows|length)}; map(select(.hold|not)) | {all_90: pairs, prop_no: (map(select(.cl == "C"))|pairs), prop_no_same_player: (map(select(.cl == "C") | . + {g: (.g + "|" + (.t|split("-")[2] // ""))})|pairs), team_tails: (map(select((.cl|IN("D","E","G")) and .sp != "ncaab"))|pairs)}' $R/CLA-179_scripts/wf_plc.jsonl
```

`so`/`se` are observed and expected same-group miss pairs, `co`/`ce` the cross-group pairs on the same slate. In `prop_no_same_player` the group is game plus player token, so `so`/`se` is the same-player ladder count. Golden values: all 171 / 101.96 and 1,651 / 1,231.87; prop NO 61 / 44.82 and 397 / 436.73; same player 9 / 2.43; team tails 2 / 0.92 and 5 / 8.80.

## 4. Simulated tickets (report 2.7)

```
jq -s -c 'def mean: if length==0 then null else add/length end; def hk: (.t | explode | reduce .[] as $c (7; (. * 31 + $c) % 1000003)); def build($N): group_by(.d) | map((group_by(.g) | map(sort_by(hk) | .[0]) | sort_by(hk)) as $legs | [range(0; (($legs|length) / $N | floor)) | $legs[(. * $N):((. + 1) * $N)]]) | add // []; def tstat: {tickets: length, pred_all: (map(map(.a)|reduce .[] as $a (1; . * $a))|mean), real_all: (map(if (map(1 - .y)|add) == 0 then 1 else 0 end)|mean), n_all: (map(select((map(1 - .y)|add) == 0))|length)}; map(select(.a <= 0.96) | . + {vet: (.bp and .pn >= 60 and .pd >= 4 and .pb >= (0 - 0.015))}) | (map(select(.vet)|.d)|unique) as $VD | map(select(.d as $d | $VD | index($d))) | {four: {P0: (build(4)|tstat), P1: (map(select(.bp))|build(4)|tstat), P2: (map(select(.vet))|build(4)|tstat), comp: (map(select(.vet|not))|build(4)|tstat)}, six: {P0: (build(6)|tstat), P1: (map(select(.bp))|build(6)|tstat), P2: (map(select(.vet))|build(6)|tstat), comp: (map(select(.vet|not))|build(6)|tstat)}}' $R/CLA-179_scripts/wf_plc.jsonl
```

One leg per game (lowest hash of the ticker), legs ordered by hash and cut into tickets; leftovers dropped. Golden values, four legs: P0 63 of 84, P1 38 of 51, P2 29 of 34, complement 51 of 73. Six legs: 32 of 54, 19 of 31, 13 of 18, 28 of 47.

## 5. Build `trk_nba_role.jsonl` (report 2.4)

```
cat $R/CLA-074_scripts/nba_pg.jsonl $R/CLA-172_scripts/panel.jsonl | jq -s -c 'def cls($m; $t; $r): if $m == "player_assists" then (if $r.a36 <= 2.5 then (if $t >= 6 then "A" elif $t >= 4 then "B" else "C" end) elif $r.a36 <= 5 then (if $t >= 8 then "A" else "C" end) else "C" end) elif $m == "player_rebounds" then (if ($r.pos != "C" and $r.r36 <= 4.5) then (if $t >= 8 then "A" elif $t >= 6 then "B" else "C" end) elif ($r.pos == "G" and $r.r36 <= 7) then (if $t >= 8 then "A" else "C" end) elif ($r.pos == "F" and $r.r36 <= 7) then (if $t >= 12 then "A" elif $t >= 10 then "B" else "C" end) else "C" end) elif $m == "player_threes" then (if $r.ta36 <= 0.5 then "A" elif $r.ta36 <= 2.5 then (if $t >= 3 then "A" elif $t >= 2 then "B" else "C" end) elif $r.ta36 <= 5.5 then (if $t >= 5 then "A" elif $t >= 4 then "B" else "C" end) else "C" end) else (if $r.mp <= 8 then (if $t >= 20 then "A" elif $t >= 15 then "B" else "C" end) elif $r.mp <= 14 then (if $t >= 25 then "A" elif $t >= 20 then "B" else "C" end) elif $r.mp <= 20 then (if $t >= 30 then "A" else "C" end) else "C" end) end; (map(select(.pmin != null)) | reduce .[] as $r ({}; .[$r.g + "|" + ($r.nm | ascii_downcase | gsub("[^a-z]"; ""))] = $r)) as $R | .[] | select(.l != null and .sp == "nba" and .y != null and .a != null and .a >= 0.80 and .a < 1 and .pl != null) | . as $x | ($R[$x.g + "|" + ($x.pl | ascii_downcase | gsub("[^a-z]"; ""))]) as $r | {tk, sd, mk, th, d, g, a, b, cp, mp, y, pl, prot: (.tk|test("PROT")), rc: (if $r == null then "U" else cls($x.mk; ($x.th|ceil); $r) end), pmin: ($r.pmin // null), pos: ($r.pos // null)}' > $R/CLA-179_scripts/trk_nba_role.jsonl
```

The role row for a game holds only that player's previous 20 games (CLA-074 `nba_pg.jsonl`), so the class is as-of. Analysis filters `sd == "no"` and `a >= 0.90`, then applies `summ` by `rc` and `ctr(.rc == "A" or .rc == "B")` on: all rows; `(.a - .b) <= 0.05`; `(.a - .b) <= 0.02`; and with `.a` replaced by the mid.

Golden values at 90c+: A 521 / 0.9443 / 0.9485; B 700 / 0.9414 / 0.9423; C 1,260 / 0.9056 / 0.9315; U 702 / 0.9188 / 0.9390. Contrast all widths +0.0216 (se 0.0119); width ≤ 5c +0.0068 (se 0.0086); width ≤ 2c +0.0146; against mid +0.0127. Non-locked legs wider than 5c: 145, 107 hits.

Dec 26 fold: the same `cls` on `CLA-171_scripts/dec26_legs.jsonl` NBA NO legs, joined to each player's latest `nba_pg` row by first initial plus surname taken from the ticker's player token (first three letters and digits stripped). 85 legs, 15 unmatched. At 90c+: locked 10 of 10, other 14 of 15.

## 6. NHL depth lock (report 2.4)

Input `cat $R/CLA-074_scripts/nhl_sg.jsonl $R/CLA-172_scripts/panel.jsonl`. Join key: tip date plus first initial and surname, lower-cased letters only. Lock = `(pp <= 0.45 and rung >= 2) or (pp <= 0.9 and rung >= 3)` where `pp` is points per game over the previous 25 games. Golden values at 90c+: locked 220 / 0.8955 / 0.9296; other 378 / 0.9074 / 0.9242; unmatched 24.

## 7. Tickets (report 2.7)

Input `$R/CLA-101_scripts/tickets.jsonl`; tickets kept when every leg has an ask and a hit or miss outcome (322 tickets). Leg group from series and side:

```
def lg: (if (.ser|test("PROT")) then (if .s == "yes" then "A" else "C" end) elif (.ser|test("TEAMTOTAL|TOTAL")) then (if .s == "yes" then "D" else "E" end) elif (.ser|test("SPREAD|WINMARGIN")) then (if .s == "yes" then "F" else "G" end) elif (.ser|test("GAME|1H|1Q|1P|RACE|FIRST")) then "H" else (if .s == "yes" then "B" else "C" end) end);
def keep: lg as $c | ((.sp|test("cbb|ncaab|ncaam"))|not) and ($c == "C" or $c == "D" or $c == "E" or $c == "G");
```

Attribution groups: NCAAB first, then A = `*PROT` YES, C = prop NO, D/E/G = team tail, everything else = other. The counterfactual keeps tickets with at least 5 `keep` legs and at least 1 other leg (205) and scores the full, kept and dropped leg lists. Predicted at most one miss = Π a × (1 + Σ (1 − a)/a).

Golden values: expected misses 4.7332, actual 4.9752; `*PROT` YES 848 legs, 146 misses against 94.91; kept legs 3.1456 expected against 3.1610 actual; kept all-hit 21 of 205 against 2 of 205 as placed.

## 8. Tail-leg files (report 2.3)

Re-aggregations only; the walk-forward predictions were built by CLA-084, CLA-085 and CLA-086 (their READMEs hold the fitting programs). For each file: rows with `p0 >= 0.90`, grouped by family, reporting hit rate, mean `p0`, Brier of `p0` and of `p1`, and the hit rate of rows where `p1 < 0.90`.

| File | Family key | Filter |
|---|---|---|
| `CLA-085_scripts/nba_wf_legs.jsonl`, `ncaab_wf_legs.jsonl` | `.fam` | none |
| `CLA-086_scripts/nfl_wf_legs.jsonl` | `.c` with digits removed | `.s >= 2021`; high wind = `.wb == "o_hi"` |
| `CLA-086_scripts/mlb_wf_legs.jsonl` | first letter of `.c` | none |
| `CLA-084_scripts/wf_lr.jsonl` | `.k` on `kind == "r"` rows | NO-leg hit = `1 - .y`, `p0 = 1 - .base`, `p1 = 1 - .p` |

Production rungs: the NFL and NHL programs are sections 4 of `CLA-106_scripts/README.md`, run unchanged on `CLA-073_scripts/nfl.jsonl` and `nhl26_actual.jsonl`. NBA uses `CLA-085_scripts/nba_feat.jsonl` with rung `max(255.5, ceil(ou + m − 0.5) + 0.5)`, hit when `.total` is below the rung, split on `(.sp|fabs) <= 3` and on the top third of `(.H.pace + .A.pace)/2`.

Golden values: NBA margin 25: 329 of 344; inside the spread veto 82 of 86. NFL margin 12: 1,626 of 1,921. NHL 2026-27 NO Over 9.5: 411 of 449.

## 9. Efficiency, Dabble and promotion arithmetic (report 2.6, 2.8, 3.6)

- Efficiency: `wf_plc.jsonl` grouped by blueprint item; λ = mean `ln(1/a)` ÷ `−ln(hit)`; EV ratio = mean(`y/a`) × 0.995 or × 0.94.
- Dabble: `$R/CLA-111_scripts/wf_legs.jsonl`; structural = `side == "less"` and (`stat` in goals, double_double, triple_double, or NHL assists); halves split at the median slate date (2026-11-22).
- Promotion pass probabilities: `def pass($n; $hmin; $p): [range($hmin; $n+1)] | map(. as $k | ((($n+1)|lgamma) - (($k+1)|lgamma) - (($n-$k+1)|lgamma) + $k*($p|log) + ($n-$k)*((1-$p)|log)) | exp) | add;` with (300, 279), (400, 374), (150, 141), (200, 184), (150, 123).

## Pitfalls met

- `plc_cls.jsonl` class codes are words (`D_TOT_YES`); take the first letter.
- The efficiency and cell tables include the Dec 26 fold; the clustering table does not.
- The tracked panel has no `*PROT` tickers and no NBA, NHL or NFL team markets.
- A redirect into a folder that does not exist fails the whole chained command; create the folder in its own call first.
- `python3 <file>` and `python3 -c` were both refused at 1:17 AM PT on Dec 27.
