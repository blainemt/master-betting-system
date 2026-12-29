# Round 90 — model worse than recorded asks on newly settled NBA props

The strongest counterargument is that these 66 paper sides come from one game on one date, including 29 pairs of opposite sides of the same market. Markets that settled by the check may be an unrepresentative subset. This result cannot establish long-term performance or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond this game. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29; production code and configuration hashes matched the freeze, and the four checked forecast files matched their pregame seal ([verification](freeze_verification.json)).

At approximately 5:28 p.m. Pacific, 66 previously unscored paper-candidate sides from Atlanta at New York had finalized binary Kalshi settlements. Model probabilities were recorded in the 10:59 a.m. paper candidate freeze; same-side native asks were recorded after T0 and before the scheduled 3:00 p.m. start. The NBA forecast itself was generated before T0, while the written holdout permits this observation timing. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 210 checked market tickers, checked source values, timestamps and prior-cohort exclusion, and recomputed the scores.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p ≥ 0.95 | 1 | 1 | 1 | 0 | 1.00000 | 0.09000 | 0.09000 | +0.99190 | +6.81344 | 0 / 0 |
| Other NBA props | 65 | 1 | 1 | 29 | 0.45748 | 0.46891 | 0.47062 | +0.03811 | +0.08724 | +0.00408 / +0.00992 |
| All scored sides | 66 | 1 | 1 | 29 | 0.46570 | 0.46317 | 0.46485 | +0.05257 | +0.18916 | +0.00402 / +0.00977 |

R_prod equals the ask by construction in the ≥0.95 slice, so its zero differences are arithmetic, not skill. Date-clustered intervals are unavailable on one date. There were 0 newly scored NHL or NFL sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in the returned schedules, not every Kalshi market or source. Of 3,148 included sides in 10 checked final games with candidates, 2,768 had already been scored. Among 380 previously unscored sides, all 210 distinct tickers returned: 66 sides had binary results, while 263 were active, 36 inactive and 15 finalized scalar results; the latter 314 were excluded without imputation. No explicit void was identified among those checked sides. The college basketball schedule returned 50 events and may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 66 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
