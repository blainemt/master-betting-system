# Round 62 — additional two-game NBA holdout comparisons

The strongest counterargument is that these 50 paper sides are both sides of only 25 markets in two games on one date. They are dependent, selected paper candidates, and a partial settlement snapshot: another 539 checked sides remained active. They cannot establish an edge. On these sides, the recorded model and frozen production mapping both scored worse than the recorded Kalshi ask.

CURRENT 4 follows the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed at 12:25:44 a.m. Pacific on November 29. This round's [preregistration](PREREG.md) preceded the status and settlement checks. The engine and configuration SHA-256 hashes matched the frozen values. The games were Lakers–Memphis and Boston–San Antonio, both scheduled for 1:00 p.m. Pacific. The paper candidate freeze recorded computed probabilities at 10:59:18 a.m.; same-side native asks for the scored sides were observed between 9:56:03 and 10:58:35 a.m., after T0 and before start. The underlying forecast was generated at 6:29:17 p.m. Pacific on November 28; the post-T0 candidate freeze is an observation of computed probabilities, not a newly issued forecast. The saved forecast matches its seal. A recorded ask is not a fill.

The public Kalshi check completed at approximately 3:34 p.m. Pacific found finalized binary settlements for 25 markets represented by 50 newly eligible sides: 48 Lakers–Memphis and 2 Boston–San Antonio. The [saved cohort](results.json) excludes 847 unique ticker-side pairs already scored in earlier holdout rounds. Of 589 previously unscored candidate sides checked in final games, 539 remained active and were excluded. No voids appeared in this checked set. A final game or a determined market is not itself a settled contract. The [independent verification](verification.json) checks candidate values and timestamps, prior overlap, settlement fields, the frozen mapping and arithmetic.

| Preregistered paper slice | Sides / games / dates | Hits | Mean model p / R_prod / ask | Model − ask Brier / log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---|---|---|
| NBA props, p ≥ 0.95 | 1 / 1 / 1 | 0 | 0.95746 / 0.77000 / 0.77000 | +0.32383 / +1.68765 | 0.00000 / 0.00000 |
| Other NBA props, p < 0.95 | 49 / 2 / 1 | 25 | 0.49066 / 0.50536 / 0.50755 | +0.06368 / +0.16631 | +0.00448 / +0.01126 |

Positive differences favor the ask. Log loss clips probabilities to [0.001, 0.999]. The frozen NBA prop rule uses the ask at p ≥ 0.95 and blends 13% model with 87% ask below that cap. The single high-p comparison is not informative about the bucket's future performance. No date-cluster confidence interval can be estimated from one date. No NHL points-NO or NFL 80–90% sides were newly scored.

The [candidate audit](audit.json) covers final games in the returned schedules and only included paper candidates, not every source or offered market. Round 47 identified 51 unique settled ticket-associated NFL sides without individual model or ask observation times; they remain untimed and excluded. That earlier check was not a census, and this round did not independently recheck every ticket source.

This round scored **0 exposed real-Kalshi comparisons and 50 new held-out OOS comparisons** against recorded real Kalshi asks; **0 models or policies were promoted**. CURRENT 4 and the scoreboard remain OPEN. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made. Next, check remaining eligible candidate markets and other games as they settle under the unchanged rule. Confidence is **high** in the saved cohort and arithmetic, **moderate** in source-search completeness, and **low** that this partial two-game result predicts future performance.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 50 new held-out OOS comparisons from 2 games, and 0 models or policies promoted; confidence: high.
