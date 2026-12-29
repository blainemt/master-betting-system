# Round 99 — one game cannot establish an edge

The strongest counterargument to the favorable scores is that all 34 paper sides came from one NBA game, including 14 opposite-side market pairs and correlated player-prop rungs. The settlement cutoff selected which markets entered this round. One date cannot support a date-clustered confidence interval; this is not evidence of long-run profitability or a basis for certification.

**DONE for this round; CURRENT 4 remains OPEN. Confidence: high** in the checked eligibility, counts and arithmetic; unknown for future performance. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29. The holdout file, production rule hashes and four forecast files matched their freeze records ([freeze verification](freeze_verification.json)).

At the 6:05 p.m. Pacific market-check cutoff, 34 previously unscored, binary-settled NBA prop sides from New Orleans at Portland qualified. Model probabilities were observed in the 10:59 a.m. Pacific paper candidate freeze, and same-side native Kalshi asks were recorded after T0 and before the scheduled 3:00 p.m. game start. The NBA forecast itself was generated before T0; the written holdout permits the later candidate observation. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 166 checked tickers and checked source values, timing, prior-cohort exclusion, settlements and arithmetic.

Negative model-minus-ask means the model had a lower loss than the ask. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p below 0.95 | 34 | 1 | 1 | 14 | 0.43385 | 0.43715 | 0.43765 | −0.03324 | −0.07170 | −0.00533 / −0.01202 |

There were 0 newly scored sides in the NBA p ≥ 0.95, NHL player-points NO, other NHL props, NFL player props or NFL game-line slices. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in returned schedules, not every Kalshi market or source. Of 4,251 included sides in 13 checked final games with candidates, 3,951 had already been scored. Among the remaining 300 sides, 34 had finalized binary results; 266 were excluded at the market checks: 145 active, 26 inactive, 44 determined but not finalized, and 51 finalized scalar results. None of the excluded sides changed status or result by independent verification. The college basketball schedule may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 34 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
