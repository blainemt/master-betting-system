# Round 65 — two-game NBA holdout comparisons

The strongest counterargument is that these 201 paper-candidate sides come from only two games on one date, including 89 opposite-side pairs. They are a partial, settlement-timed snapshot, not 201 independent trials. Both the recorded model and frozen production rule beat the recorded ask on this snapshot, but it cannot establish a durable edge or certify a segment.

CURRENT 4 follows the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed November 29 at 12:25:44 a.m. Pacific. This round's [preregistration](PREREG.md) preceded the status and settlement checks. The engine and configuration hashes matched the frozen values. The games were Lakers–Memphis and Boston–San Antonio, both scheduled for 1:00 p.m. Pacific. The paper candidate freeze observed computed model probabilities at 10:59:18 a.m.; same-side native Kalshi asks were observed between 9:55:57 and 10:58:35 a.m., after T0 and before start. The underlying forecast was generated at 6:29:17 p.m. Pacific on November 28: the post-T0 candidate freeze is an observation of computed probabilities, not a newly issued forecast. The saved forecast matches its seal. A recorded ask is not a fill.

The public Kalshi check completed at approximately 3:49 p.m. Pacific found finalized binary settlements for 112 markets represented by 201 newly eligible sides: 95 Lakers–Memphis and 106 Boston–San Antonio. The [saved cohort](results.json) excludes 1,006 unique ticker-side pairs scored in earlier holdout rounds. Of 430 previously unscored candidate sides checked in final games, 194 were active, 33 determined, and 2 closed; these 229 sides were excluded. No void result was observed in the checked set. A final game or determined market is not itself a settled contract. The [independent verification](verification.json) checks candidate values and timestamps, prior overlap, settlement fields, frozen mapping and arithmetic.

| Preregistered paper slice | Sides / games / dates | Hits | Mean model p / R_prod / ask | Model − ask Brier / log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---|---|---|
| NBA props, p ≥ 0.95 | 1 / 1 / 1 | 1 | 0.95677 / 0.89000 / 0.89000 | −0.01023 / −0.07234 | 0.00000 / 0.00000 |
| Other NBA props, p < 0.95 | 200 / 2 / 1 | 89 | 0.45143 / 0.45923 / 0.46040 | −0.00902 / −0.02475 | −0.00171 / −0.00485 |

Negative differences favor the model or production rule over the ask. Log loss clips probabilities to [0.001, 0.999]. The frozen NBA prop rule uses the ask at p ≥ 0.95 and blends 13% model with 87% ask below the cap. Its zero differences in the high-p slice are arithmetic, not evidence of skill. No date-cluster confidence interval can be estimated from one date. No NHL points-NO or NFL p 0.80–0.90 sides were newly scored.

The [candidate audit](audit.json) covers final games in the returned schedules and included paper candidates only, not every source or offered market. Round 47 identified 51 unique settled ticket-associated NFL sides without individual model or ask observation times; they remain untimed and excluded. That earlier check was not a census, and this round did not independently recheck every ticket source.

This round scored **0 exposed real-Kalshi comparisons and 201 new held-out OOS comparisons** against recorded real Kalshi asks; **0 models or policies were promoted**. CURRENT 4 and the scoreboard remain OPEN. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made. Next, check remaining eligible candidate markets and other games as they settle under the unchanged rule. Confidence is **high** in the saved cohort and arithmetic, **moderate** in source-search completeness, and **low** that this partial two-game result predicts future performance.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 201 new held-out OOS comparisons from 2 games, and 0 models or policies promoted; confidence: high.
