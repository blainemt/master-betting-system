# Round 91 — raw model worse than recorded asks on newly settled NBA props

The strongest counterargument is that these 139 paper sides come from only two games on one date, including 57 pairs of opposite sides of the same market. Markets finalized by the check may be an unrepresentative subset. This result cannot establish long-term performance or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond these games. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29; production code and configuration hashes matched the freeze, and the four checked forecast files matched their pregame seal ([verification](freeze_verification.json)).

At approximately 5:33 p.m. Pacific, 139 previously unscored paper-candidate sides from Atlanta at New York and Denver at Toronto had finalized binary Kalshi settlements. Model probabilities were recorded in the 10:59 a.m. paper candidate freeze; same-side native asks were recorded after T0 and before the scheduled 3:00 p.m. starts. The NBA forecast itself was generated before T0, while the written holdout permits this observation timing. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 382 checked market tickers, checked source values, timestamps and prior-cohort exclusion, and recomputed the scores.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p ≥ 0.95 | 14 | 1 | 1 | 11 | 1.00000 | 0.54429 | 0.54429 | +0.05379 | +0.98313 | 0 / 0 |
| Other NBA props | 125 | 2 | 1 | 47 | 0.36112 | 0.41931 | 0.42800 | +0.01839 | +0.13613 | −0.00201 / −0.00509 |
| All scored sides | 139 | 2 | 1 | 58 | 0.42547 | 0.43189 | 0.43971 | +0.02195 | +0.22144 | −0.00181 / −0.00458 |

R_prod equals the ask by construction in the ≥0.95 slice, so its zero differences are arithmetic, not skill. Date-clustered intervals are unavailable on one date. There were 0 newly scored NHL or NFL sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in the returned schedules, not every Kalshi market or source. Of 3,520 included sides in 11 checked final games with candidates, 2,834 had already been scored. Among 686 previously unscored sides, all 382 distinct tickers returned: 139 sides had finalized binary results, while 443 were active, 36 inactive, 53 determined but not finalized, and 15 finalized scalar results; the latter 547 were excluded without imputation. No explicit void was identified among those checked sides. The college basketball schedule returned 50 events and may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 139 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
