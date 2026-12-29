# Round 74 — model worse than the ask in newly finalized NFL sides

The strongest counterargument is that all 72 sides come from one game, including 32 pairs of opposite sides of the same market. They are dependent, and markets finalized so far may be an unrepresentative subset. This result cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown in performance beyond this game. We applied the unchanged [November 29 holdout rule](../holdout_2026-11-29/PREREG.md), with the [round preregistration](PREREG.md) written before the current status and settlement checks. The rule was first committed at 12:25:44 a.m. Pacific on November 29; the production code and configuration hashes match the freeze.

At approximately 4:21 p.m. Pacific, 72 new held-out paper-candidate sides from New England at the Los Angeles Chargers had finalized binary Kalshi settlements. They were absent from prior saved cohorts. Model probabilities were recorded at the 10:59 a.m. paper freeze and same-side native asks were fetched before the 1:05 p.m. scheduled start; all were after the rule freeze. A recorded ask is not a fill. The forecast files match their pregame seal. An independent [verification](verification.json) rechecked the 40 distinct scored market tickers with Kalshi, the source values and timestamps, prior-cohort exclusion, and the arithmetic.

Model-minus-ask scores use Brier and clipped log loss; positive means the model was worse. R_prod is the frozen production mapping.

| Preregistered slice | Sides | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NFL props, model p 0.80–0.90 | 6 | 2 | 0.86000 | 0.81000 | 0.81000 | +0.09649 | +0.32797 | 0 / 0 |
| Other NFL props | 66 | 31 | 0.41379 | 0.42924 | 0.42924 | +0.06061 | +0.15258 | 0 / 0 |
| All scored sides | 72 | 33 | 0.45097 | 0.46097 | 0.46097 | +0.06360 | +0.16720 | 0 / 0 |

R_prod equals the ask by construction for NFL props, so its zero differences are arithmetic, not skill. Each row covers one game and one date; date-clustered intervals are unavailable. There were 0 newly scored NBA or NHL sides and 0 NFL game-line sides. Ticket-associated sides were not independently rescored this round; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [settlement results](results.json) cover included paper candidates in the returned schedules, not every market or possible source. Of 259 previously unscored candidate sides from this game, 187 were active at the first check and excluded; no void was observed among the checked candidates. All 148 requested distinct tickers returned. The college basketball schedule response returned 50 events and may be incomplete. There were 0 exposed comparisons scored and 0 models or policies promoted. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made. Recheck remaining candidates after finalization under the unchanged rule without rescoring prior ticker-side pairs.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 72 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
