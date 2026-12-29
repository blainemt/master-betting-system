# Exp 162 PREREG — scout-2026-12-02-164: residual correlation between high-probability NBA player legs (Kalshi-priced)
Written Dec 3 2026 ~8:05 AM PT, before any pair outcome was computed. Paper/offline, read-only.

Universe: research/mass_search/data/k_legs.parquet, league nba, side yes, model_p >= .80 (Blaine's 80% floor), y in {0,1}.
Primary window Nov 6-27 2026 (early Nov 6-16 / late Nov 17-27 for chronological split); Nov 28-29 barred, reported only.
Pairs: all unordered pairs of legs in the same game with DIFFERENT players (player code = ticker part 3).
Same-player pairs (different stats/thresholds) reported descriptively only. Team side via ticker team prefix (exp161 side()).
Residual e = y - ask (Kalshi YES ask at capture). Statistic per pair group: C = mean(e_a*e_b) - mean(e_a)*mean(e_b)
(residual covariance, pooled over pairs), plus descriptive ratio P(both)/(mean over pairs of ask_a*ask_b) and phi.
CI: game-cluster bootstrap, 4000 resamples, seed 162 (control: day-cluster).
Tests (3 counted toward m):
- H1 same-team pairs: scout claims ~0. CONFIRMED-ZERO if 95% CI inside [-0.01, +0.01]; POSITIVE if CI > 0; NEGATIVE if CI < 0; else INCONCLUSIVE.
- H2 opposing-team pairs: same rule.
- H3 environment: pairs in games with pregame total (last ESPN observed_pregame total row before start, game_lines.db) >= primary-window median
  minus pairs in games below it, same-team pairs; prediction >= 0 (high total -> more positive dependence). PASS if diff CI > 0 in primary AND same sign in early and late.
Control (not counted): same-day cross-game pairs, expected ~0.
Any "edge" claim needs: CI excludes 0 in primary, same sign early and late, survives Bonferroni over m. Correlation alone is not money: Kalshi combo pricing of same-game legs is not observed here.
