# Round 64 — two-game NBA holdout comparisons

The strongest counterargument is that these 62 paper-candidate sides come from only two games on one date, including 25 opposite-side pairs. Only contracts finalized at the check are included; another 430 checked sides had not finalized. The result is a partial settlement snapshot and cannot establish a durable edge or certification. Both the recorded model and the frozen production rule scored worse than the Kalshi ask on this snapshot.

CURRENT 4 follows the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed November 29 at 12:25:44 a.m. Pacific. This round's [preregistration](PREREG.md) preceded the status and settlement checks. The engine and configuration hashes matched the frozen values. The games were Lakers–Memphis and Boston–San Antonio, both scheduled for 1:00 p.m. Pacific. The candidate freeze recorded computed probabilities at 10:59:18 a.m.; same-side native Kalshi asks were observed between 9:55:55 and 10:58:32 a.m., after T0 and before start. The underlying forecast was generated at 6:29:17 p.m. Pacific on November 28: the post-T0 candidate freeze is an observation of computed probabilities, not a newly issued forecast. The saved forecast matches its seal. A recorded ask is not a fill.

The public Kalshi check completed at approximately 3:42 p.m. Pacific found finalized binary settlements for 37 markets represented by 62 newly eligible sides: 7 Lakers–Memphis and 55 Boston–San Antonio. The [saved cohort](results.json) excludes 944 unique ticker-side pairs scored in earlier holdout rounds. Of 492 previously unscored candidate sides checked in final games, 383 were active and 47 determined; these 430 sides were excluded. No void results appeared in this checked set. A final game or determined market is not itself a settled contract. The [independent verification](verification.json) checks candidate values and timestamps, prior overlap, settlement fields, frozen mapping and arithmetic.

| Preregistered paper slice | Sides / games / dates | Hits | Mean model p / R_prod / ask | Model − ask Brier / log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---|---|---|
| Other NBA props, p < 0.95 | 62 / 2 / 1 | 26 | 0.42400 / 0.42964 / 0.43048 | +0.00847 / +0.02193 | +0.00069 / +0.00166 |

Positive differences favor the ask. Log loss clips probabilities to [0.001, 0.999]. The frozen NBA prop rule blends 13% model with 87% ask below the cap. No date-cluster confidence interval can be estimated from one date. No NHL points-NO, NBA p ≥ 0.95, or NFL p 0.80–0.90 sides were newly scored.

The [candidate audit](audit.json) covers final games in the returned schedules and included paper candidates only, not every source or offered market. Round 47 identified 51 unique settled ticket-associated NFL sides without individual model or ask observation times; they remain untimed and excluded. That earlier check was not a census, and this round did not independently recheck every ticket source.

This round scored **0 exposed real-Kalshi comparisons and 62 new held-out OOS comparisons** against recorded real Kalshi asks; **0 models or policies were promoted**. CURRENT 4 and the scoreboard remain OPEN. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made. Next, check remaining eligible candidate markets and other games as they settle under the unchanged rule. Confidence is **high** in the saved cohort and arithmetic, **moderate** in source-search completeness, and **low** that this partial two-game result predicts future performance.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 62 new held-out OOS comparisons from 2 games, and 0 models or policies promoted; confidence: high.
