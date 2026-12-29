# Round 57 — additional one-game NBA holdout comparisons

The strongest counterargument is that all the new comparisons come from part of one game. The 68 sides are dependent, include opposite sides of markets, and were selected into a paper-candidate pool. Their favorable scores do not establish a durable edge or certify a segment.

CURRENT 4 uses the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md), first committed at 12:25:44 a.m. Pacific on November 29. This round's [preregistration](PREREG.md) preceded the game-status and settlement checks. The engine and configuration hashes matched the frozen hashes. Miami–Cleveland was scheduled for 12:30 p.m. Pacific and was final in the [schedule check](schedule_check.json). The paper candidate freeze observed computed probabilities at 10:59:18 a.m.; the same-side native Kalshi asks for the new sides were observed at approximately 10:58:34–10:58:35 a.m. Both were after T0 and before start. The underlying forecast was generated at 6:29:17 p.m. Pacific on November 28, so the candidate freeze is an observation of computed probabilities, not a new forecast issuance. The saved forecast matches its seal.

At approximately 3:20 p.m. Pacific, the public Kalshi check found finalized binary settlements for 37 markets represented by 68 newly eligible sides. Round 53 had already scored 80 different sides from this game and round 56 had scored another 101; these are excluded here. The remaining 241 candidate sides were active at this check. The [saved cohort and status checks](results.json) contain the individual observations and outcomes. A recorded ask is not a fill.

| Preregistered paper slice | Sides / games / dates | Hits | Mean model p / R_prod / ask | Model − ask Brier / log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---|---|---|
| NBA props, p ≥ 0.95 | 0 / 0 / 0 | — | — | — | — |
| Other NBA props, p < 0.95 | 68 / 1 / 1 | 31 | 0.46061 / 0.46929 / 0.47059 | −0.00727 / −0.02710 | −0.00209 / −0.00685 |

Negative differences favor the model or frozen rule. Log loss clips probabilities to [0.001, 0.999]. Below the cap, the frozen NBA prop mapping blends 13% model with 87% ask. One date cannot support a date-cluster confidence interval. No NHL points-NO or NFL 80–90% sides were newly scored. Round 48's 62 NHL sides were also already scored and are not counted again.

The [paper candidate audit](audit.json) covered 49 final post-T0 games in the returned schedules: 41 men's college basketball, six NFL, one NBA and one NHL. Only the NBA and NHL games had included paper candidates. This is not a census of all possible sources or offered markets. Round 47 identified 51 unique settled ticket-associated NFL sides without individual model or ask observation times; they remain untimed and excluded. That prior check is not a census, and this round did not independently recheck every ticket source.

This round scored **0 exposed real-Kalshi comparisons and 68 new held-out OOS comparisons** against recorded real Kalshi asks; **0 models or policies were promoted**. CURRENT 4 and the scoreboard remain OPEN. No production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes were made. Next, check remaining candidate markets and other eligible games as they settle, scoring only additional qualifying sides under the unchanged rule. Confidence is **high** in the recorded cohort and arithmetic, **moderate** in source-search completeness, and **low** that this partial one-game result predicts future performance.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 68 new held-out OOS comparisons from 1 game, and 0 models or policies promoted; confidence: high.
