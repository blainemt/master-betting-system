# Round 82 — model worse than recorded asks on newly finalized sides

The strongest counterargument is that the 125 sides come from only two games on one date, with 58 pairs of opposite sides of the same market. They are a selected, correlated batch of markets that happened to finalize at this check. These results cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond this batch. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). The rule's T0 was 12:25:44 a.m. Pacific on November 29; production code and configuration hashes matched the freeze. The relevant paper forecast files matched their pregame seal.

At approximately 4:39 p.m. Pacific, 12 previously unscored paper-candidate sides from Phoenix at Utah and 113 from Seattle at San Francisco had finalized binary Kalshi settlements. Model probabilities were observed at the 10:59 a.m. paper candidate freeze; the same-side native asks were recorded after T0 and before scheduled game start. The NBA forecast itself was generated before T0 and observed at the candidate freeze. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 67 scored tickers, checked candidate values, timing and prior-cohort exclusion, and recomputed the scores.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Other NBA props | 12 | 1 | 1 | 6 | 0.50000 | 0.51450 | 0.51667 | +0.02862 | +0.06053 | +0.00327 / +0.00717 |
| NFL props p 0.80–0.90 | 3 | 1 | 1 | 2 | 0.85833 | 0.79333 | 0.79333 | +0.03396 | +0.11843 | 0 / 0 |
| Other NFL props | 38 | 1 | 1 | 17 | 0.43737 | 0.45000 | 0.45000 | +0.03239 | +0.07506 | 0 / 0 |
| NFL game lines | 72 | 1 | 1 | 33 | 0.49653 | 0.46972 | 0.46972 | +0.13261 | +0.30352 | 0 / 0 |
| All scored sides | 125 | 2 | 1 | 58 | 0.48756 | 0.47579 | 0.47600 | +0.08979 | +0.20630 | +0.00031 / +0.00069 |

R_prod equals the ask for these NFL sides by construction, so the zeros are arithmetic, not skill. Date-clustered intervals are unavailable on one date. There were 0 newly scored NHL player-points NO sides and 0 NBA prop sides with p at least 0.95. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in the returned schedules, not every Kalshi market or source. Of 2,724 included sides in checked final games, 2,296 had already been scored. All 241 requested distinct tickers returned; among the 428 previously unscored sides, 125 were finalized and 303 were excluded: 221 active, 65 determined but not finalized, 15 inactive, and 2 closed. No void was observed among checked sides. The college basketball schedule returned 50 events and may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding all previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 125 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
