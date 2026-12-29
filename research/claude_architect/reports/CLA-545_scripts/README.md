# CLA-545 scripts — cross-sport transfer of "By series, Dec 26 (tight liquidity)"

Run from the repo root. Every program below ran inline with `jq` on 2026-12-28 between 1:30 and 1:55 AM PT. `python3` was refused ("requires approval"), so there is no Python here. Inputs are sibling extracts only. No SQLite database and no Dec 27+ results were opened. The Dec 27 file is quotes only and is **ungraded**.

## Inputs (read-only)

| File | What it is |
|---|---|
| `research/claude_architect/reports/CLA-264_scripts/panel_cls.jsonl` | 32,368 graded tracker legs, Dec 3–26 (NCAAB to Dec 23), with quote class, width, mid, ask, bid, series, side, game `g`, entity `ent` |
| `research/claude_architect/reports/CLA-453_scripts/legs453.jsonl` | 10,953 graded placed ticket-legs, Dec 3–26, with placement bid/ask and quote class |
| `research/claude_architect/reports/CLA-264_scripts/shadow_fb_dec26_graded.jsonl` | 842 graded Kalshi football ladder sides (1 NFL game, 4 NCAAF bowls), snapshot at 10:20 AM PT Dec 26 |
| `research/claude_architect/reports/CLA-303_scripts/shadow_series_tight_v2_2026-12-27.jsonl` | 1,883 Dec 27 quote rows (ungraded), used only to demo the shadow stage |
| `research/mlb_specialist/backtests/REPORT.md` | MLB 2026 Kalshi summary tables (aggregate only; the candle parquet folders are empty on disk) |

## Shared helpers (pasted into each program)

```
def r4: (.*10000|round/10000);
def cs(f): length as $n | (map(.y - f)|add/$n) as $m | (group_by(.g)|map((map(.y - f - $m)|add)|.*.)|add|sqrt/$n) as $se | {n:$n, ng:(map(.g)|unique|length), hit:(map(.y)|add/$n|r4), p:(map(f)|add/$n|r4), gap:($m|r4), z:(if $se > 0 then ($m/$se*100|round/100) else null end)};
def br(f): (map((.y - f)*(.y - f))|add/length|r4);
```

`cs` is a game-clustered mean gap (hit minus anchor) with a cluster-robust SE. A cell with one game has no usable SE; ignore its z (prints as a huge number).

## Passes and outputs

| Pass | Output | Program (body after the helpers) |
|---|---|---|
| P1 class × sport, tracker | `p1_class_by_sport_tracker.json` | `map(select(.qc != "OUT_OF_BAND" and .qc != "NO_BID" and .mid != null)) \| group_by([.sp,.qc]) \| map({sp:.[0].sp, qc:.[0].qc, vs_ask:cs(.a), vs_mid:cs(.mid), brier_ask:br(.a), brier_mid:br(.mid)})` on `panel_cls.jsonl` |
| P2 tight band × side × sport | `p2_tight_band_side_by_sport.json` | `map(select(.qc == "TIGHT")) \| map(. + {band:(if .mid < 0.85 then "a80_85" elif .mid < 0.90 then "b85_90" elif .mid < 0.95 then "c90_95" else "d95_98" end)}) \| group_by([.sp,.band,.sd]) \| map({sp:.[0].sp, band:.[0].band, sd:.[0].sd, vs_mid:cs(.mid), ask:(map(.a)\|add/length\|r4)})` |
| P3 width gradient | `p3_width_gradient_by_sport.json` | in-band, bid ≥ 30c; buckets w1, w2, w3_4, w5_7, w8p; `cs(.mid)` and `cs(.a)` per sport × bucket |
| P4 placed legs × class | `p4_placed_class_by_sport.json` | `legs453.jsonl`: `map(select(.y != null and .a != null)) \| group_by(.tk + ":" + .sd) \| map(.[0] + {g:.[0].game})`, tag `pk` = PROT_YES if series contains PROT and side yes, else STD; TIGHT / WIDE_5_7C / WIDE_BID_BACKED; `cs(.a)`, `cs(.mid)` per sport × pk × class |
| P5 football ladders | `p5_football_ladder_class.json` | `shadow_fb_dec26_graded.jsonl` with `g = game_key`, `a = ask`; `cs` per sport × quote_class |
| P6 walk-forward offsets | `p6_wf_rows.jsonl`, `p6_wf_summary.json` | see below |
| P7 series and halves | `p7_series_halves.json` | TIGHT only: NHL by series × side; each sport split at Dec 15; NBA and NCAAB series × side cells with more than 150 legs |
| P8 supply | `p8_supply_by_sport.json` | TIGHT only, per slate: legs with mid ≥ 0.85 / 0.90 / 0.95, games, unique entities at ≥ 0.90 |
| P9 16-leg replay | `p9_dabble16_replay.json` | see below |
| P10 placed family × width | `p10_placed_family_by_sport.json` | as P4 but grouped by sport × `cls` (leg family) × wide flag, cells with 20+ legs; arrays are [n, games, hit, anchor, gap, z] |
| Shadow stage | `xsport_stage.jq`, `shadow_cla545_2026-12-27.jsonl`, `shadow_cla545_summary_2026-12-27.json` | `jq -c '<body of xsport_stage.jq>' CLA-303_scripts/shadow_series_tight_v2_2026-12-27.jsonl` |

### P6 walk-forward (rows)

```
jq -s -c 'def bd: (if .mid < 0.85 then "a" elif .mid < 0.90 then "b" elif .mid < 0.95 then "c" else "d" end); def off(k): (group_by(k) | map({key:(.[0]|k), value:((map(.y - .mid)|add) / (length + 300))}) | from_entries); def cl: (if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end); map(select(.qc == "TIGHT" and .mid != null)) | . as $A | ($A|map(.d)|unique) as $D | [range(5; $D|length) as $i | $D[$i] as $dd | ($A|map(select(.d < $dd))) as $tr | ($tr|off(.sp)) as $o1 | ($tr|off(.sp + "|" + .sd + "|" + bd)) as $o2 | ($tr|off(.sp + "|" + .se + "|" + .sd)) as $o3 | $A[] | select(.d == $dd) | {sp, d, g, se, sd, y, mid, a, p1:((.mid + ($o1[.sp] // 0))|cl), p2:((.mid + ($o2[.sp + "|" + .sd + "|" + bd] // 0))|cl), p3:((.mid + ($o3[.sp + "|" + .se + "|" + .sd] // 0))|cl)}] | .[]' CLA-264_scripts/panel_cls.jsonl > CLA-545_scripts/p6_wf_rows.jsonl
```

Offsets are shrunk toward zero: sum(y − mid) / (n + 300), fit only on dates strictly before the test date; first test date is the sixth slate date.

Summary: per sport, mean Brier difference (variant minus mid) with a game-clustered SE:

```
def bdiff(f): length as $n | (map((.y - f)*(.y - f) - (.y - .mid)*(.y - .mid))) as $v | ($v|add/$n) as $m | (to_entries | group_by(.value.g) | map((map($v[.key] - $m)|add)|.*.)|add|sqrt/$n) as $se | {d:$m, se:$se, z:($m/$se)};
```

### P9 16-leg replay

```
def pick(k; maxg): sort_by(0 - k) | reduce .[] as $r ({out:[], e:{}, g:{}}; if (.out|length) >= 16 then . elif .e[$r.ent] then . elif ((.g[$r.g] // 0) >= maxg) then . else .out += [$r] | .e[$r.ent] = true | .g[$r.g] = ((.g[$r.g] // 0) + 1) end) | .out;
def run(sel; k; maxg): group_by(.d) | map(map(select(sel)) | pick(k; maxg)) | map(select(length == 16)) | {slips, legs, hits, clean, exp_clean (sum over slips of the product of mids), mean_mid, mean_ask};
```

Pool: in-band, two-sided, not EMPTY_BOOK. NCAAB uses `ent = g` and at most one leg per game (its legs are nested game lines). NBA and NHL allow 4 per game; NBA + NHL mixed allows 3. Variants: TIGHT ranked by mid against all classes ranked by ask.

## Check values

- P1 NBA TIGHT: n 9,564, 117 games, hit 0.8772, mid 0.8773, ask 0.8857.
- P1 NHL TIGHT: n 1,589, hit 0.8918, mid 0.8735 (gap +0.0183, z 1.76).
- P6 NHL sport offset: Brier diff −0.000282 (SE 0.000234).
- P9 NBA + NHL: tight-mid 228 of 240, 7 clean; ask no gate 224 of 240, 4 clean.
- Shadow Dec 27: 1,883 rows; TIGHT NBA 1,066, NFL 113, NHL 102, NCAAF 4.
