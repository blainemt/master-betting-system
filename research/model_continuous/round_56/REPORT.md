# Round 56 — additional one-game NBA holdout comparisons

The strongest counterargument is that these results cover only part of one game. The 101 sides are dependent, include opposite sides of markets, and come from a selected paper-candidate pool. A favorable score here does not establish a durable edge or certify the model.

CURRENT 4 uses the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed at 12:25:44 a.m. Pacific on November 29. This round's [preregistration](PREREG.md) preceded the status and settlement checks. The engine and configuration SHA-256 hashes match the frozen hashes. Miami–Cleveland was scheduled for 12:30 p.m. Pacific and the [schedule check](schedule_check.json) reported it final. The paper candidate freeze recorded computed probabilities at 10:59:18 a.m.; the same-side native Kalshi asks for the newly scored sides were observed between 10:58:32 and 10:58:34 a.m. Both were after T0 and before start. The underlying forecast was generated at 6:29:17 p.m. Pacific on November 28, so the post-T0 candidate freeze is an observation of computed probabilities, not a new forecast issuance. The saved forecast matches its seal.

At approximately 3:17 p.m. Pacific, public Kalshi checks returned finalized binary results and post-T0 settlement timestamps for 56 markets represented by 101 newly eligible sides. Round 53 had already scored 80 different sides from this game; they are excluded here. The remaining 309 candidate sides were not finalized: 277 were active and 32 determined. The [saved cohort and checks](results.json) preserve individual observations and outcomes. A final game or a determined market is not itself a settled contract. A recorded ask is not a fill.

| Preregistered paper slice | Sides / games / dates | Hits | Mean model p / R_prod / ask | Model − ask Brier / log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---|---|---|
| NBA props, p ≥ 0.95 | 0 / 0 / 0 | — | — | — | — |
| Other NBA props, p < 0.95 | 101 / 1 / 1 | 45 | 0.45597 / 0.45948 / 0.46000 | −0.01548 / −0.03639 | −0.00241 / −0.00609 |

Negative differences favor the model or frozen rule. Log loss clips probabilities to [0.001, 0.999]. The frozen NBA prop mapping blends 13% model with 87% ask below the cap. No date-cluster confidence interval can be estimated from one date. No NHL points-NO or NFL 80–90% sides were newly scored. Round 48's 62 NHL sides and round 53's 80 NBA sides were already scored and are not counted again.

The [paper candidate audit](audit.json) covered 49 final post-T0 games in the returned schedules: 41 men's college basketball, six NFL, one NBA and one NHL. Only the NBA and NHL games had included paper candidates. This is not a census of all possible sources or offered markets. Round 47 identified 51 unique settled ticket-associated NFL sides without individual model or ask observation times; they remain untimed and excluded. That prior check is not a census, and this round did not independently recheck every ticket source.

This round scored **0 exposed real-Kalshi comparisons and 101 new held-out OOS comparisons** against recorded real Kalshi asks; **0 models or policies were promoted**. CURRENT 4 and the scoreboard remain OPEN. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made. Next, check remaining candidate markets and other eligible games as they settle, scoring only additional qualifying sides under the unchanged rule. Confidence is **high** in the recorded cohort and arithmetic, **moderate** in source-search completeness, and **low** that this partial one-game result predicts future performance.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 101 new held-out OOS comparisons from 1 game, and 0 models or policies promoted; confidence: high.
