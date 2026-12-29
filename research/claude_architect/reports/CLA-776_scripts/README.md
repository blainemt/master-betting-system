# CLA-776 scripts

Supports `../cla-776_live_and_sharp_market_integration_follow_through_on_report_c.md`. Dec 28, 2026, 10:28–10:55 AM PT. Every script was executed with `python3` (stdlib only). No database, parquet, network, order or RFQ. Outcomes only for games dated Dec 26 or earlier (44 Dec 27 ticker legs dropped from `pl732.jsonl`).

Run from `/workspace/master-betting`, absolute paths, in order:

| Script | Output | Check value |
|---|---|---|
| `a1_build.py` | `p776.jsonl` | 10,158 rows; 2,231 of 2,769 NBA player-NO copies carry the as-of forecast; 9,508 l765-joined |
| `a2_no_ceiling_lint.py` | `a2_out.json`, `a2_nba_no_unique.jsonl` | 1,182 forecast-matched unique NO legs; L1 flags 17 (hit 0.7059, ask 0.7082) |
| `a3_intraday_forecast_motion.py` | `a3_out.json` | 4,526 player-days; mean moved 581; injury changed 255 |
| `a4_news_copies_cap.py` | `a4_out.json`, `a4_copies.jsonl` | 9,426 timed copies; Dec 25–26 news added on 373 legs |
| `a4b_copy_se.py` | `a4b_out.json` | rank 4+ copies 1,031, gap −3.43 pp, game SE 2.88 |
| `a5_intraslate_ltt.py` | `a5_out.json` | naive live-only alarms 0; hand-rule share 1.0 |
| `a6_dec25_cluster.py` | `a6_out.json` | DJJ 8+ REB NO: 8 timed copies, 96c then 85c |
| `a7_gate_replay.py` | `a7_out.json` | new rules after hand: 2,102 copies, −3.14 pp, SE 1.59 |
| `cla776_reuse_recert_gate.py` | stdout | "12 assert statements passed" |

## Time-base notes (read before reusing any timing field)

- `pl732.pt` = Pacific wall clock read as UTC (jq `mktime` ignores `%z`), on every date and source. True epoch = `pt + 28800`.
- `CLA-765_scripts/l765.jsonl` `T` (and `CLA-708_scripts/j708n.jsonl` `T`) are true epochs on Dec 3–22, but wall clock as UTC on Dec 25–26 and 343 Dec 23 rows: the `2026-12-25 16:50:59.xxx-08:00` layout has `.` at character 19, so the CLA-708 `tz` helper returns 0. Their teammate-news windows are 8 h early on those rows. `lead` (logged minutes to start) is correct everywhere.
- `p776.t` is the corrected true epoch; `t_src` says how it was derived.
- Ledger `pl` reads `"Name: 6+ rebounds (NO)"` from Dec 17; split on `:` before matching names.
- Teammate news "new since first copy" must ignore relists (`first_row` false with `prev_tier` OUT/DOUBTFUL).
