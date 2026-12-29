# Round 78 — model worse than the ask on newly finalized sides

The strongest counterargument is that these 108 sides come from only two games on one date, including 45 pairs of opposite sides of the same market. Their outcomes are dependent, and markets finalized at the check may be an unrepresentative subset. This result cannot establish a durable edge or certify a segment.

**DONE for this round; CURRENT 4 remains OPEN; confidence: high** in the checked counts and arithmetic, unknown in performance beyond these games. We applied the unchanged [November 29 holdout rule](../holdout_2026-11-29/PREREG.md) after writing the [round preregistration](PREREG.md). The rule was first committed at 12:25:44 a.m. Pacific on November 29; production code and configuration hashes match the freeze.

At approximately 4:31 p.m. Pacific, 108 previously unscored held-out paper-candidate sides had finalized binary Kalshi settlements: 96 from Phoenix at Utah and 12 from Washington at Arizona. Model probabilities were recorded at the 10:59 a.m. paper freeze and same-side native asks were fetched before scheduled start; both observations were after the rule freeze. The NBA forecast was generated before T0, though observed in the paper freeze after T0; the frozen inclusion rule admits that observation. A recorded ask is not a fill. The relevant forecast files match their pregame seal. An independent [verification](verification.json) rechecked all 63 distinct scored market tickers with Kalshi, source values and timestamps, prior-cohort exclusion, and arithmetic.

Model-minus-ask scores use Brier and log loss clipped to [0.001, 0.999]; positive means the model was worse. R_prod is the frozen production mapping.

| Preregistered slice | Sides | Games | Hits | Mean model p | Mean R_prod | Mean ask | Model − ask Brier | Model − ask log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Other NBA props | 96 | 1 | 40 | 0.42783 | 0.43851 | 0.44010 | +0.01235 | +0.03833 | +0.00130 / +0.00402 |
| Other NFL props | 12 | 1 | 5 | 0.43750 | 0.43333 | 0.43333 | +0.07239 | +0.16965 | 0 / 0 |
| All scored sides | 108 | 2 | 45 | 0.42890 | 0.43793 | 0.43935 | +0.01902 | +0.05292 | +0.00115 / +0.00357 |

R_prod equals the ask by construction for NFL props, so its zero differences are arithmetic, not skill. Every slice covers one date; date-clustered intervals are unavailable. There were 0 newly scored NBA p ≥ 0.95, NFL p 0.80–0.90, NHL, or game-line sides. Ticket-associated sides were not independently rescored; the 51 untimed NFL ticket sides documented in round 47 remain excluded from held-out counts.

The [schedule](schedule_check.json), [candidate audit](audit.json), [prior-cohort comparison](absence_verification.json), and [settlement results](results.json) cover included paper candidates in the returned schedules, not every market or possible source. Of 260 previously unscored candidate sides in checked final games, 152 were not finalized at the first check: 137 active and 15 inactive. No void was observed among the checked candidates. All 146 requested distinct tickers returned. The college basketball schedule returned 50 events and may be incomplete. There were 0 exposed comparisons scored and 0 models or policies promoted. No production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made. Recheck remaining candidates after finalization under the unchanged rule without rescoring prior ticker-side pairs.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 108 new held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
