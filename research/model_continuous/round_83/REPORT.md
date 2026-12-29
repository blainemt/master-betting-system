# Round 83 — model worse than recorded asks on newly finalized sides

The strongest counterargument is that these 96 sides come from only two games on one date, including 41 pairs of opposite sides of the same market. They are a selected, correlated batch of markets that happened to finalize at this check. This result cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond this batch. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). The rule's T0 was 12:25:44 a.m. Pacific on November 29; production code and configuration hashes matched the freeze. The relevant paper forecast files matched their pregame seal.

At approximately 4:42 p.m. Pacific, 70 previously unscored paper-candidate sides from Phoenix at Utah and 26 from Seattle at San Francisco had finalized binary Kalshi settlements. Model probabilities were observed at the 10:59 a.m. paper candidate freeze; same-side native asks were recorded after T0 and before scheduled game start. The NBA forecast itself was generated before T0 and observed at the candidate freeze. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 55 scored tickers, checked candidate values, timing and prior-cohort exclusion, and recomputed the scores.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Other NBA props, p < 0.95 | 70 | 1 | 1 | 31 | 0.45218 | 0.46296 | 0.46457 | +0.01517 | +0.04195 | +0.00178 / +0.00461 |
| NFL props p 0.80–0.90 | 4 | 1 | 1 | 4 | 0.84250 | 0.85250 | 0.85250 | +0.00155 | +0.01073 | 0 / 0 |
| Other NFL props | 22 | 1 | 1 | 6 | 0.32318 | 0.32500 | 0.32500 | +0.00828 | +0.01791 | 0 / 0 |
| All scored sides | 96 | 2 | 1 | 41 | 0.43888 | 0.44758 | 0.44875 | +0.01303 | +0.03514 | +0.00130 / +0.00336 |

R_prod equals the ask for these NFL sides by construction, so the zeros are arithmetic, not skill. Date-clustered intervals are unavailable on one date. There were 0 newly scored NHL player-points NO sides, NBA props with p at least 0.95, other NHL sides, or game-line sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in the returned schedules, not every Kalshi market or source. Of 2,724 included sides in checked final games, 2,421 had already been scored. All 174 requested distinct tickers returned; among the 303 previously unscored sides, 96 were finalized and 207 were excluded: 170 active, 35 determined but not finalized, and 2 closed. Among the determined sides, 15 had scalar results and were not treated as binary settlements. The college basketball schedule returned 50 events and may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding all previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 96 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
