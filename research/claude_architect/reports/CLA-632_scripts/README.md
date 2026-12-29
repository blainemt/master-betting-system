# CLA-632 scripts: MLB-04 quick-hook × steam × news × live third-pass state

Report: `../cla-632_live_and_sharp_market_integration_manager_third_time_through.md`.

Everything ran as inline single-quoted `jq` with absolute paths on 2026-12-28 between 05:48 and 05:56 PT. `python3` is refused in this runner, so `cla632_hook_live_sharp_shadow.py` is an **unrun** port of passes r1, r5 and r6 plus the shadow writer. No database was opened, no network call was made, and no file outside this directory was written. `R` = `/workspace/master-betting/research/claude_architect/reports`.

## Inputs (read only)

| File | Origin |
|---|---|
| `R/CLA-629_scripts/k_path_2026.jsonl` | 28,034 Kalshi strikeout legs with the price path (pre bid/ask, ask at T−60m, bid/ask at T−6h, candle count, quote and first-pitch timestamps), decoded by the sibling CLA-629 run |
| `R/CLA-496_scripts/f496_wf.jsonl` | 3,556 May–Sep 2026 starts with the as-of team cell (`cell` L/M/H/NA), team index `tq`, pitcher leash `ppa`/`pn`, batters faced `pa` |
| `R/CLA-447_scripts/f447.jsonl` | 4,423 Mar–Sep 2026 starts (batters faced, pitches, K) |
| `R/CLA-255_scripts/pg_2026.jsonl` | 20,800 pitcher-games (all appearances), used for rest gaps |

## Outputs

| File | What it is |
|---|---|
| `j632.jsonl` | k_path ⋈ f496_wf on date + game_pk + pitcher: 23,898 legs, 3,556 starts |
| `j632s.jsonl` | `j632` + per-start steam `s6` (Σ over rungs of mid_pre − mid_6h, in strikeouts), `s60` (Σ ask_pre − ask_60m), `ek` (ladder sum). Field `nr` is a bug (object key count), ignore it |
| `gap632.jsonl` | per pitcher-game: days since previous appearance `gap`, previous pitches `pnp`, appearance index `napp` |
| `all632.jsonl` | all 28,034 legs ⋈ f447 ⋈ gap632 |
| `r1_steam_cell.json` | leg class × steam bucket; class × cell × steam |
| `r2_c85_halves.json` | NO ceilings: half × cell × steam; L vs not-L within steam-down; z by date and by start |
| `r3_gap_news.json` | rest-gap class: start depth and leg residuals (its `sh18` field is a bug, 100 everywhere; corrected values in the report come from a separate pass) |
| `r4_live_survival.json` | P(22+ BF given 18), P(25+ given 21) by cell, month, leash third (descriptive, in-sample thirds) |
| `r5_live_survival_wf.json` | walk-forward (Jun–Sep) Brier of four survival predictors with date-clustered paired z |
| `r6_c85_steam_wf.json` | walk-forward NO-ceiling haircut by cell × steam and leash × steam |
| `r7_staleness.json` | candle count, quote age, width buckets |
| `r8_passthrough.json` | rung-level pass-through slope β of (y − mid_6h) on (mid_pre − mid_6h), date-clustered SE |
| `cla632_hook_live_sharp_shadow.py` | unrun Python port + shadow writer (schema `cla632_shadow_v1`) |

## Key programs (one line each when run)

Join (`j632.jsonl`):
```
cat R/CLA-496_scripts/f496_wf.jsonl R/CLA-629_scripts/k_path_2026.jsonl | jq -n -c 'reduce inputs as $r ({f:{},k:[]}; if $r.i != null then .k += [$r] else .f[$r.date+"_"+($r.gp|tostring)+"_"+($r.pid|tostring)] = $r end) | .f as $F | .k[] | . as $x | ($F[$x.date+"_"+($x.game_pk|tostring)+"_"+($x.pitcher|tostring)]) as $s | select($s != null) | {date, gp: .game_pk, pid: .pitcher, r: .rung, y, b: .yes_bid_pre, a: .yes_ask_pre, a60: .yes_ask_60m, a6: .yes_ask_6h, b6: .yes_bid_6h, age: (if .tip_ts and .quote_ts then ((.tip_ts - .quote_ts)/60|round) else null end), nc: .n_pre_candles, cell: $s.cell, tq: $s.tq, tn: $s.tn, ppa: $s.ppa, pn: $s.pn, pa: $s.pa, np: $s.np, k: $s.k}' > R/CLA-632_scripts/j632.jsonl
```

Steam (`j632s.jsonl`):
```
jq -s -c 'map(. + {m: ((.a + .b)/2), m6: (if .a6 != null and .b6 != null then ((.a6 + .b6)/2) else null end)}) | group_by(.date + "_" + (.gp|tostring) + "_" + (.pid|tostring)) | map((map(select(.m6 != null) | .m - .m6) | if length > 0 then add else null end) as $s6 | (map(select(.a60 != null) | .a - .a60) | if length > 0 then add else null end) as $s60 | (map(.m)|add) as $ek | .[] | . + {s6: $s6, s60: $s60, ek: $ek, nr: length}) | .[]' R/CLA-632_scripts/j632.jsonl > R/CLA-632_scripts/j632s.jsonl
```

Rest gaps (`gap632.jsonl`):
```
jq -s -c 'group_by(.pitcher) | map(sort_by(.game_date) | . as $a | range(0; length) as $i | $a[$i] + {gap: (if $i == 0 then null else ((($a[$i].game_date + "T00:00:00Z" | fromdateiso8601) - ($a[$i-1].game_date + "T00:00:00Z" | fromdateiso8601)) / 86400 | round) end), pnp: (if $i == 0 then null else $a[$i-1].pitches end), napp: $i}) | .[] | {k: (.game_date + "_" + (.game_pk|tostring) + "_" + (.pitcher|tostring)), gap, pnp, napp}' R/CLA-255_scripts/pg_2026.jsonl > R/CLA-632_scripts/gap632.jsonl
```

Shared helpers in passes r1–r7:
- steam bucket `sb`: `s6 <= -0.10` → D, `s6 >= 0.15` → U, else F, null → na.
- leg fold: `m >= 0.85` → F85 (YES floor, hit = y, p = m); `m <= 0.15` → C85 (NO ceiling, hit = 1 − y, p = 1 − m); else mid.
- `ex`: n, hit, mid, excess (points), date-clustered z = Σe / √Σ_d(Σ_d e)².

r5 (walk-forward survival) and r6 (walk-forward haircut) logic is mirrored in `pass_r5` / `pass_r6` of the Python port; the jq originals are printed in full in Appendix A of the report.

## Traps found this run

- Inside `.[] | . + {nr: length}` the `length` is the key count of the row object, not the group size.
- `map(select(...))|length / (.|length)` divides by the filtered length (precedence). Compute numerator and denominator separately.
- `$HS` built with `group_by(.sb) | map({key: .sb ...})` fails ("Cannot index array"): use `.[0].sb`.
- A `{L: .[0].cell == "L"}` object value needs parentheses.
- The CLA-166/CLA-629 leg panel contains no quote wider than 5c (`wide_false` everywhere), so width tests cannot run on it.
