---
name: cla594-nfl-odds-api-line-paths-and-pressure-steam-null
description: CLA-594 (Dec 28) first NFL steam pass-through from Odds API snapshot parquets (802 games 2024-26); early moves pass through, late moves do not; NFL-04 pressure x steam null; QB-change re-key gate; ESPN NFL summary injuries are look-ahead; reusable line-path file
metadata:
  type: project
---

(Pending copy: the session's write guard blocked writing this into the memory folder, but its index line was already appended to MEMORY.md. Move this file to memory/cla594-nfl-odds-api-line-paths-and-pressure-steam-null.md.)

Report: `research/claude_architect/reports/cla-594_live_and_sharp_market_integration_time_to_throw_vs_opponent.md`; scripts in `CLA-594_scripts/`.

**Reusable:** `CLA-594_scripts/nfl_lines_v2.jsonl` = 802 NFL games (Sep 2024 to Dec 26 2026) joined to nflverse `game_id`, with the full pregame consensus and Pinnacle spread/total path and early (>= 40 h), build (>= 2 h) and close lines. Built from `data/odds_api_historical/game_snapshots/sport=nfl/*.parquet` with pyarrow.

**Traps:**
- The archive's first snapshot is a preseason line (median 57 days before kick).
- Near-kick cadence is sparse (median 2 snapshots between T-6h and T-0.5h).
- ESPN NFL summary `injuries` items are 85% stamped after kickoff (median 15.8 days), so they are look-ahead.

**Findings:**
- An early-to-close move of 1 point or more against a tail leg passes through about one for one (88.2% vs 90.0% stale, 431 games). A build-to-close move does not (90.3% vs 90.0%).
- Pressure x line move on QB legs is null (12,930 legs).
- QB-change games move more (1.50 vs 0.96 implied points) but not later.
- First-half sacks do not predict second-half passing; halftime margin does (t −4.6).

**How to apply:** treat NFL steam as a re-quote trigger, not a shift; re-key QB-specific tags on a starter change. Related: nfl-hold-pressure-twins-and-sack-under-leg-findings, steam-to-leg-extracts-and-pass-through-findings.
