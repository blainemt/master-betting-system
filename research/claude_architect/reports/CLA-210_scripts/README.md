# CLA-210 scripts and extracts

Follow-through on CLA-179. Everything here was run as single-line inline `jq` from the repo root on Dec 27 2026, 2:48–3:10 AM PT. The runner refuses `python3` and `duckdb`, so no Python was executed. Nothing opens a database, parquet file or network resource. `R=research/claude_architect/reports`.

## Files

| File | Rows | What it is |
|---|---|---|
| `wf_plc2.jsonl` | 3,179 | `CLA-179_scripts/wf_plc.jsonl` (placed unique settled Kalshi contracts at ask 0.90–0.99, Oct 21 – Dec 26) plus two more kinds of earlier-date record per leg: `rn`, `rd`, `rb` = legs, slates and mean (hit − ask) of the leg's class × sport cell over the previous 21 days; `kn`, `kd`, `kb` = the same for the leg's class pooled over every sport except NCAAB |
| `trk_role_full.jsonl` | 9,547 | `CLA-179_scripts/trk_nba_role.jsonl` (tracked NBA prop legs at ask 0.80+, Dec 3 – 25) with the "U" role class re-derived from the player's latest earlier game where the role table had no row for the game itself. `fix: true` marks a re-derived class |
| `trk_dec26_role.jsonl` | 665 | Dec 26 tracked NBA prop legs at ask 0.80+ (`CLA-173_scripts/dec26.jsonl`) with the same role class, from the player's latest row in `CLA-074_scripts/nba_pg.jsonl`. `amb: true` marks a name key shared by two players and resolved on team code |
| `prot_twin.jsonl` | 374 | Placed `*PROT` YES legs at ask 0.90–0.99 with the standard twin's first (`fm`) and last (`lm`) pregame mid where the tracker has one (241 legs) |

Field names follow the source files: `a` ask, `b` bid, `y` hit (1/0), `d` slate date, `sd` side, `mk` market, `th` rung, `rc` role class (A safe, B tight, C none, U unknown), `cl` class letter (A `*PROT` YES prop, B standard YES prop, C prop NO, D/E total YES/NO, F/G spread YES/NO, H/I moneyline), `cell` = `cl|sport`, `bp` = blueprint class flag, `pn`/`pd`/`pb` = cell legs, slates and mean (hit − ask) on all earlier dates.

## 1. Build `wf_plc2.jsonl`

```
jq -s -c 'def ts: (. + "T00:00:00Z" | fromdateiso8601); sort_by(.d) | group_by(.d) as $days | reduce $days[] as $g ({h: {}, k: {}, out: []}; ($g[0].d|ts) as $t | .h as $h | .k as $k | .out += ($g | map(. as $r | (($h[$r.cell] // []) | map(select(.t >= ($t - 21*86400)))) as $w | ($k[$r.cl] // {n:0,s:0,dn:0}) as $c | ($w|map(.n)|add // 0) as $wn | $r + {rn: $wn, rd: ($w|length), rb: (if $wn > 0 then (($w|map(.s)|add) / $wn) else null end), kn: $c.n, kd: $c.dn, kb: (if $c.n > 0 then ($c.s/$c.n) else null end)})) | reduce ($g|group_by(.cell))[] as $cg (.; .h[$cg[0].cell] = ((.h[$cg[0].cell] // []) + [{t: $t, n: ($cg|length), s: ($cg|map(.y - .a)|add)}])) | reduce ($g|map(select(.sp != "ncaab"))|group_by(.cl))[] as $cg (.; .k[$cg[0].cl] = ((.k[$cg[0].cl] // {n:0,s:0,dn:0}) | .n += ($cg|length) | .s += ($cg|map(.y - .a)|add) | .dn += 1))) | .out[]' $R/CLA-179_scripts/wf_plc.jsonl > $R/CLA-210_scripts/wf_plc2.jsonl
```

Point-in-time guard: a date's legs read `.h` and `.k` before any of that date's legs are added.

## 2. Admission rules (report 2.1)

Definitions (paste on one line; `ctr` is CLA-179's date-clustered contrast with a guard for an empty group):

```
def mean: if length==0 then null else add/length end;
def ctr(f): . as $rows | ($rows | map(select(f))) as $H | ($rows | map(select(f|not))) as $O | if (($H|length) == 0 or ($O|length) == 0) then {nH: ($H|length), nO: ($O|length)} else (($H | map(.y - .a) | mean)) as $mh | (($O | map(.y - .a) | mean)) as $mo | ($rows | group_by(.d) | map(map(if f then ((.y - .a) - $mh) / ($H | length) else (0 - ((.y - .a) - $mo) / ($O | length)) end) | add)) as $ci | ($ci | length) as $C | (($ci | map(. * .) | add) * $C / ($C - 1) | sqrt) as $se | {nH: ($H|length), hitH: ($H|map(.y)|mean), askH: ($H|map(.a)|mean), dH: $mh, nO: ($O|length), hitO: ($O|map(.y)|mean), dO: $mo, diff: ($mh - $mo), se: $se, z: (($mh - $mo) / $se)} end;
def g0: (.bp and .pn >= 60 and .pd >= 4 and .pb >= (0 - 0.015));
def g1: (.bp and (if (.pn >= 60 and .pd >= 4) then (.pb >= (0 - 0.015)) else (.kn >= 60 and .kd >= 4 and .kb >= (0 - 0.015)) end));
def g2: (.bp and .rn >= 60 and .rd >= 4 and .rb >= (0 - 0.015));
def g3: (.bp and ((.pn >= 60 and .pd >= 4 and .pb < (0 - 0.015))|not));
def g4: ((.sp != "ncaab") and ((.pn >= 60 and .pd >= 4 and .pb < (0 - 0.015))|not));
def g5: (.bp and ((.rn >= 60 and .rd >= 4 and .rb < (0 - 0.015))|not));
def g6: (.pn >= 60 and .pd >= 4);
def g7: (.sp != "ncaab" and .cl != "A");
```

Each rule is scored with `ctr(gN)` on: all rows; `.d >= "2026-12-01"`; `.cl != "A"`; `.cl != "A" and .sp != "ncaab"`; `.a <= 0.96`; and counted on `.hold` rows (Dec 26).

| Rule | Admitted | Hit | Ask | Rest | Diff | SE | z | Without class A and NCAAB |
|---|---|---|---|---|---|---|---|---|
| g0 (CLA-179 gate) | 1,359 | 0.9330 | 0.9291 | 1,820 | +0.0167 | 0.0101 | 1.65 | +0.0047 (z 0.51) |
| g1 (back off to pooled class) | 1,571 | 0.9319 | 0.9299 | 1,608 | +0.0152 | 0.0113 | 1.35 | +0.0008 (z 0.07) |
| g2 (21-day record) | 1,246 | 0.9318 | 0.9296 | 1,933 | +0.0129 | 0.0096 | 1.34 | +0.0009 (z 0.10) |
| g3 (block proven-bad, blueprint classes) | 2,105 | 0.9278 | 0.9302 | 1,074 | +0.0095 | 0.0104 | 0.92 | +0.0105 (z 0.87) |
| g4 (block proven-bad, any class, no NCAAB) | 2,777 | 0.9265 | 0.9298 | 402 | +0.0187 | 0.0075 | 2.50 | rest empty |
| g5 (g3 on the 21-day record) | 2,132 | 0.9273 | 0.9302 | 1,047 | +0.0083 | 0.0105 | 0.79 | +0.0105 |
| g6 (seasoned cell, no bias test) | 2,094 | 0.9288 | 0.9293 | 1,085 | +0.0152 | 0.0115 | 1.32 | −0.0023 (z −0.21) |
| g7 (not NCAAB, not class A; hindsight) | 2,529 | 0.9312 | 0.9295 | 650 | +0.0360 | 0.0095 | 3.80 | rest empty |

Dec 26 rows admitted (hits of n): g0 49/50, g1 49/50, g2 45/46, g3 73/74, g4 80/82, g6 145/156, g7 69/71; all 170/181.

Other golden values: g1 adds 212 legs to g0 (196 hits, mean ask 0.9345); g2 drops 113 of g0's legs (107 hits). Legs outside NCAAB and outside classes A and B: g0 admits 1,359 (1,268 hits), holds back 507 (475 hits, ask 0.9317).

Record persistence (slope of `y − a` on the cell's earlier bias, date-clustered sandwich):

```
def reg: . as $R | ($R|map(.pb)|mean) as $mx | ($R|map(.y - .a)|mean) as $my | ($R|map((.pb - $mx)*(.pb - $mx))|add) as $sxx | (($R|map((.pb - $mx)*((.y - .a) - $my))|add) / $sxx) as $b | ($R|group_by(.d)|map(map((.pb - $mx) * (((.y - .a) - $my) - $b*(.pb - $mx)))|add)) as $cl | ($cl|length) as $C | {n: ($R|length), dates: $C, slope: $b, se: (((($cl|map(.*.)|add) * $C/($C - 1))|sqrt) / $sxx)};
```

On `select(.pn >= 60 and .pd >= 4)`: slope 0.351 (se 0.245, n 2,094). Adding `.cl != "A" and .sp != "ncaab"`: −0.717 (se 0.566, n 1,941). Blueprint classes: 0.439 (se 0.223). On the 21-day record (`.pb` replaced by `.rb`, `select(.rn >= 60 and .rd >= 4)`): 0.092 (se 0.222).

## 3. Role lock (report 2.2, 2.3)

Build `trk_role_full.jsonl`: `cat $R/CLA-074_scripts/nba_pg.jsonl $R/CLA-179_scripts/trk_nba_role.jsonl | jq -s -c`, with CLA-179's `cls($m; $t; $r)` (its README section 5) and

```
def fk: (ascii_downcase | gsub("[^a-z]"; ""));
(map(select(has("nm") and .pmin != null)) | sort_by(.date) | reduce .[] as $r ({}; .[$r.nm|fk] += [$r])) as $R | .[] | select(has("rc")) | . as $x | (if .rc != "U" then {rc: .rc, fix: false} else ((($R[$x.pl|fk] // []) | map(select(.date < $x.d)) | last) as $r | if $r == null then {rc: "U", fix: false} else {rc: cls($x.mk; ($x.th|ceil); $r), fix: true} end) end) as $n | {d, sd, mk, th, a, b, y, rc: $n.rc, fix: $n.fix, src: "trk"}
```

Build `trk_dec26_role.jsonl`: `cat $R/CLA-074_scripts/nba_pg.jsonl $R/CLA-173_scripts/dec26.jsonl | jq -s -c`, same `cls`, name key = first initial + surname from the ticker's player token (team code and digits stripped), the rung from the ticker's last segment:

```
def nk: (ascii_downcase | gsub("[^a-z ]"; "") | split(" ") | map(select(length > 0)) | (.[0][0:1] + (.[1:] | join(""))));
(map(select(has("nm") and .pmin != null)) | sort_by(.date) | reduce .[] as $r ({}; .[$r.nm|nk][$r.id] = $r)) as $R | .[] | select(has("sd") and .sp == "nba" and (.y == 0 or .y == 1) and .a != null and .a >= 0.80 and .a < 1) | . as $x | (.t | split("-")) as $p | ($p[2] | .[3:] | ascii_downcase | gsub("[^a-z]"; "")) as $key | ($p[-1] | tonumber) as $th | (($R[$key] // {}) | to_entries | map(.value)) as $c | (if ($c|length) == 1 then $c[0] elif ($c|length) > 1 then (($c | map(select((.t|ascii_upcase|.[0:2]) == ($p[2][0:2])))) as $m | if ($m|length) == 1 then $m[0] else null end) else null end) as $r | {d, sd, mk, th: $th, a, b, y, rc: (if $r == null then "U" else cls($x.mk; $th; $r) end), fix: true, src: "dec26", amb: (($c|length) > 1), t}
```

Analysis: `cat` both files, `select(.sd == "no" and .a >= 0.90 and .rc != "U")`, `ctr(.rc == "A" or .rc == "B")` on all rows, on `(.a - .b) <= 0.0501`, and by period (`.d <= "2026-12-21"`, the three dates after it before Dec 26, Dec 26).

Golden values at ask 0.90+: after the fix A 619 / 0.9386 / 0.9487, B 886 / 0.9368 / 0.9419, C 1,565 / 0.9086 / 0.9320, U 113 (589 legs re-derived). Locked against C: all 18 slates +0.0103 (se 0.0126); width ≤ 5c −0.0041 (se 0.0089); Dec 3–21 +0.0257 (se 0.0143); Dec 22, 23, 25 −0.0189 (se 0.0199); Dec 26 locked 85 of 93, C 105 of 107; Dec 22–26 width ≤ 5c −0.0432 (se 0.0124, four slates). At 0.95+ on width ≤ 5c: locked 726 of 766, C 419 of 442.

Bucket table (report 2.3): the same two files, `select(.sd == "no" and .a >= 0.90 and .b != null and (.a - .b) <= 0.0501)`, grouped by ask bucket; `cse(f)` is the date-clustered mean and standard error of `f`. Golden values: 3,264 legs, hit 0.9323, ask 0.9376; 98–99c bucket 291 of 305 at 0.9832 (−0.0291, se 0.0088); wide quotes 107 of 146.

## 4. `*PROT` YES pricing (report 2.4)

```
cat $R/CLA-171_scripts/plc_cls.jsonl $R/CLA-171_scripts/dec26_legs.jsonl $R/CLA-090_scripts/legs_fl.jsonl $R/CLA-171_scripts/trk_dec26_yes.jsonl | jq -s -c '(map(select(has("tk") and ((.sd // "yes") == "yes") and .fm != null)) | reduce .[] as $r ({}; .[$r.tk] = {fm: $r.fm, lm: $r.lm})) as $T | .[] | select(has("cl") and .cl == "A_PROT_YES" and .a != null and .a >= 0.90 and .a < 1) | $T[(.t | sub("PROT-"; "-"))] as $w | {d, a, y, t, g, fm: ($w.fm // null), lm: ($w.lm // null)}' > $R/CLA-210_scripts/prot_twin.jsonl
```

Walk-forward premium: dates in order; the premium used on a date is the mean of `a − fm` over twin-matched legs on earlier dates once 20 exist, 0.03 before that. Brier scores compare `a`, `fm`, `lm`, `a − 0.03` and `a − premium`.

Golden values: 374 legs, 241 with a twin. On the 241: hit 0.8714, ask 0.9311, first twin mid 0.9021; Brier ask 0.11398, first mid 0.11161, last mid 0.11132, ask − 0.03 0.11129, walk-forward premium 0.11144. Hit − first mid −0.0307 (date-clustered se 0.0107, five dates). First mid ≥ 0.90: 120 of 132; below: 90 of 109. Ask ≤ 0.955: 244 of 286; above: 88 of 88. Inside ask ≤ 0.955: twin ≥ 0.90 81 of 93, twin below 88 of 107, no twin 75 of 86.

## 5. Rungs and duplication (report 2.6, 2.7)

- Safe against tighter rung: `CLA-179_scripts/trk_nba_role.jsonl`, NO side, width ≤ 5c, grouped by `[.d, .pl, .mk]`, rungs sorted high to low, adjacent pairs with the upper ask ≥ 0.90 and the lower ask < 0.90. Golden values: 1,130 pairs, upper hit 0.9327 at 0.9540, lower hit 0.8027 at 0.8363, 76 upper misses, all 76 also lower misses.
- Duplication: `CLA-101_scripts/tickets.jsonl`, tickets with `gc == true`, legs with an ask below 1 and a hit or miss outcome in the six core sports (`cwbb` legs are dropped), grouped by `m|s`; `c` = copies, `a` = mean ask over copies. Leg group as in CLA-179 README section 7. Golden values: 7,670 unique legs, 13,139 ticket-legs; copies 8–15: 49 legs, hit 0.7347, ask 0.8424; ticket-leg misses 1,986 against 1,859.63 priced, 1,153 against 1,121.32 at one copy per leg; prop NO plus team tails 996 against 996.13.
- Dec 26 tickets: `grep '"row_type"' data/real_kalshi_combos.jsonl | grep "26DEC26"`, latest grading row per ticket, tickets kept when every leg has an ask and a hit or miss outcome (26 of 40). Golden values: mean 32.35 legs, priced misses 4.238 per ticket, actual 5.269; prop NO 106 unique legs with 13 misses against 15.03 priced, 69 ticket-leg misses against 53.65.

## 6. Dabble (report 2.8)

`CLA-111_scripts/wf_legs.jsonl`, rows with `y` 0 or 1. Structural = `side == "less"` and (`stat` in goals, double_double, triple_double, or NHL assists), as in CLA-179. Slates are split into all-structural, none and mixed; the ranking test takes slates with 24 or more graded legs and compares the 16 highest engine `p` with the rest.

Golden values: 12 all-structural slates (174 legs, hit 0.8563), 20 with none (649, 0.6133), 7 mixed (structural 31 of 38, other 59 of 101). Ranking: 13 slates, top sixteen 148 of 208, rest 0.5858; hits per sixteen 12, 7, 8, 14, 13, 11, 15, 13, 10, 10, 10, 11, 14.

## 7. Prototype classifier check (report 2.9)

A jq copy of `classify()` from `CLA-179_scripts/cla179_booster_engine_shadow.py`, compared with the reference class on `CLA-171_scripts/plc_cls.jsonl` plus `dec26_legs.jsonl`:

```
def pc: (.ser|ascii_upcase) as $s | (.sd == "yes") as $yes | if ($s|test("PROT")) then (if $yes then "A" else "C" end) elif ($s|test("TOTAL")) then (if $yes then "D" else "E" end) elif ($s|test("SPREAD|WINMARGIN")) then (if $yes then "F" else "G" end) elif ($s|test("PTS|REB|AST|3PT|PRA|STL|BLK|STOCK|2D|3D|GOAL|SOG|YDS|REC|TD|INT")) then (if $yes then "B" else "C" end) else "H" end;
```

Golden values: 10,216 contracts, 3 mismatches, all series `KXNFLPASSCOMP`, none at ask 0.90+.

## 8. Promotion arithmetic (report 3.5)

`def pass($n; $hmin; $p): [range($hmin; $n+1)] | map(. as $k | ((($n+1)|lgamma) - (($k+1)|lgamma) - (($n-$k+1)|lgamma) + $k*($p|log) + ($n-$k)*((1-$p)|log)) | exp) | add;` run with `jq -n`. Golden values: (150, 141) at 0.90 → 0.060, at 0.95 → 0.781, at 0.97 → 0.984; (200, 184) at 0.909 → 0.348; (150, 123) at 0.816 → 0.500.

## Pitfalls met

- `ctr` divides by an empty group when a rule's rest set is empty (g4 and g7 with class A and NCAAB removed); the guard above returns counts only.
- `CLA-074_scripts/nba_pg.jsonl` has no rows for Dec 22, 23 or 24 games and only two games on Dec 25, so CLA-179's join by game id marked every leg on Dec 22 and 23 and most on Dec 25 "U". 606 of its 702 "U" legs at 0.90+ are that gap, not short histories or name mismatches.
- First initial plus surname is not a unique NBA player key (14 Dec 26 NO legs at 0.90+ had a shared key, all resolved on team code; 27 had no match); resolve on the ticker's team code or use the full name.
- `CLA-101_scripts/tickets.jsonl` stops at Dec 25 for graded legs; Dec 26 tickets come from the ledger directly.
- The ticket ledger includes `cwbb` (women's college basketball) legs; they are outside the six core sports and are filtered out here.
- `python3 -c` was refused at 2:48 AM PT on Dec 27.
