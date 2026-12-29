# CLA-496 scripts (follow-through on CLA-447, MLB-04 quick-hook index)

Report: `../cla-496_failure_mode_and_post_mortem_review_follow_through_on_report.md`.

Everything ran as inline single-quoted `jq` from the repo root on 2026-12-27, 23:42–23:52 PT. `python3` was refused, so `cla496_asof_hook_replay.py` is an **unrun** port. No database was opened, no network call was made, and nothing in `CLA-447_scripts/` was modified. `R` = `research/claude_architect/reports`; type paths in full when running.

## Files

| File | What it is |
|---|---|
| `team_cluster_h1.json` | Labels from starts before 2026-07-01 (CLA-447 try3 rule): 36 labels, 0 conflicts |
| `lab_05.json`, `lab_06.json`, `lab_08.json`, `lab_09.json` | Labels from starts before May 1, Jun 1, Aug 1 and Sep 1 (July uses `team_cluster_h1.json`) |
| `f496_h1lab.jsonl` | All 4,423 starts with as-of features under the H1 labels (`tq tr pn ppa pr sh qhr`) |
| `tmp_MM.jsonl` | All starts with as-of features under month-MM labels (intermediate) |
| `wf_MM.jsonl` | Month-MM rows only, with `lo hi` (as-of cuts), `hf hc` (as-of floor and ceiling L-cell haircuts), `nQ`, `cell` |
| `f496_wf.jsonl` | `wf_05` … `wf_09` concatenated: 3,556 fully walk-forward starts, May–Sep |
| `p1_confound.json` | `tq` third × `ppa` third, floors and ceilings (in-sample cuts, tn ≥ 10, pn ≥ 5) |
| `p2_mechanism.json` | Ceilings by `tq` cell: pa, K, K/pa, rung, bust; bust by realized pa bin |
| `p3_h1labels_h2test.json` | H1 labels and cuts tested on Jul–Sep |
| `p4_tickets_full.json`, `p4_tickets_h2clean.json`, `p4b_paired_*.json` | Ticket replays (full-season labels; H1 labels on Jul–Sep) and paired t |
| `p5_rampup.json` | Exits and leg excess by prior starts |
| `p6_rung_midband.json` | Floors by rung and by mid band; ceilings by NO-mid band |
| `p7_brier_h2clean.json` | H1 haircut applied to Jul–Sep: Brier and calibration |
| `p8_full_walkforward.json` | Walk-forward cells, months, Brier |
| `p9_tickets_walkforward.json` | Walk-forward ticket policies with paired stats and September splits |
| `p10_selected_pool.json` | Ceiling excess by slate rank and cell; September legs |
| `cla496_asof_hook_replay.py` | Unrun Python port of the as-of pipeline, ticket replay and v2 shadow rows |

## Programs

**Labels as of a cut date.** This is CLA-447 README program 2 with one change: the `reduce` keeps a start only if it is dated before the cut. For the first-half file, use cut `2026-07-01` with output `team_cluster_h1.json`; use the matching date for each `lab_MM.json`. The `lab_MM` files also carry `cut` and drop `pairs`/`starts_labeled`. The changed head is:
```
reduce inputs as $r ({g:{},st:{}}; if $r.tag then (if $r.date < "2026-07-01" then .st[$r.gp|tostring] += [$r.pid] else . end) else .g[$r.game_pk|tostring] += [$r.pitcher] end) | ...
```
Inputs are `cat R/CLA-447_scripts/s447.jsonl R/CLA-255_scripts/pg_2026.jsonl`.

**As-of features.** This is CLA-447 README program 3, unchanged except for the label file it reads. For `tmp_MM`, the fields `tr pr qhr` are dropped from the output object. Input: `cat R/CLA-496_scripts/lab_MM.json R/CLA-447_scripts/s447.jsonl`.

**Month extraction** (`wf_MM.jsonl`; replace `2026-05` with the month):
```
jq -s -c '"2026-05" as $M | ([.[] | select(.date < ($M+"-01") and .tn >= 10) | .tq] | sort) as $Q | ($Q[($Q|length*0.333|floor)]) as $lo | ($Q[($Q|length*0.667|floor)]) as $hi | [.[] | select(.date < ($M+"-01") and .tn >= 10 and $lo != null and .tq <= $lo)] as $T | ((($T | map(select(.safe != null)) | map(.safe.y - .safe.mid) | add) // 0) / (($T | map(select(.safe != null)) | length) + 200)) as $hf | ((($T | map(select(.csafe != null)) | map(.csafe.y - .csafe.nm) | add) // 0) / (($T | map(select(.csafe != null)) | length) + 200)) as $hc | .[] | select(.date[0:7] == $M) | . + {lo: $lo, hi: $hi, hf: $hf, hc: $hc, nQ: ($Q|length), cell: (if .tn < 10 or $lo == null then "NA" elif .tq <= $lo then "L" elif .tq >= $hi then "H" else "M" end)}' R/CLA-496_scripts/tmp_05.jsonl > R/CLA-496_scripts/wf_05.jsonl
```

**P8 walk-forward evaluation** (`jq -s -c '<body>' R/CLA-496_scripts/f496_wf.jsonl`):
```
def ex(y; m): (map((y) - (m))) as $e | {n: length, hit: (map(y)|add/length*1000|round/10), mid: (map(m)|add/length*1000|round/10), exc: (($e|add)/length*10000|round/100), z: (if length < 5 then null else ((($e|add)) / ((group_by(.date)|map(map((y)-(m))|add|.*.)|add)|sqrt) * 100 | round/100) end)}; def bg(y; m; h): [.[] | {date, y: (y), m: (m), p: (if .cell == "L" then ([[(m) + (h), 0.995]|min, 0.01]|max) else (m) end)}] | (map(((.y-.m)*(.y-.m)) - ((.y-.p)*(.y-.p)))) as $g | {n: length, brier_mid: (map((.y-.m)*(.y-.m))|add/length*100000|round/100000), brier_new: (map((.y-.p)*(.y-.p))|add/length*100000|round/100000), z: (($g|add) / (group_by(.date) | map(map(((.y-.m)*(.y-.m)) - ((.y-.p)*(.y-.p)))|add|.*.) | add | sqrt) * 100 | round/100)}; [.[] | select(.safe != null)] as $F | [.[] | select(.csafe != null)] as $C | {floor_cells: ($F | group_by(.cell) | map({c: .[0].cell, r: ex(.safe.y; .safe.mid)})), ceil_cells: ($C | group_by(.cell) | map({c: .[0].cell, r: ex(.csafe.y; .csafe.nm)})), floor_L_month: ($F | map(select(.cell == "L")) | group_by(.date[0:7]) | map({mo: .[0].date[0:7], h: (.[0].hf*10000|round/100), r: ex(.safe.y; .safe.mid)})), ceil_L_month: ($C | map(select(.cell == "L")) | group_by(.date[0:7]) | map({mo: .[0].date[0:7], h: (.[0].hc*10000|round/100), r: ex(.csafe.y; .csafe.nm)})), ceil_H_month: ($C | map(select(.cell == "H")) | group_by(.date[0:7]) | map({mo: .[0].date[0:7], r: ex(.csafe.y; .csafe.nm)})), floor_brier: ($F | bg(.safe.y; .safe.mid; .hf)), ceil_brier: ($C | bg(.csafe.y; .csafe.nm; .hc)), short_by_cell: (group_by(.cell) | map({c: .[0].cell, n: length, short: (map(.sh)|add/length*1000|round/10), pa: (map(.pa)|add/length*100|round/100), kpa: ((map(.k)|add)/(map(.pa)|add)*10000|round/10000)}))}
```

**P9 ticket replay** (`jq -s -c '<body>' R/CLA-496_scripts/f496_wf.jsonl`):
```
def pick($k): (group_by(.gp) | map(max_by(.s)) | sort_by(0 - .s) | .[0:$k]); def tix($k): group_by(.date) | map(select((map(.gp)|unique|length) >= $k) | pick($k) | {d: .[0].date, y: (map(.y)|min), cost: (map(.a) | reduce .[] as $x (1; . * $x)), r: ((map(.y)|min) / (map(.a) | reduce .[] as $x (1; . * $x))), nL: (map(select(.c == "L"))|length)}); def summ: {n: length, hit: (map(.y)|add/length*1000|round/10), cost: (map(.cost)|add/length*1000|round/1000), ret: (map(.r)|add/length*1000|round/1000), legs_L: (map(.nL)|add)}; def pt($B; $P): ($B | map({key: .d, value: .}) | from_entries) as $b | [$P[] | select($b[.d] != null) | {dy: (.y - $b[.d].y), dr: (.r - $b[.d].r)}] | length as $n | (map(.dy)|add/$n) as $my | (map(.dr)|add/$n) as $mr | {n: $n, rescued: (map(select(.dy > 0))|length), broken: (map(select(.dy < 0))|length), dhit: ($my*1000|round/10), t_hit: ($my / ((map((.dy-$my)*(.dy-$my))|add/($n-1)|sqrt)/($n|sqrt)) *100|round/100), dret: ($mr*1000|round/1000), t_ret: ($mr / ((map((.dr-$mr)*(.dr-$mr))|add/($n-1)|sqrt)/($n|sqrt)) *100|round/100)}; [.[] | select(.safe != null and .safe.ask < 1) | {date, gp, y: .safe.y, a: .safe.ask, m: .safe.mid, c: .cell}] as $F | [.[] | select(.csafe != null and .csafe.na < 1) | {date, gp, y: .csafe.y, a: .csafe.na, m: .csafe.nm, c: .cell}] as $C | ($F | map(. + {s: .m}) | tix(3)) as $fb | ($F | map(. + {s: (.m + (if .c == "L" then 0.01 else 0 end))}) | tix(3)) as $ft | ($F | map(. + {s: (.m + (if .c == "L" then 1 else 0 end))}) | tix(3)) as $fh | ($F | map(select(.c != "H")) | map(. + {s: .m}) | tix(3)) as $fx | ($C | map(. + {s: .m}) | tix(4)) as $cb | ($C | map(select(.c != "L")) | map(. + {s: .m}) | tix(4)) as $cx | ($C | map(. + {s: (.m + (if .c == "L" then (0 - 0.01) else 0 end))}) | tix(4)) as $ct | {floor3_base: ($fb|summ), floor3_tbL: ($ft|summ), p_tbL: pt($fb; $ft), floor3_hardL: ($fh|summ), p_hardL: pt($fb; $fh), floor3_noH: ($fx|summ), p_noH: pt($fb; $fx), ceil4_base: ($cb|summ), ceil4_noL: ($cx|summ), p_noL: pt($cb; $cx), ceil4_tbAvoidL: ($ct|summ), p_tbAvoidL: pt($cb; $ct), floor3_sep: ($fb | map(select(.d[5:7] == "09")) | summ), floor3_nonsep: ($fb | map(select(.d[5:7] != "09")) | summ), ceil4_sep: ($cb | map(select(.d[5:7] == "09")) | summ), ceil4_nonsep: ($cb | map(select(.d[5:7] != "09")) | summ)}
```
P4/P4b are the same replay on `f447.jsonl` or `f496_h1lab.jsonl`, with the cell computed as `tl($lo; $hi)` from fixed cuts (−0.02/+0.0084 and −0.0216/+0.0060).

**P10 selected pool** (`jq -s -c '<body>' R/CLA-496_scripts/f496_wf.jsonl`):
```
def ex: (map(.y - .m)) as $e | {n: length, hit: (map(.y)|add/length*1000|round/10), mid: (map(.m)|add/length*1000|round/10), exc: (($e|add)/length*10000|round/100), z: (if length < 5 then null else (($e|add) / (group_by(.date)|map(map(.y - .m)|add|.*.)|add|sqrt) * 100 | round/100) end)}; [.[] | select(.csafe != null and .csafe.na < 1) | {date, gp, y: .csafe.y, m: .csafe.nm, c: .cell, sep: (.date[5:7] == "09")}] as $C | [.[] | select(.safe != null and .safe.ask < 1) | {date, gp, y: .safe.y, m: .safe.mid, c: .cell, sep: (.date[5:7] == "09")}] as $F | ($C | group_by(.date) | map(group_by(.gp) | map(max_by(.m)) | sort_by(0 - .m) | to_entries | map(.value + {rk: .key})) | add) as $CR | {ceil_top4_by_cell: ($CR | map(select(.rk < 4)) | group_by(.c) | map({c: .[0].c, r: ex})), ceil_rank5to8_by_cell: ($CR | map(select(.rk >= 4 and .rk < 8)) | group_by(.c) | map({c: .[0].c, r: ex})), ceil_rest_by_cell: ($CR | map(select(.rk >= 8)) | group_by(.c) | map({c: .[0].c, r: ex})), ceil_by_rank: ($CR | group_by(if .rk < 4 then 0 elif .rk < 8 then 1 else 2 end) | map({rk: (.[0].rk | if . < 4 then "1-4" elif . < 8 then "5-8" else "9+" end), r: ex})), ceil_sep: ($C | group_by(.sep) | map({sep: .[0].sep, r: ex})), floor_sep: ($F | group_by(.sep) | map({sep: .[0].sep, r: ex}))}
```

P1, P2, P3, P5, P6 and P7 are short one-off group-bys over `f447.jsonl` or `f496_h1lab.jsonl`. Their outputs are saved, and their definitions are in the report sections that cite them.

## Traps

- In `p2_mechanism.json` (`pa_ge25`) and `p5_rampup.json` (`opener`), a field computed as `map(select(...))|length/length` always equals 1. Ignore those two fields; the report does not use them.
- The May labels cover only 95 starters (five weeks of data), so May is mostly NA.
- `ceil_sep` in P10 is leg-level. The September ticket gap in P9 is much larger than the leg gap, because tickets on the same slate share dates.
