# Round 97 — the model lost to the ask on a small holdout

The strongest counterargument to the result is that these 20 sides came from only two NBA games on one date, with nine opposite-side pairs and correlated player-prop rungs. The settlement check also selected which markets entered this round. The result is too small and dependent to establish a lasting disadvantage or an edge, and one date cannot support a date-clustered confidence interval.

**DONE for this round; CURRENT 4 remains OPEN. Confidence: high** in the verified eligibility, counts and arithmetic; unknown for future performance. We continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) under this round's [preregistration](PREREG.md). The rule freeze was 12:25:44 a.m. Pacific on November 29; the holdout file, rule hashes and four forecast seals matched their frozen values ([verification](freeze_verification.json)).

The 20 previously unscored, binary-settled paper sides are NBA props: 18 from Orlando at Detroit and two from New Orleans at Portland. Their model probabilities were observed in the 10:59 a.m. Pacific paper candidate freeze, and their same-side native Kalshi asks were recorded after the rule freeze and before scheduled game start. The NBA forecast itself was generated before the rule freeze; the written holdout permits the later candidate observation. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 218 checked tickers and checked source values, timestamps, previous-cohort exclusion, settlements and arithmetic.

Negative model-minus-ask means the model had lower loss than the ask; here both differences are positive. Log loss clips probabilities to [0.001, 0.999]. R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p below 0.95 | 20 | 2 | 1 | 9 | 0.45540 | 0.46462 | 0.46600 | +0.02307 | +0.04979 | +0.00218 / +0.00516 |

No newly scored sides fell in the NBA p ≥ 0.95, NHL player-points NO, other NHL props, NFL props or NFL game-line slices. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from the held-out count.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in returned schedules, not every Kalshi market or source. Of 4,251 included sides in 13 checked final games with candidates, 3,859 were previously scored. Of the remaining 392, 20 were scored and 372 excluded at the market check: 295 active, 26 inactive and 51 finalized with scalar results. None of the excluded sides changed status or result by independent verification. The college basketball schedule may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 20 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
