# Round 76 — mixed results from three games, no promotion

The strongest counterargument to the favorable NFL prop scores is that these sides come from only two games on one date, with repeated and opposing market sides. Markets that finalized by the check may be an unrepresentative subset. The result cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the verified counts and arithmetic, unknown in performance beyond these games. We applied the unchanged [November 29 holdout rule](../holdout_2026-11-29/PREREG.md) after writing the [round preregistration](PREREG.md). The rule was first committed at 12:25:44 a.m. Pacific on November 29; production code and configuration hashes match the freeze.

At approximately 4:26 p.m. Pacific, 374 previously unscored held-out paper-candidate sides had finalized binary Kalshi settlements: 94 from Phoenix at Utah, 187 from New England at the Los Angeles Chargers, and 93 from Washington at Arizona. They include 161 pairs of opposite sides of the same market. Model probabilities were recorded at the 10:59 a.m. paper freeze and same-side native asks were fetched before each scheduled start; both observations were after the rule freeze. A recorded ask is not a fill. The relevant forecast files match their pregame seal. An independent [verification](verification.json) rechecked all 213 distinct scored market tickers with Kalshi, the source values and timestamps, prior-cohort exclusion, and arithmetic.

Model-minus-ask scores use Brier and clipped log loss; positive means the model was worse. R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA props, model p ≥ 0.95 | 1 | 1 | 0 | 0.96061 | 0.88000 | 0.88000 | +0.14838 | +1.11410 | 0 / 0 |
| Other NBA props | 93 | 1 | 44 | 0.46922 | 0.48618 | 0.48871 | +0.05428 | +0.13470 | +0.00604 / +0.01452 |
| NFL props, model p 0.80–0.90 | 18 | 2 | 15 | 0.83954 | 0.77556 | 0.77556 | −0.00749 | −0.00891 | 0 / 0 |
| Other NFL props | 205 | 2 | 83 | 0.39955 | 0.40756 | 0.40756 | −0.00963 | −0.03646 | 0 / 0 |
| NFL game lines | 57 | 1 | 24 | 0.48883 | 0.43772 | 0.43772 | +0.12534 | +0.29833 | 0 / 0 |
| All scored sides | 374 | 3 | 166 | 0.45315 | 0.45068 | 0.45131 | +0.02736 | +0.06152 | +0.00150 / +0.00361 |

R_prod equals the ask by construction for NFL props, game lines, and NBA p ≥ 0.95, so its zero differences are arithmetic, not skill. Every slice covers one date; date-clustered intervals are unavailable. There were 0 newly scored NHL sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [settlement results](results.json) cover included paper candidates in the returned schedules, not every market or possible source. Of 762 previously unscored candidate sides in checked final games, 388 were not finalized at the first check: 350 active, 15 inactive, 21 determined and 2 closed. No void was observed among those checked. All 431 requested distinct tickers returned. The college basketball schedule returned 50 events and may be incomplete. There were 0 exposed comparisons scored and 0 models or policies promoted. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made. Recheck remaining candidates after finalization under the unchanged rule without rescoring prior ticker-side pairs.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 374 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
