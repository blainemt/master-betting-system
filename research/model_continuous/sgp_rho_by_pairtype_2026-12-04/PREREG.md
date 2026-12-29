# PREREG: same-game correlation of ~80%-floor NBA leg hits by pair type (IDEA-237)
Written Fri Dec 4 2026 (PT) BEFORE any outcome-based scoring. Paper only; read-only on live code/data (engine/sim.py nearest_psd and data/parlay_corr_v1.json are only read).
Trigger: Exp 182 V-176a on Dec 1-3 graded_complete NBA legs (13-15 games, TOO SHORT): k=10 same-game all-hit .091 vs flat rho .12 -> .174. Hunch (Ideas Bot): teammate points are negatively correlated.

## 1. Data and legs (no look-ahead)
- data/nba_factors/player_features.pkl (box scores per player-game; verified min_ewm10 is shifted = pre-game: first game of a player is NaN, second equals first game's minutes). Seasons 2023,2024 (=2023-24, 2024-25) = TRAIN; 2025 (=2025-26) = TEST. The 41 rows dated 2026-10-20 are dropped. Rows with min>0 only (box rows = played).
- Pre-game mean: mu = min_ewm10 (pre-game) x rate_s, rate_s = (sum stat over the player's last 25 PRIOR games + 150 x league_rate_s) / (sum minutes over those games + 150); league_rate_s = running league stat/minute over all rows with date strictly before the game date (carried across seasons). Stats s: pts, reb, ast, tpm. Player needs >=5 prior games and non-null min_ewm10.
- Pre-game filter: min_ewm10 >= 28 (primary). Sensitivity (descriptive only, declared now): min_ewm10 >= 22.
- Dispersion: NB(mu, r_s), var = mu + mu^2/r_s, r_s from grid {2,3,4,6,8,12,20,40,80} maximizing TRAIN log-likelihood on filtered rows (per stat). TEST never used.
- Floor k_s per player-game: integer k>=1 minimizing |P(X>=k) - 0.80| with P from the NB above. The leg is KEPT only if that P is in [0.74, 0.86]; else the player-stat has no leg that game. Leg hit y = stat >= k.
- Marginal recalibration: p_i = expit(logit(P_i) + delta_s). delta_s is solved on TRAIN so mean p_i = TRAIN hit rate of stat s. For rho ESTIMATION on a fold, delta is re-solved on that fold (estimation, not prediction). For the LOG-SCORE test, TRAIN delta is applied to TEST (prediction). Marginals are identical across all joint models scored, only the dependence differs.
- Known limitation: legs exist only for players who played (scratches void in live Kalshi); early-exit injuries count as misses. Fixed thresholds are not live Kalshi rungs. Real-ask pricing is NOT used.

## 2. Pair types and estimator
Types follow engine/sim.py relationship(): within one game, a pair of legs on different player-stat cells: SP = same player, different stat; TM-S = teammates, same stat; TM-D = teammates, different stat; OP-S = opponents, same stat; OP-D = opponents, different stat. (LAD does not exist: one threshold per player-stat.) Cells reported: all five pooled over stats (PRIMARY table), and by stat / stat-pair (descriptive).
- PRIMARY estimator: latent-Gaussian (tetrachoric) rho - the dependence the builder actually applies (engine/sim.py: Gaussian copula, hit_i = Z_i < Phi^-1(p_i), pair rho from parlay_corr_v1.json by relationship type). Pooled pair moment estimator: find rho solving sum over pairs [y_i y_j - Phi2(z_i, z_j; rho)] = 0, z = Phi^-1(p) with the per-leg p above; Phi2 by Hermite (Mehler) series to order 16, solved on [-0.6, 0.9]. All pairs of legs in a game weighted equally.
- SECONDARY: pooled Pearson/phi on binary residuals, sum (y_i-p_i)(y_j-p_j) / sum sqrt(p_i q_i p_j q_j).
- Game-clustered bootstrap: 2000 draws, resample games with replacement, np.random.default_rng(20261203), one stream, draws consumed in fixed order TRAIN then TEST. Percentile 95% CI. Two-sided bootstrap p = 2 min(P(b<=0), P(b>=0)), floor 1/2001.

## 3. Confirmatory family (Holm, within this round; 5 tests, all on TEST)
 H1: tetrachoric rho for TM-S points-points (teammate, both points) = 0 (hunch: < 0).
 H2-H5: typed-rho (TRAIN tetrachoric by the five types, pooled over stats, applied by relationship type) vs FLAT rho .12 on every pair: mean log-score difference (typed - flat) for all-hit of k-leg same-game sets, k = 2, 3, 5, 10; H0 diff = 0.
PASS (all required): H1 CI upper bound < 0 AND Holm-adjusted p < .05; AND for each k in {2,3,5,10}: point diff > 0, 95% game-clustered CI lower bound > 0, Holm p < .05. Partial outcomes are reported as partial. Everything else (stat splits, Pearson, sensitivities, shipped rhos, independence) is descriptive.

## 4. Same-game set scoring
- For each TEST game with >= k legs, draw S=4 random k-subsets of its legs without replacement (rng seed 20261203 + k; SP pairs allowed; a variant excluding sets that contain any SP pair is reported descriptively). Games with < k legs are skipped and counted.
- Joint models on identical sets and identical marginals: INDEP (rho 0), FLAT (rho .12 all pairs), TYPED_TRAIN (primary), SHIPPED (parlay_corr_v1.json nba values by relationship type; descriptive; its fit window runs through 2026-10-20 so it overlaps TEST - not a clean comparator). Gaussian copula, correlation matrix repaired with engine.sim.nearest_psd when needed; all-hit probability by Monte Carlo, 40,000 shared normal draws per set (common random numbers across models), clipped to [1e-4, 1-1e-4].
- Log score of the all-hit event y_all: y log p + (1-y) log(1-p). Game-clustered bootstrap of the mean per-game difference (same 2000 draws, seed 20261203). Also obs / predicted all-hit by k (sum y / sum p) per model with game-clustered CI.

## 5. Secondary V-237a (NHL skater legs), descriptive only, no pass test
Only 2026-27 box scores exist (data/raw/nhl_box, ~335 games, Oct 16 - early Dec), so no multi-season split: TRAIN = game date < 2026-11-15, TEST >= 2026-11-15; if TEST has < 60 games it is pooled and labeled descriptive. Legs: SOG >= k (NB-style, P~0.80 band [0.74,0.86]) and points == 0 (the NO leg; kept if pre-game Poisson P(pts=0) in [0.74,0.86]); pre-game rates from prior games only (per-game rate shrunk to league with K=10 games; toi not used). Same pair types (SP / TM-S / TM-D / OP-S / OP-D), same tetrachoric estimator and bootstrap. No log-score test unless data allow; any NHL number is TOO SHORT-labeled.

## 6. Reporting / ledger
REPORT.md leads with counterarguments; n, CIs, confidence level (high/moderate/low), blunt. This is look 1 of this specific design; no variants added after seeing results except those declared above. Recommended builder rho set will be derived from TRAIN+TEST pooled only as a PAPER recommendation (not applied to live code).
