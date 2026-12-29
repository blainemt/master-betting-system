# Round 75 — model worse than the ask on newly finalized NFL sides

The strongest counterargument is that all 30 sides came from one game, including 14 pairs of opposite sides of the same market. These are dependent observations, and markets finalized so far may be an unrepresentative subset. This result cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown in performance beyond this game. We applied the unchanged [November 29 holdout rule](../holdout_2026-11-29/PREREG.md), after writing the [round preregistration](PREREG.md). The original rule commit's timestamp is 12:25:44 a.m. Pacific on November 29; the production code and configuration hashes match the freeze.

At approximately 4:23 p.m. Pacific, 30 previously unscored held-out paper-candidate sides from Washington at Arizona had finalized binary Kalshi settlements. Their model probabilities were recorded at the 10:59 a.m. paper freeze and same-side native asks were fetched before the 1:25 p.m. scheduled start; both were after the rule freeze. A recorded ask is not a fill. The relevant frozen forecast files match their seal. The [independent verification](verification.json) rechecked the 16 distinct scored market tickers with Kalshi, source values and timestamps, prior-cohort exclusion, and arithmetic.

Model-minus-ask scores use Brier and clipped log loss; positive means the model was worse. R_prod is the frozen production mapping.

| Preregistered slice | Sides | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NFL props, model p 0.80–0.90 | 1 | 1 | 0.84326 | 0.90000 | 0.90000 | +0.01457 | +0.06512 | 0 / 0 |
| Other NFL props | 7 | 3 | 0.45096 | 0.44857 | 0.44857 | +0.07422 | +0.17973 | 0 / 0 |
| NFL game lines | 22 | 10 | 0.50155 | 0.46591 | 0.46591 | +0.14159 | +0.31057 | 0 / 0 |
| All scored sides | 30 | 14 | 0.50114 | 0.47633 | 0.47633 | +0.12163 | +0.27186 | 0 / 0 |

R_prod equals the ask by construction for NFL props and game lines, so its zero differences are arithmetic, not skill. Each row covers one game and one date; date-clustered intervals are unavailable. There were 0 newly scored NBA or NHL sides. Ticket-associated sides were not independently rescored this round; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [settlement results](results.json) cover included paper candidates in the returned schedules, not every market or possible source. Of 381 previously unscored candidates in checked final games, 285 were active and 66 determined but not finalized at the first check, so all 351 were excluded; no void was observed among the checked candidates. All 219 requested distinct tickers returned. The college basketball schedule returned 50 events and may be incomplete. There were 0 exposed comparisons scored and 0 models or policies promoted. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made. Recheck remaining candidates after finalization under the unchanged rule without rescoring prior ticker-side pairs.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 30 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
