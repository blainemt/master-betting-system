# MR-45 PREREG — skewed CBB margin model for big spreads (IDEA-315, scout #250)
Written Dec 9 2026 (PT), committed BEFORE any model is fitted or scored. Paper only. No live changes.

## Disclosure of what I already saw
Scout #250's printed output (train <=2025 and holdout 2026+ cushion hit rates vs Normal, by |S| bucket, sd 11.18 train; holdout |S|>=15 sd 12.16, skew +.14, train skew +.28). Strategy Lab Exp 251 (market-implied sd 12.5 at |S|>=15, fitted on Dec 1-9 2026 Kalshi ladders). I have NOT fitted or scored anything in this study. Consequence: the 12.5 and the 12.16 numbers are holdout-contaminated; they make the Normal baselines STRONGER than a clean train-only baseline, which is conservative for the skew model.

## Data
- Games: data/cbb/games.parquet, final == True, joined to data/cbb/closing_lines.parquet (one explicit_close row per game; ESPN BET), spread S = |home_spread| > 0. Season = END year label: 2024 = 2023-24, 2025 = 2024-25, 2026 = 2025-26, 2027 = 2026-27 (partial, Nov 1 - Dec 9 2026).
- Residual R = (favorite margin) - S, favorite = the team the close lays points with. Margins are integers; thresholds below get a continuity correction (see Legs).
- FIT seasons: 2024, 2025 (n at |S|>=15 about 1,462). HOLDOUT: 2026 and 2027, reported separately and pooled (about 870 + 510 games at |S|>=15). Nothing in the holdout is used to choose anything except the "best Normal" label (below), which is chosen by holdout loss on purpose (that is conservative against the skew models).
- Buckets (fit separately per bucket): |S| in [0,8), [8,15), [15, inf). PRIMARY bucket: [15, inf). Others are context only.

## Legs (spread-rung outcomes)
For each game and each cushion c in {8,10,12,14,16,18,20,22}:
- Favorite-side leg: "fav wins by over K", K = S - c. y = 1[M > K], M = favorite's integer margin.
- Dog-side leg: "fav wins by over K" resolves NO, K = S + c (dog loses by less than S+c or wins). y = 1[M <= K].
- Model probability for an integer margin with continuity correction: K_eff = floor(K) + 0.5; P(M > K) = P(R > K_eff - S).
- Metric unit: per-leg log loss of the probability assigned to the observed outcome of the leg's side (clip p to [1e-4, 1-1e-4]). Per game average over its 16 legs (8 cushions x 2 sides) = one cluster value. PRIMARY metric = mean over all 16 legs per game, pooled over games. Co-reported: dog side only (scout #250's claim), fav side only, per-c, and legs where the best Normal's probability >= .80.
- Margin residual metric: log of the model's probability mass on the observed integer residual cell, P(R in [r-.5, r+.5]) (continuity corrected), mean per game.

## Models (all use the closing spread S as the center; fit only on FIT seasons unless a constant is stated)
Baselines (Normal on R):
- N112: mean 0, sd 11.2 (production sd, fixed).
- NFIT: mean 0, sd = RMS of train R in the bucket.
- NFITMU: mean and sd fitted on train R in the bucket.
- N286: IDEA-286 early-season inflation as logged in Exp 216: sd 11.66 for games with month Nov or Dec, 11.2 otherwise (constants, fixed; the 11.66 was partly fitted on 2026-labeled data, so it is holdout-contaminated; stated).
- N125: mean 0, sd 12.5 for |S|>=15 (Exp 251 market-implied; contaminated by Dec 2026 data); in other buckets use N112.
- Informational only, NOT eligible as the baseline: NORACLE = Normal with mean and sd fitted on the holdout bucket itself (upper bound for any Normal).
BEST NORMAL = the eligible baseline (N112, NFIT, NFITMU, N286, N125) with the lowest pooled holdout primary log loss in the |S|>=15 bucket.
Skew models (fit per bucket on train R):
- SKN: skew-normal (loc, scale, shape) by MLE (scipy.stats.skewnorm.fit, shape bounded to [-10, 10]).
- EMP: Gaussian-kernel-smoothed empirical residual distribution (bandwidth = 0.9 * min(sd, IQR/1.34) * n^-0.2); CDF = mean of Phi((x - r_i)/bw).

## Inference
Game-clustered bootstrap, 2000 draws, seed 20261203 (numpy default_rng), resampling games within the evaluated holdout set; the same draws are used for all comparisons of a set. Report mean difference (skew minus baseline; negative = skew better) with a 95% percentile CI and a two-sided bootstrap p; Holm over the 2 skew models for the primary test.
Descriptive: skewness of holdout R with a game bootstrap CI.

## Kalshi comparison (if legs exist)
- Legs: research/forward_tracker/log.jsonl, sport ncaab, market spread; latest row per (ticker, side) logged before tip with lead <= 3h and a two-sided quote (bid > 0); outcome from forward_tracker/results.jsonl (cross-checked against final scores; mismatches reported). Game joined by ESPN game_id to games.parquet; team side from the ticker's team code.
- Model p for the leg's side from each model above, using the closing S for that game (fit on FIT seasons). "Team wins by over X" -> if the team is the favorite P(M > X), if the dog P(M_fav < -X), with the same continuity correction.
- Comparators: Kalshi mid of the leg's side = (bid+ask)/2, and the ask. Log loss per leg, clustered by game, primary subset |S|>=15, secondary all spread legs. Legs are the tracker's own (>=.80 floor selection), not a random sample; stated in the report. The close S is later and sharper than what Kalshi had up to 3h out, which favors the models; stated.
- Testable only if >= 30 games at |S|>=15; otherwise report descriptively and call it NOT TESTABLE.

## Pass rule
P1 (history): on the pooled holdout at |S|>=15, primary metric, skew model (SKN or EMP) minus BEST NORMAL has 95% CI upper bound < 0 with Holm-adjusted p < .05, AND the point estimate is < 0 in each of holdout 2026 and 2027 separately.
P2 (market): on the Kalshi legs at |S|>=15, the same skew model minus Kalshi mid has CI upper < 0 (and also reported vs ask).
- PROMOTE (to a forward shadow column only, never straight to live) requires P1 and P2.
- P1 pass with P2 not testable or failed = FORWARD SHADOW only, no change to p.
- Otherwise KILL. A symmetric wider sd that explains the effect (NFIT/N125/NORACLE as good as the skew models) is a KILL for the skew idea even if the dog cushion miss is real.
