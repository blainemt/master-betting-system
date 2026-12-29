# Round 84 — model worse than recorded asks on newly finalized sides

The strongest counterargument is that these 192 paper sides come from only two games on one date, including 82 pairs of opposite sides of the same market. They are a selected, correlated batch of markets that happened to finalize at this check. This result cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond this batch. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). The rule's T0 was 12:25:44 a.m. Pacific on November 29; the production code and configuration hashes matched the freeze. The relevant paper forecast files matched their pregame seal.

At approximately 5:00 p.m. Pacific, 36 previously unscored paper-candidate sides from Phoenix at Utah and 156 from Seattle at San Francisco had finalized binary Kalshi settlements. Model probabilities were observed at the 10:59 a.m. paper candidate freeze; same-side native asks were recorded after T0 and before scheduled game start. The NBA forecast itself was generated before T0 and observed at the candidate freeze, which the written holdout permits. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 110 scored tickers, checked candidate values, timing and prior-cohort exclusion, and recomputed the scores.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Other NBA props, p < 0.95 | 36 | 1 | 1 | 18 | 0.50000 | 0.52417 | 0.52778 | +0.00221 | +0.01616 | −0.00185 / −0.00123 |
| NFL props p 0.80–0.90 | 15 | 1 | 1 | 11 | 0.83197 | 0.77533 | 0.77533 | +0.07063 | +0.17823 | 0 / 0 |
| Other NFL props | 141 | 1 | 1 | 53 | 0.38697 | 0.39326 | 0.39326 | +0.04382 | +0.10123 | 0 / 0 |
| All scored sides | 192 | 2 | 1 | 82 | 0.44293 | 0.44766 | 0.44833 | +0.03812 | +0.09130 | −0.00035 / −0.00023 |

R_prod equals the ask for these NFL sides by construction, so the zeros are arithmetic, not skill. Date-clustered intervals are unavailable on one date. There were 0 newly scored NHL player-points NO sides, NBA props with p at least 0.95, other NHL sides, or game-line sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in the returned schedules, not every Kalshi market or source. Of 2,783 included sides in checked final games, 2,517 had already been scored. All 152 requested distinct tickers returned; among the 266 previously unscored sides, 192 were finalized binary results and 74 were excluded: 59 inactive and 15 finalized scalar results. No explicit void result was identified among these checked sides; scalar and inactive results were not imputed. The college basketball schedule returned 50 events and may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding all previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 192 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
