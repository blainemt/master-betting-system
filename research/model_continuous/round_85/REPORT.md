# Round 85 — model worse than recorded asks on newly finalized NHL points sides

The strongest counterargument is that all 59 paper sides come from one game on one date, including 26 pairs of opposite sides of the same market. They are a selected, correlated batch, so these results cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond this game. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29; production code and configuration hashes matched the freeze, and the paper forecast files matched their pregame seal.

At approximately 5:08 p.m. Pacific, 59 previously unscored paper-candidate sides from Vancouver at Boston had finalized binary Kalshi settlements. The NHL forecast was generated before T0 and observed in the 10:59 a.m. paper candidate freeze; same-side native asks were recorded after T0 and before the 2:00 p.m. scheduled start. The written holdout permits this observation timing. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 33 scored tickers, checked source values, timestamps and prior-cohort exclusion, and recomputed the scores.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NHL player-points NO | 26 | 1 | 1 | 13 | 0.68702 | 0.68702 | 0.64769 | +0.02266 | +0.06357 | +0.02266 / +0.06357 |
| Other NHL props (points YES) | 33 | 1 | 1 | 14 | 0.25670 | 0.29213 | 0.31121 | +0.02155 | +0.05724 | +0.00665 / +0.01607 |
| All scored sides | 59 | 1 | 1 | 27 | 0.44633 | 0.46615 | 0.45949 | +0.02204 | +0.06003 | +0.01371 / +0.03700 |

R_prod equals the recorded model probability for points NO under the frozen exception. Date-clustered intervals are unavailable on one date. There were 0 newly scored NBA or NFL sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in the returned schedules, not every Kalshi market or source. Of 2,783 included sides in checked final games, 2,709 had already been scored. All 42 requested distinct tickers returned; among 74 previously unscored sides, 59 had finalized binary results and 15 had finalized scalar results and were excluded, not imputed. No explicit void was identified in those checked sides. The college basketball schedule returned 50 events and may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding all previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 59 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
