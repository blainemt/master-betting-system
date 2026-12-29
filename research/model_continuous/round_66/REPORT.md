# Round 66 — two-game NBA holdout comparisons

The strongest counterargument is that these 229 paper-candidate sides come from only two games on one date, including 101 opposite-side pairs. They are a settlement-timed batch, not independent trials. Both the recorded model and frozen production rule scored worse than the recorded Kalshi ask on this batch; it cannot establish a durable disadvantage or certify a segment.

CURRENT 4 follows the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed November 29 at 12:25:44 a.m. Pacific. This round's [preregistration](PREREG.md) preceded the status and settlement checks. Engine and configuration SHA-256 hashes matched the frozen values. The games were Lakers–Memphis and Boston–San Antonio, both scheduled for 1:00 p.m. Pacific. The candidate freeze observed computed model probabilities at 10:59:18 a.m.; same-side native Kalshi asks were observed between 9:56:01 and 10:58:34 a.m., after T0 and before start. The underlying forecast was generated at 6:29:17 p.m. Pacific on November 28: the post-T0 candidate freeze is an observation of computed probabilities, not a newly issued forecast. The saved forecast matches its seal. A recorded ask is not a fill.

The public Kalshi check completed at approximately 3:57 p.m. Pacific found finalized binary settlements for 128 markets represented by 229 newly eligible sides: 61 Lakers–Memphis and 168 Boston–San Antonio. The [saved cohort](results.json) excludes 1,207 unique ticker-side pairs scored in earlier holdout rounds. All 229 previously unscored candidate sides in the checked final games had finalized binary results; no voids appeared in this checked set. The [independent verification](verification.json) checks candidate values and timestamps, prior overlap, settlement fields, the frozen mapping and arithmetic.

| Preregistered paper slice | Sides / games / dates | Hits | Mean model p / R_prod / ask | Model − ask Brier / log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---|---|---|
| Other NBA props, p < 0.95 | 229 / 2 / 1 | 103 | 0.45218 / 0.46803 / 0.47039 | +0.01692 / +0.04149 | +0.00087 / +0.00138 |

Positive differences favor the ask. Log loss clips probabilities to [0.001, 0.999]. The frozen NBA prop rule blends 13% model with 87% ask below the cap. No date-cluster confidence interval can be estimated from one date. No NHL points-NO, NBA p ≥ 0.95, or NFL p 0.80–0.90 sides were newly scored.

The [candidate audit](audit.json) covers final games in the returned schedules and included paper candidates only, not every source or offered market. Round 47 identified 51 unique settled ticket-associated NFL sides without individual model or ask observation times; they remain untimed and excluded. That earlier check was not a census, and this round did not independently recheck every ticket source.

This round scored **0 exposed real-Kalshi comparisons and 229 new held-out OOS comparisons** against recorded real Kalshi asks; **0 models or policies were promoted**. CURRENT 4 and the scoreboard remain OPEN. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made. Next, check other eligible games and sources as they settle under the unchanged rule. Confidence is **high** in the saved cohort and arithmetic, **moderate** in source-search completeness, and **low** that this two-game batch predicts future performance.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 229 new held-out OOS comparisons from 2 games, and 0 models or policies promoted; confidence: high.
