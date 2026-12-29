The strongest counterargument is that an empty schedule cohort says nothing about whether short rest affects player props or whether a different rest interaction can beat Kalshi. It also does not prove that a Thanksgiving-to-Sunday turnaround never happened outside the checked seasons. **Verdict: BLOCKED; confidence: high in the recorded schedule overlap for the checked sources, unknown about any predictive or betting edge.**

The first remaining independent scout item proposes NFL player-yard unders when the player's team plays Thanksgiving Thursday and again the immediately following Sunday. The [preregistered schedule audit](PREREG.md) found **0 eligible teams in each of the six seasons 2021–2026**. Both the local nflverse schedule and the current ESPN scoreboard agree on the event IDs, home and away teams, and Eastern dates of all **84 checked games** across those Thanksgiving Thursdays and following Sundays. The sources are not established as independent original-publication records. The ESPN event statuses were final for 74 games and scheduled for 10 Sunday games in 2026 at capture; the future schedule can change. We did not establish actual kickoff times or an archival issuance chain. The primary [NFL Week 12 release](https://media.nfl.com/content/dam/communications/football-communications/2026/weekly-preview/11%2024%2026%20Week%2012%20NFL%20Preview.pdf) corroborates the three 2026 Thanksgiving matchups. The [nflverse schedule dictionary](https://nflreadr.nflverse.com/articles/dictionary_schedules.html) documents its game-date and Eastern-time fields.

| Season | Thanksgiving date | Thursday teams | Following Sunday date | Sunday teams | Overlap |
|---|---|---:|---|---:|---:|
| 2021 | Nov 25 | 6 | Nov 28 | 22 | 0 |
| 2022 | Nov 24 | 6 | Nov 27 | 24 | 0 |
| 2023 | Nov 23 | 6 | Nov 26 | 22 | 0 |
| 2024 | Nov 28 | 6 | Dec 1 | 22 | 0 |
| 2025 | Nov 27 | 6 | Nov 30 | 22 | 0 |
| 2026 | Nov 26 | 6 | Nov 29 | 20 | 0 |

Team lists, event IDs, per-event statuses, the source fingerprint, timestamps and the feed URLs are in [schedule_audit.json](schedule_audit.json); [schedule_audit.py](schedule_audit.py) reads schedule fields rather than scores or odds. An initial cross-check exposed ESPN's `LAR` versus nflverse's `LA` team code; the saved run normalizes it and matches every checked event. Independent verification recomputed the source hash, checked event identities against the local source, and reproduced the six empty overlaps and 84-game count. The audit covers the two specified dates, not a complete league-history census.

The [NFL factors documentation](../../nfl_factors/FEATURES.md) describes historical weekly player data and short-rest features, but notes that some data's precise historical release times are unverified. A [prior NFL props report](../../codex_buckwild_2026-11-17/lanes/nfl_props/round_54/REPORT.md) did not establish a matched, authenticated pregame native-price and settlement chain for its historical route. Neither proves that suitable records cannot exist elsewhere. Here the specified schedule cohort itself is empty, so no player outcome, model, quote or settlement was evaluated.

This round made **0 real-Kalshi OOS comparisons across 0 games and 0 dates**, and promoted **0 models or policies**. No segment Brier or log loss was measured, so the scoreboard is unchanged. No bets, orders, RFQs, spending, Firecrawl calls, live database writes or production changes were made.

Next, move to the next open queue item. A separate, untested player-role concentration × recent short-rest exposure idea is recorded in the [coach's note](COACH_AS_BLAINE.md), backlog and scout queue; it must not be represented as a result from this empty cohort. Before testing that distinct idea, authenticate prequote participation and role, seal the complete model and cohort, and join native asks, depth and settlements under the unchanged gates.

VERDICT_SUMMARY: BLOCKED; 0 eligible Thanksgiving-to-Sunday teams across 6 checked seasons, 0 real-Kalshi OOS comparisons across 0 games and 0 dates, and 0 models or policies promoted; confidence: high.
