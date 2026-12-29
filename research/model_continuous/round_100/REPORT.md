# Round 100 — the model lost to the ask on one game's remaining sides

The strongest counterargument is that all 83 sides came from one NBA game on one date, including 35 opposite-side market pairs and correlated player-prop rungs. The settlement cutoff selected which sides entered this round. These observations cannot establish a lasting disadvantage or an edge, and one date cannot support a date-clustered confidence interval.

**DONE for this round; CURRENT 4 remains OPEN. Confidence: high** in the checked counts, eligibility and arithmetic; unknown for future performance. We continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) under this round's [preregistration](PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29; the holdout file, rule hashes and four forecast files matched their freeze records ([freeze verification](freeze_verification.json)).

At the 6:07 p.m. Pacific market-check cutoff, 83 previously unscored, binary-settled NBA prop sides from New Orleans at Portland qualified. Model probabilities were observed in the 10:59 a.m. Pacific paper candidate freeze, and same-side native Kalshi asks were recorded after T0 and before the scheduled 3:00 p.m. game start. The NBA forecast itself was generated before T0; the written holdout permits the later candidate observation. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 146 checked tickers and checked source values, timestamps, prior-cohort exclusion, settlements and arithmetic.

Negative model-minus-ask means the model had lower loss than the ask. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p ≥ 0.95 | 3 | 1 | 1 | 1 | 1.00000 | 0.65000 | 0.65000 | +0.45917 | +4.02546 | 0 / 0 |
| NBA props, model p below 0.95 | 80 | 1 | 1 | 34 | 0.40814 | 0.43086 | 0.43425 | +0.01113 | +0.12804 | +0.00036 / −0.00126 |

The three high-p sides are rungs for the same player, not independent observations. R_prod equals the ask by construction for these sides; the zero difference is arithmetic, not skill. There were 0 newly scored sides in the NHL player-points NO, other NHL props, NFL props or NFL game-line slices. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in returned schedules, not every Kalshi market or source. Of 4,251 included sides in 13 checked final games with candidates, 3,985 had already been scored. Among the remaining 266 sides, 83 had finalized binary results; 183 were excluded at the market checks: 106 active, 26 inactive and 51 finalized with scalar results. None of the excluded sides changed status or result by independent verification. The college basketball schedule may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 83 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
