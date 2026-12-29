# Round 93 — small held-out NBA cohort does not establish an edge

The strongest counterargument is that these 111 paper sides come from only three games on one date, including 49 pairs of opposite sides of the same market. Markets finalized by the scoring cutoff may be an unrepresentative subset. This result cannot establish lasting performance or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond these games. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29. Production code and configuration matched the frozen hashes, the holdout preregistration matched its first commit, and four forecast files matched their seals ([freeze verification](freeze_verification.json)).

At the 5:50 p.m. Pacific scoring cutoff, 111 previously unscored paper-candidate sides from Atlanta at New York, Denver at Toronto, and Orlando at Detroit had finalized binary Kalshi settlements. Model probabilities were recorded in the 10:59 a.m. paper candidate freeze; same-side native asks were recorded after T0 and before the scheduled 3:00 p.m. starts. The NBA forecast itself was generated before T0; the written holdout permits this observation timing. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 182 checked market tickers and checked source values, timing, prior-cohort exclusion, settlements and arithmetic.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Other NBA props | 111 | 3 | 1 | 49 | 0.45341 | 0.46314 | 0.46459 | −0.00628 | −0.00923 | −0.00123 / −0.00214 |
| All scored sides | 111 | 3 | 1 | 49 | 0.45341 | 0.46314 | 0.46459 | −0.00628 | −0.00923 | −0.00123 / −0.00214 |

There were 0 newly scored sides in the NBA p ≥ 0.95, NHL player-points NO, or NFL p 0.80–0.90 slices, and 0 other NHL or NFL sides. Date-clustered intervals are unavailable on one date. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in returned schedules, not every Kalshi market or source. Of 3,855 included sides in 12 checked final games with candidates, 3,530 had already been scored. Among 325 previously unscored sides, all 182 distinct tickers returned: 111 sides had finalized binary results, while 129 were active, 1 closed, 33 determined but not finalized, and 51 finalized scalar results. The latter 214 were excluded without imputation. No explicit void was identified among the checked sides. No excluded status changed during verification. The college basketball schedule may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 111 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
