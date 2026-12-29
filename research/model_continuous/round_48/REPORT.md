# Round 48 — one-game held-out NHL comparison

The strongest counterargument is that these results come from just one game: 62 correlated sides across 37 markets, including opposite sides of some markets, cannot establish an edge or certify a model. The favorable scores below are descriptive, not a basis for changing production.

The [frozen holdout](../holdout_2026-11-29/PREREG.md) was first committed at 12:25:44 a.m. Pacific on November 29. Minnesota–Chicago was scheduled for 11:00 a.m. and the [schedule check](schedule_check.json) reports it final. The paper-trial candidate freeze recorded the computed probabilities at 10:59:18 a.m.; the same-side native Kalshi asks were fetched at 10:58:37 a.m. Both observations are after T0 and before scheduled start. The underlying NHL forecast was generated at 6:29:15 p.m. Pacific on November 28, before T0; the post-T0 time is the observation of the computed candidate probability, not a claim of a new forecast issuance. Its sealed hash matches the saved forecast. At 2:19 p.m. the public Kalshi status check returned finalized binary results and post-T0 settlement timestamps for all 37 tickers. The saved [cohort and calculations](results.json) include the individual times and outcomes.

These are **paper-trial candidate sides**, not real-ticket fills. The asks are recorded native asks, not fills. Neither slice represents the paper trial's three selected tickets. The pool includes only candidates admitted by the pre-existing paper builder, including its ask and injury filters; it is not a census of all offered markets. NHL forecast probabilities are conditional on positive time on ice and projected lineups were not confirmed, so participation and market settlement rules limit interpretation. No voids were identified among these finalized binary results.

| Preregistered paper slice | Sides / games / dates | Hits | Mean model p / R_prod / ask | Model − ask Brier / log loss | R_prod − ask Brier / log loss |
|---|---:|---:|---|---|---|
| NHL player-points NO | 25 / 1 / 1 | 19 | 0.68310 / 0.68310 / 0.64000 | −0.01367 / −0.04204 | −0.01367 / −0.04204 |
| Other NHL props (all points YES) | 37 / 1 / 1 | 7 | 0.22863 / 0.26782 / 0.28892 | −0.00923 / −0.02632 | −0.00430 / −0.01263 |

Negative differences favor the model or frozen rule. The NO rule equals the recorded p by the frozen exception; YES uses the frozen NHL prop blend. Log loss clips probabilities to [0.001, 0.999]. No date-cluster confidence interval can be estimated from one date. No NBA ≥95% or NFL 80–90% held-out legs were identified in the checked final-game paper cohort. Round 47 identified 51 unique settled ticket-associated NFL sides without individual observation times; they remain untimed, excluded, and unscored here. This is not a count of all untimed November 29 legs. Search coverage outside the checked sources is incomplete.

**Exposed real-Kalshi comparisons scored: 0. Held-out OOS comparisons against recorded real Kalshi asks: 62. Models or policies promoted: 0.** The frozen engine and configuration hashes match the preregistration. CURRENT 4 remains OPEN for additional eligible settlements; the scoreboard remains OPEN. No earlier date was scored, and no production changes, bets, orders, RFQs, spending, Firecrawl calls, or live database writes were made.

Next, check other post-T0 games once their contracts settle, verify separately timed candidate probabilities, same-side asks and settlement, and score only the frozen slices. Confidence is **high** in the saved cohort's timing, binary results and arithmetic, and **low** that one game's favorable scores predict future performance.

VERDICT_SUMMARY: DONE for this round; 0 exposed real-Kalshi comparisons scored, 62 held-out OOS comparisons from 1 game, and 0 models or policies promoted; confidence: high.
