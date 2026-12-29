# Round 92 — raw NBA model worse than recorded asks on this cohort

The strongest counterargument is that these 557 paper sides come from only three games on one date, including 251 opposite-side pairs. The markets finalized by the scoring cutoff may be an unrepresentative subset. This result cannot establish long-term performance or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond these games. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29. The production code and configuration hashes matched the freeze, the holdout preregistration was unchanged, and four forecast files matched their seals ([freeze verification](freeze_verification.json)).

At the 5:47 p.m. Pacific scoring cutoff, 557 previously unscored paper-candidate sides from Atlanta at New York, Denver at Toronto, and Orlando at Detroit had finalized binary Kalshi settlements. Model probabilities were recorded in the 10:59 a.m. paper candidate freeze; same-side native asks were recorded after T0 and before scheduled game starts. The NBA forecast itself was generated before T0; the written holdout permits this observation timing. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 488 checked market tickers and checked source values, timing, prior-cohort exclusion and arithmetic.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p ≥ 0.95 | 1 | 1 | 1 | 1 | 0.95340 | 0.87000 | 0.87000 | −0.01473 | −0.09154 | 0 / 0 |
| Other NBA props | 556 | 3 | 1 | 253 | 0.45773 | 0.46869 | 0.47032 | +0.00466 | +0.00743 | −0.00026 / −0.00086 |
| All scored sides | 557 | 3 | 1 | 254 | 0.45862 | 0.46941 | 0.47104 | +0.00463 | +0.00725 | −0.00026 / −0.00086 |

R_prod equals the ask by construction in the ≥0.95 slice, so its zero differences are arithmetic, not skill. Date-clustered intervals are unavailable on one date. There were 0 newly scored NHL or NFL sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in returned schedules, not every Kalshi market or source. Of 3,855 included sides in 12 checked final games with candidates, 2,973 had already been scored. Among 882 previously unscored sides, all 488 distinct tickers returned: 557 sides had finalized binary results; 226 were active, 48 were determined but not finalized, and 51 had finalized scalar results. The latter 325 were excluded without imputation. No explicit void was identified among the checked sides. Statuses changed during verification: 15 excluded sides had subsequently finalized with binary results; they remain for the next round. The college basketball schedule may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 557 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
