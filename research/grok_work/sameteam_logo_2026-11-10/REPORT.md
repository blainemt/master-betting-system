# Same-team Gaussian copula, leave-one-game-out (Grok Bot, paper only) — NULL

Data: saved graded NBA prop menus, Nov 5 (2 games) + Nov 9 (8 games), yes/over side only, one row per ticker.
For each held-out game, ρ = same-team residual correlation fit on the other 9 games; scored same-team pairs in the
held-out game (≤40 contracts per team-game, 1,560 pairs per game, 15,600 total) vs independence (product of marginals).
Pre-stated success: pooled Δlogloss < 0 with game-clustered 95% CI excluding 0 AND copula wins ≥7/10 games.

Result: success=false.
- Trained ρ is stable across folds: 0.031–0.073 (so 10 games are enough to estimate it; the Nov 5-only ρ 0.0165 was the outlier).
- Pooled Δlogloss −0.00162, CI −0.0055..+0.0017; copula better in only 3/10 games.
- Mean joint p 0.161 (ind) → 0.166 (copula) vs actual both-hit 0.185. Gains come from 3 games with big team-level
  shocks (one game 43% both-hit vs 17% predicted); in quiet games a constant ρ over-predicts and loses.

Finding (diagnostic, not a confirmed effect): the joint gap is game-level heterogeneity (some games run hot for a whole
team), not a constant small correlation. Bug caught: pooling yes+no rows of one ticker gives ρ≈−0.005 (mechanical anti-correlation);
any copula fit must use one side per ticker.

NEXT TEST: random-effect / mixture team-game factor (e.g. latent game-pace or team-scoring shock with heavy-tailed variance),
fit on Nov 5+9, frozen, graded on Nov 10 finals (and Nov 11+) as disjoint dates. Ticket probabilities must still not be products of marginals.
No bets; Kalshi paused.

## 09:20 PT checkpoint — minutes-scenario propagation feasibility
Checked saved graded panels: Nov 5 yes rows have predictive mean/sd + projected minutes (477/477; relative minutes error mean +4.2%, sd 18.6%),
but Nov 9 graded rows carry NO predictive mean/sd (0/1567), so a minutes-mixture propagation can't be fit on Nov 5 and scored on Nov 9.
Deferred: run it on Nov 10 forecasts (fresh file has mean/sd) once Nov 10 finals exist, alongside the locked fresh-minutes test. No new test run.
