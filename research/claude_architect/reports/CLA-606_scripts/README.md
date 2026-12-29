# CLA-606 scripts (NBA-05 x sharp books x injury x live state)

Python ran in this session (`python3 -c "print(1)"` returned 1; pyarrow 26.0.0, pandas 3.0.6). Everything here was executed on 2026-12-28 PT unless marked otherwise. No SQLite file was opened. Every row with slate date >= 2026-12-27 is dropped.

Run order (absolute paths, from anywhere):

1. `python3 extract_oddsapi_nba.py` reads `data/odds_api_historical/event_odds/sport=nba/kind={open,close}/*.parquet` (85 events each, Dec 16-26 PT; open snapshot about 24 h before tip with main `player_threes` only; close about 5 min before tip with `player_threes_alternate`). Writes `oa_markets.json`, `oa_games.jsonl`, `oa_threes.jsonl` (1,088 player-events; per-player no-vig consensus ladder `lad` = P(threes >= k), median over books). Known defect: open snapshots carry only `alternate_totals`/`alternate_spreads`, not `totals`/`spreads`, so `oa_games.jsonl` open totals are null; the game-line steam test was not run from this file.
2. `python3 cla606_analysis.py` writes `half606.jsonl` (3,643 player-games, Nov 4 - Dec 25, first/second-half threes by zone from ESPN play-by-play, with as-of `lz`), `legs606_book.jsonl` (2,150 threes legs joined to the close ladder), `cla606_results.json` (every table in the report). First run had a key clash (`a1` counted twice for above-the-break shots); fixed before the numbers in the report (`run2.log`).
3. Team-game clustered recomputation and the live-state leg cells were run as inline `jq` one-liners; bodies are in the report, sections 4.2 and 4.4.
4. `python3 nba05_live_gate.py --selftest` runs the shadow gate on seven fixture legs (PASS, 7 of 7).

Re-implemented `lz` (zone_index in `cla606_analysis.py`) matches `CLA-232_scripts/legs232.jsonl` `lz` at r = 0.9994 on 3,126 joined legs (mean absolute difference 0.0014).

Traps:
- Cluster counts: Odds API dates are only seven slates with legs; several cells have 4-9 clusters and print absurd z values (z 15-30). Treat any cell with C < 10 as unreadable.
- One-sided alternate rungs are stripped with a flat 0.96 factor; the book ladder therefore runs about 2 points low on NO ceilings. The book-vs-mid comparison is biased against the book by that amount.
- The line-change proxy assigns +/-15 pp to any main-line change between open and close.
