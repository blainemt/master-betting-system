# Round 95 — the raw model badly trails the ask in a concentrated cohort

The strongest counterargument is that these 89 paper sides come from only two NBA games on one date, with 41 opposite-side pairs. Ten of the 11 sides in the ≥0.95 bucket are correlated NO rungs on Ja Morant in the same game, all recorded at model p = 1 and all losing. The finalization cutoff also selects which markets appear. This is evidence about these observations, not an estimate of long-term performance or a basis for certification.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown for performance beyond this cohort. The [round preregistration](PREREG.md) continued the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md). T0 was 12:25:44 a.m. Pacific on November 29. Production code and configuration matched the frozen hashes, the holdout preregistration matched its first commit, and four forecast files matched their seals ([freeze verification](freeze_verification.json)).

At the 5:55 p.m. Pacific scoring cutoff, 89 previously unscored paper-candidate sides from New Orleans at Portland and Orlando at Detroit had finalized binary Kalshi settlements. Model probabilities were recorded in the 10:59 a.m. paper candidate freeze; same-side native asks were recorded after T0 and before the scheduled 3:00 p.m. starts. The NBA forecast was generated before T0; the written holdout permits this observation timing. A recorded ask is not a fill. [Independent verification](verification.json) re-requested all 312 checked market tickers and checked source values, timing, prior-cohort exclusion, settlements and arithmetic.

Positive model-minus-ask means the model was worse. Log loss clips probabilities to [0.001, 0.999]; R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Dates | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p ≥ 0.95 | 11 | 1 | 1 | 1 | 0.99729 | 0.52091 | 0.52091 | +0.63589 | +5.53619 | 0 / 0 |
| Other NBA props | 78 | 2 | 1 | 41 | 0.40435 | 0.46637 | 0.47564 | +0.04934 | +0.62650 | +0.00159 / +0.00255 |
| All scored sides | 89 | 2 | 1 | 42 | 0.47763 | 0.47311 | 0.48124 | +0.12183 | +1.23331 | +0.00139 / +0.00224 |

R_prod equals the ask by construction in the ≥0.95 slice, so its zero differences are arithmetic, not skill. Date-clustered intervals are unavailable on one date. There were 0 newly scored NHL or NFL sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [market results](results.json) cover included paper candidates in returned schedules, not every Kalshi market or source. Of 4,251 included sides in 13 checked final games with candidates, 3,689 had already been scored. Among 562 previously unscored sides, all 312 distinct tickers returned: 89 sides had finalized binary results; 356 were active, 26 inactive, 40 determined but not finalized, and 51 had finalized scalar results. The latter 473 were excluded without imputation. No explicit void was identified among the checked sides. No excluded status changed during verification. The college basketball schedule may be incomplete.

There were 0 exposed comparisons scored and 0 models or policies promoted. Recheck remaining candidates after finalization under the unchanged rule, excluding previously scored ticker-side pairs. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 89 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
