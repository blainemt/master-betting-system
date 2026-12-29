# Round 94 — the model trails the ask in a small, dependent cohort

The strongest counterargument is that 48 paper sides come from only two NBA games on one date, including 21 pairs of opposite sides of the same market. Markets finalized by the cutoff may be unrepresentative. This result cannot establish lasting performance or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond these games. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29. Production code and configuration matched the frozen hashes, the holdout preregistration matched its first commit, and four forecast files matched their seals ([freeze verification](freeze_verification.json)).

At the 5:53 p.m. Pacific scoring cutoff, 48 previously unscored paper-candidate sides from Denver at Toronto and Orlando at Detroit had finalized binary Kalshi settlements. Model probabilities were recorded in the 10:59 a.m. paper candidate freeze; same-side native asks were recorded after T0 and before the scheduled 3:00 p.m. starts. The NBA forecast was generated before T0; the written holdout permits this observation timing. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 120 checked market tickers and checked source values, timing, prior-cohort exclusion, settlements and arithmetic.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Other NBA props | 48 | 2 | 1 | 21 | 0.44410 | 0.45431 | 0.45583 | +0.00346 | +0.00627 | +0.00018 / +0.00043 |
| All scored sides | 48 | 2 | 1 | 21 | 0.44410 | 0.45431 | 0.45583 | +0.00346 | +0.00627 | +0.00018 / +0.00043 |

There were 0 newly scored sides in the NBA p ≥ 0.95, NHL player-points NO, or NFL p 0.80–0.90 slices, and 0 other NHL or NFL sides. Date-clustered intervals are unavailable on one date. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in returned schedules, not every Kalshi market or source. Of 3,855 included sides in 12 checked final games with candidates, 3,641 had already been scored. Among 214 previously unscored sides, all 120 distinct tickers returned: 48 sides had finalized binary results, while 105 were active, 10 determined but not finalized, and 51 finalized scalar results. The latter 166 were excluded without imputation. No explicit void was identified among the checked sides. No excluded status changed during verification. The college basketball schedule may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 48 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
