# Round 102 — one game cannot establish an edge

The strongest counterargument to these scores is that all 29 paper sides came from one NBA game on one date, including 13 opposite-side market pairs and correlated player-prop rungs. Which sides entered depended on the settlement cutoff. This cannot establish a lasting advantage or disadvantage; one date cannot support a date-clustered confidence interval.

**DONE for this round; CURRENT 4 remains OPEN. Confidence: high** in the checked eligibility, counts and arithmetic; unknown for future performance. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29. The holdout file, production rule hashes and four forecast files matched their freeze records ([freeze verification](freeze_verification.json)).

At the 6:12 p.m. Pacific market-check cutoff, 29 previously unscored, binary-settled NBA prop sides from New Orleans at Portland qualified. Model probabilities were observed in the 10:59 a.m. Pacific paper candidate freeze, and same-side native Kalshi asks were recorded after T0 and before the scheduled 3:00 p.m. game start. The NBA forecast itself was generated before T0; the written holdout permits the later candidate observation. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 83 checked tickers and checked source values, timing, prior-cohort exclusion, settlements and arithmetic.

Negative model-minus-ask means the model had lower loss than the ask. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p ≥ 0.95 | 1 | 1 | 1 | 1 | 1.00000 | 0.77000 | 0.77000 | −0.05290 | −0.26036 | 0 / 0 |
| NBA props, model p below 0.95 | 28 | 1 | 1 | 12 | 0.43329 | 0.45373 | 0.45679 | +0.00212 | −0.00634 | −0.00023 / −0.00147 |

R_prod equals the ask by construction for the high-p side; the zero difference is arithmetic, not skill. There were 0 newly scored sides in the NHL player-points NO, other NHL props, NFL player props or NFL game-line slices. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in returned schedules, not every Kalshi market or source. Of 4,251 included sides in 13 checked final games with candidates, 4,097 had already been scored. Among the remaining 154 sides, 29 had finalized binary results; 125 were excluded at the market check: 48 active, 14 determined scalar, and 63 finalized scalar. None of the excluded sides changed status or result by independent verification. The college basketball schedule may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 29 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
