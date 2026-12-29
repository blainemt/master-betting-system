# Round 77 — raw model worse than the ask on newly finalized sides

The strongest counterargument is that these 128 sides come from only two games on one date, including 56 pairs of opposite sides of the same market. Their outcomes are dependent, and markets finalized at the check may be an unrepresentative subset. Neither the aggregate nor the favorable NBA slice establishes a durable edge or certifies a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown in performance beyond these games. We applied the unchanged [November 29 holdout rule](../holdout_2026-11-29/PREREG.md) after writing the [round preregistration](PREREG.md). The rule was first committed at 12:25:44 a.m. Pacific on November 29; production code and configuration hashes match the freeze.

At approximately 4:28 p.m. Pacific, 128 previously unscored held-out paper-candidate sides had finalized binary Kalshi settlements: 69 from Phoenix at Utah and 59 from Washington at Arizona. The model probabilities were recorded at the 10:59 a.m. paper freeze and same-side native asks were fetched before scheduled start; both observations were after the rule freeze. The NBA forecast was generated before T0, though observed in the paper freeze after T0; the frozen inclusion rule admits that observation. A recorded ask is not a fill. Relevant forecast files match their pregame seal. An independent [verification](verification.json) rechecked all 72 distinct scored market tickers with Kalshi, source values and timestamps, prior-cohort exclusion, and arithmetic.

Model-minus-ask scores use Brier and log loss clipped to [0.001, 0.999]; positive means the model was worse. R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Other NBA props | 69 | 1 | 30 | 0.44531 | 0.45746 | 0.45928 | −0.00358 | −0.00173 | −0.00100 / −0.00130 |
| NFL props, model p 0.80–0.90 | 7 | 1 | 4 | 0.85214 | 0.81429 | 0.81429 | +0.04374 | +0.13674 | 0 / 0 |
| Other NFL props | 52 | 1 | 22 | 0.39581 | 0.41077 | 0.41077 | +0.05482 | +0.12111 | 0 / 0 |
| All scored sides | 128 | 2 | 56 | 0.44745 | 0.45801 | 0.45898 | +0.02273 | +0.05574 | −0.00054 / −0.00070 |

R_prod equals the ask by construction for NFL props, so its zero differences are arithmetic, not skill. Every slice covers one date; date-clustered intervals are unavailable. There were 0 newly scored NBA p ≥ 0.95, NHL, or game-line sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [settlement results](results.json) cover included paper candidates in the returned schedules, not every market or possible source. Of 388 previously unscored candidate sides in checked final games, 260 were not finalized at the first check: 167 active, 15 inactive, and 78 determined. No void was observed among those checked. All 218 requested distinct tickers returned. The college basketball schedule returned 50 events and may be incomplete. There were 0 exposed comparisons scored and 0 models or policies promoted. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made. Recheck remaining candidates after finalization under the unchanged rule without rescoring prior ticker-side pairs.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 128 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
