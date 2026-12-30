# NBA main-line gap and NCAAB main-line totals — Dec 29, 2026

Research only. Holdout (slates on or after 2026-12-28) was not used. No live wiring.

## NBA

Multi-season sportsbook main prop lines, Oct 24, 2023 through Apr 12, 2026, graded on player box scores. 72,950 player-market groups. Walk-forward: train 2023-24, test 2024-25; train through 2024-25, test 2025-26. Out-of-sample n = 47,869.

Features tested: rest, back-to-backs, travel, time-zone shift, vacated minutes (lineup/injury proxy), opponent vacated minutes, pace, team and opponent net rating, referee crew, line and price movement, projected minutes and minutes trend, recent form versus the line, starter and role.

Market movement barely exists in this file: the consensus line never changed between the earliest and latest snapshot, and the no-vig price moved by more than half a point on 2.4% of groups.

| Coverage | Market favorite | 2024-25 | 2025-26 | vs 75% |
|---|---:|---:|---:|---:|
| 100% | 55.1% | 55.2% | 55.1% | -19.9 pts |
| 50% | 58.1% | 58.3% | 57.9% | -16.9 pts |
| 35% | 60.1% | 60.5% | 59.7% | -14.9 pts |
| 25% | 61.2% | 61.5% | 61.0% | -13.8 pts |
| 10% | 64.4% | 65.1% | 63.6% | -10.6 pts |
| 5% | 66.8% | 69.5% | 63.9% | -8.2 pts |

Feature models did not beat the market favorite: logistic 55.1%, gradient boosting 54.8%, favorite 55.1%.

79 selective filters were tested. Best: top 5% strength, threes, favorite is the under, 70.2% (n=1,223), 73.1% in 2024-25 and 67.1% in 2025-26. No filter reached 75%. BH q versus 75% is 1.0 for every filter.

Kalshi NBA main lines, pre-holdout Dec 23-27, for comparison: 57.3% at full coverage, 62.6% at 50%, 63.8% at 35%, 64.7% at 25%, 67.4% at 10%.

## NCAAB totals

Point-in-time opponent-adjusted efficiency, tempo and Four Factors from team box scores, using only earlier games in the same season. Closing totals, seasons 2018-2020 and 2024-2027 through Dec 27. Walk-forward by season.

| Coverage | Adjusted tempo + efficiency | Tempo mismatch | Four Factors | All adjusted |
|---|---:|---:|---:|---:|
| 100% | 50.1% | 49.8% | 50.1% | 49.8% |
| 50% | 49.8% | 49.5% | 50.1% | 50.5% |
| 35% | 49.8% | 49.6% | 50.1% | 50.7% |
| 25% | 50.2% | 50.5% | 50.2% | 50.4% |
| 10% | 51.8% | 50.9% | 49.9% | 51.7% |
| 5% | 53.1% | 51.4% | 49.5% | 51.4% |

Main-total side stays near 50% at every coverage level. The 75% target is not reached.

Spread against the closing spread, same ratings: 49.9% overall, 53.1% in the top 5% of model gap. This is the closing spread side, not the Kalshi alt-rung selective rule, which previously held above 80% in the top 35%.

## Paid feeds

KenPom, Cleaning the Glass, Basketball Index, Evolving-Hockey and PFF snapshots exist for Dec 26, 27 and 28, 2026 only. Newest snapshot is Dec 28. KenPom Dec 26 and Dec 28 files are byte-identical.

KenPom Dec 26 adjusted ratings versus box-score adjusted ratings as of Dec 27, 275 matched teams: correlation 0.971 adjusted offense, 0.968 adjusted defense, 0.974 adjusted margin, 0.950 adjusted tempo. The multi-season reconstruction already carries the KenPom signal, and it did not lift totals.

Cleaning the Glass and Basketball Index have no historical snapshots covering the 2023-2026 prop seasons, so they could not be joined point-in-time to the NBA multi-season test. Lineup effects were proxied by vacated minutes.

Lake tables: data/lake/layer=bronze/paid_feeds, layer=silver/paid_feeds, layer=gold/paid_feeds.

## Decision

No winner. Nothing wired into v2. Best NBA selective candidate and the NCAAB totals candidate are in shadow: research/creative/nba_mainline/shadow_candidates.json. No holdout check, because there was no winner.
