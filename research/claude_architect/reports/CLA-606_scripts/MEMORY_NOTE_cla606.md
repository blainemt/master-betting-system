---
name: cla606-nba05-live-sharp-oddsapi-threes-ladders-and-halftime-cells
description: "CLA-606 (Dec 28) NBA-05 live/sharp integration: Odds API NBA threes ladders readable with python (85 events Dec 16-26, no Pinnacle); book loses to Kalshi mid; zone index unpriced and null live; F-606a NO ceilings vs over-steam 53/54; halftime leg cells (YES 0 at half 64.6%, NO hot 68.9%)"
metadata:
  type: project
---

Pending memory note. The write guard blocked writing it into the memory folder during CLA-606, but an index line pointing to this file name was already appended to `index-nba-micro-stat-twins-and-prototypes.md`. Copy this file to `~/.claude/projects/-workspace-master-betting/memory/` to resolve that link, or delete the index line.

Report: `research/claude_architect/reports/cla-606_live_and_sharp_market_integration_opponent_corner_and_above.md`; folder `CLA-606_scripts/`.

- Sources: `data/odds_api_historical/event_odds/sport=nba/kind={open,close}`, 85 events each, Dec 16-26 PT.
  - The open snapshot is about T-24h. It has the main `player_threes` market only, and alternate totals and spreads only.
  - The close snapshot is about T-5 min. It has the alternates, 10 retail books, and no Pinnacle.
  - python3 with pyarrow reads them in seconds.
- Book Brier 0.1225 vs mid 0.1217 (85c+: 0.0755 vs 0.0736). A 50/50 blend ties the mid.
- The zone index is unpriced (corr -0.03 / 0.01). It is null in a halftime update.
- Live leg cells: YES with 0 makes at half 64.6% (175 legs); NO hot 68.9% (209); NO cold 95.5%.
- F-606a: NO ceilings against over-steam of at least 5 pp hit 53 of 54 (+9.5 ± 1.9).
- F-606b: LO-zone YES floors with a fresh zone state run +7.7 ± 1.9 vs mid (anti-veto only).
- 148 looks, 0 promotions.
- Trap: on the first run a dict key clash double-counted above-the-break attempts.
