# Round 81 — model worse than the ask on newly finalized NFL sides

The strongest counterargument is that all 20 paper sides come from one game on one date, including nine pairs of opposite sides of the same market. The finalized markets may be an unrepresentative subset. This cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond this game. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). The original rule was committed at 12:25:44 a.m. Pacific on November 29, and the production code and configuration hashes matched the freeze. The relevant paper forecast files matched their pregame seal.

At approximately 4:37 p.m. Pacific, 20 previously unscored paper-candidate sides from Seattle at San Francisco had finalized binary Kalshi settlements. Model probabilities were observed at the 10:59 a.m. paper candidate freeze, and same-side native asks were fetched after T0 and before the 1:25 p.m. scheduled start. A recorded ask is not a fill. The [independent verification](verification.json) re-requested all 11 scored tickers, checked source values, timestamps and prior-cohort exclusion, and recomputed the metrics.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Other NFL props | 13 | 1 | 1 | 6 | 0.47389 | 0.47846 | 0.47846 | −0.00010 | +0.00693 | 0 / 0 |
| NFL game lines | 7 | 1 | 1 | 3 | 0.49347 | 0.44429 | 0.44429 | +0.17177 | +0.40449 | 0 / 0 |
| All scored sides | 20 | 1 | 1 | 9 | 0.48074 | 0.46650 | 0.46650 | +0.06006 | +0.14608 | 0 / 0 |

R_prod equals the ask for these NFL sides by construction, so the zeros are arithmetic, not skill. Date-clustered intervals are unavailable on one date. There were 0 newly scored NBA, NHL, or NFL prop sides with p between 0.80 and 0.90. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in the returned schedules, not every Kalshi market or source. Of 2,724 included sides in checked final games, 2,276 had already been scored. All 252 requested distinct tickers returned; among the 448 previously unscored sides, 20 were finalized and 428 were excluded: 413 active and 15 inactive. No void was observed among checked sides. The college basketball schedule returned 50 events and may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding all previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 20 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
