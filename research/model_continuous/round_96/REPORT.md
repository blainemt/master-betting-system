# Round 96 — one game cannot establish an edge

The strongest counterargument to the favorable score is that all 81 paper sides came from one NBA game, including 35 opposite-side ticker pairs and correlated player-prop rungs. Which markets were finalized at the check also selected the cohort. One date cannot supply a date-clustered interval; this is not evidence for certification or long-run profitability.

**DONE for this round; CURRENT 4 remains OPEN. Confidence: high** in the independently checked counts and arithmetic; unknown for future performance. The [preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). The original freeze was 12:25:44 a.m. Pacific on November 29. The holdout file, production rule hashes, and four forecast seals matched their frozen values ([freeze verification](freeze_verification.json)).

The 81 previously unscored binary-settled sides are NBA props from Orlando at Detroit. Their model probabilities were observed in the 10:59 a.m. Pacific paper candidate freeze; the same-side native Kalshi asks were captured after T0 and before the scheduled game start. The NBA forecast itself was generated before T0; the written holdout permits this observation timing. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 264 checked tickers and checked source values, timestamps, prior-cohort exclusion, settlement and arithmetic.

Negative model-minus-ask means the model had a lower loss than the ask. Log loss clips probabilities to [0.001, 0.999]. R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p below 0.95 | 81 | 1 | 1 | 36 | 0.44218 | 0.45135 | 0.45272 | −0.00542 | −0.01528 | −0.00119 / −0.00317 |

No newly scored sides fell in the NBA p ≥ 0.95, NHL player-points NO, other NHL props, NFL props or NFL game-line slices. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from the held-out count.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in returned schedules, not every Kalshi market or source. Of 4,251 included sides in 13 checked final games with candidates, 3,778 were previously scored. Of the remaining 473, 81 were scored; 392 were excluded at their market checks: 297 active, 26 inactive, 18 determined but not finalized, and 51 finalized with scalar results. Thirteen excluded sides became binary-finalized by independent verification and are left for the next round. The college basketball schedule may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 81 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
