# Round 80 — model worse than the ask on newly finalized NBA sides

The strongest counterargument is that these 19 paper sides come from only one game on one date, including eight pairs of opposite sides of the same market. They are dependent, and the markets finalized at this check may be an unrepresentative subset. This result cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond this game. The unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) was first committed at 12:25:44 a.m. Pacific on November 29. The production code and configuration hashes match the freeze. The [round preregistration](PREREG.md) was written before the status and settlement check.

At approximately 4:35 p.m. Pacific, 19 previously unscored paper-candidate sides from Phoenix at Utah had finalized binary Kalshi settlements. The model probabilities were observed at the 10:59 a.m. paper candidate freeze and same-side native asks were fetched before the 2:00 p.m. scheduled start; both observations were after T0. The NBA forecast was generated before T0 and observed again at the paper freeze afterward, which the written inclusion rule permits; it was not newly generated after T0. The relevant forecast files match their pregame seal. A recorded ask is not a fill. The [independent verification](verification.json) re-requested all 11 scored market tickers, checked source values, timestamps and prior-cohort exclusion, and recomputed the metrics.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Other NBA props, p < 0.95 | 19 | 1 | 1 | 8 | 0.43227 | 0.44220 | 0.44368 | +0.01059 | +0.01793 | +0.00110 / +0.00191 |

This is the entire new cohort. Date-clustered intervals are unavailable on one date. There were 0 newly scored NBA p ≥ 0.95, NFL p 0.80–0.90, NHL, other NFL, or game-line sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in the returned schedules, not every Kalshi market or source. Of 2,409 included sides in checked final games, 2,257 had already been scored. All 83 requested distinct tickers returned; among the 152 previously unscored sides, 19 were finalized and 133 were excluded: 118 active and 15 inactive. No void was observed among the checked candidates. The college basketball schedule returned 50 events and may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule without rescoring prior ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 19 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
