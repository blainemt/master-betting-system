# MR-55 PREREG: NBA prop model, probability mass at the exact X+ threshold (Kalshi Market Scout request after the Dec 10 regrade)
Written 2026-12-11 (PT) before any hit rate, log loss, PIT or gap number was computed. Paper only. No Codex. Nothing live is touched or wired.

## Pre-scoring disclosure (what I had already seen)
- I read research/execution_audit/2026-12-10_loss_analysis.md (Scout's numbers: 23 of 284 legs missed, 5 of 14 NO misses landed exactly on the line, points legs hit 88.9% vs ask 89.8%, n=72). I did not recompute any of them yet.
- Structural looks only: file schemas, row counts, box-score coverage, the list of Kalshi threshold values that appear in leg tickers (3PT 1-6, AST 2-12 even, PTS 5-45 by 5, REB 2-16 even), and the model code.
- Note: the user brief lists "Teason 3PT 3"; Scout's loss analysis says "Eason"/"Teason" inconsistently. Not material.

## Questions
Q1 (bug check). Does the served X+ to P(stat >= X) mapping include equality? An off-by-one is a BUG, not a calibration finding.
Q2 (calibration). Does the served NBA prop distribution put too little mass on stat == X, and too little on stat >= X, for NO legs at model p >= 0.80, by stat (3PT, REB, AST, PTS)?
Q3 (fix test). Out of sample, does any distribution change (Poisson, refit NB, mean-variance NB, zero/one inflation, minutes-variance zero inflation, hot-game heavier tail) improve log loss on X+ events, especially NO legs at p >= 0.80? Recommend only; nothing is wired live.

## What is being tested (verified by reading code, not by scoring)
- Served model: models/v2/nba predict_daily.py. Mean = GLM (v3_glm, minutes x rate chain with features) fit monthly. Distribution: PTS and REB use EmpiricalCount (models/v2/market/p0.py; smoothed Pearson-residual quantiles, continuity-corrected, atom below 0.5 at 0); AST and 3PT use NB2 (variance mu + alpha mu^2, alpha one scalar per stat). pmf is exported as a list indexed by integer count.
- Live mapping candidates: fwpool.py rr_p: py = sum(pmf[k:]) with k = Kalshi threshold X (P(Y>=X)); app_picks.py / capture_alias.py: over = 1 - sum(pmf[:floor(line)+1]) with line = X - 0.5 (recorder/kalshi_alt.py parse_market line = threshold - .5). Both are P(Y>=X) on paper. Q1 is tested empirically, below.

## Data (read-only)
- D1 past seasons, out of sample: re-run the served pipeline (models/v2/market p0.Core / p0.ResidualCore with the saved cols and chain from models/v2/nba/artifacts/p0/<market>.pkl, features from artifacts/p0/features.pkl.gz) with the repo's own monthly expanding folds (v3_runner.folds): test 2024-25 (served-family selection season, so not a clean test of V0, flagged) and 2025-26 (the frozen holdout). Each fold trains only on dates before the test month. Check: my reproduced V0 count log score and event log loss must match results.json holdout/cv summaries for v3_glm_empirical within 0.002, else report the discrepancy and use my reproduction only for relative comparisons.
- D2 forward 2026-27: data/predictions/nba_<date>*.json pmfs (served, including blowout and vacated adjustments) joined on (ESPN event_id, athlete_id) to realized stats from data/raw/nba_box and data/raw/nba_v2/box (union by game id, date >= 2026-10-20). One forecast per (event, player): the latest snapshot with forecast_built_at before game_tip_utc. Keep only players with minutes > 0 (served pmfs are conditional on playing), injury_effective_status not Out, pmf not [1.0], and not cold_start. Dec 10 PT games are not in the box files and are covered by D3.
- D3 Dec 10 tickets: data/real_kalshi_combos.jsonl leg_grades rows (DEC10B, GB50, GB100, GB250, GB500, GB1000), expiration_value as final. pmf from data/predictions/nba_2026-12-10*.json (snapshot reproducing model_p to 1e-6; if none do, say so).
- Rows: one per (player-game, stat). Events: Y >= X for X in the Kalshi ladder for that stat: 3PT {1..6}, AST {2,4,6,8,10,12}, PTS {5,10,...,45}, REB {2,4,...,16}. Cluster = game (event id).

## Definitions
- p_ge(X) = P(Y >= X) = sum pmf[X:]. YES leg wins on Y >= X, NO leg wins on Y <= X-1.
- Sets (selection by V0 only; the same (row,X) events are re-scored under every variant):
  S1 = all ladder events. S2 = NO legs with V0 P(Y<=X-1) >= 0.80. S3 = YES legs with V0 p_ge(X) >= 0.80. S4 = low YES floors for role players: (REB X=2, AST X=2, PTS X=5), p_ge >= 0.80 by V0 and min_mean10 < 20 (D1 only; D2 lacks minutes features).
- exact gap (per stat, set S): mean(1[Y==X]) - mean(pmf[X]). Positive = model gives too little mass at X.
- tail gap (per stat, S): mean(1[Y>=X]) - mean(p_ge(X)). For S2 a positive value = NO legs are overrated.
- exact share of misses: sum 1[Y==X] / sum 1[Y>=X] observed, vs model sum pmf[X] / sum p_ge(X) expected (Scout's 5 of 14 = 36% is only meaningful against this).
- PIT: randomized PIT u = F(y-1) + V*pmf[y], V uniform from seed 20261211, 10 bins, all rows by stat; plus the share of u in [0.9,1] (should be 0.10).
- Log loss = mean of -(y ln p + (1-y) ln(1-p)), p clipped to [1e-6, 1-1e-6].

## Variants (all see the same V0 mean; parameters are fit by count log-likelihood on the fitting rows only)
V0 served pmf. V1 Poisson(mu). V2 NB2, one alpha per stat. V3 NB with variance mu + exp(b0) mu^b1. V4 zero/one inflation: pmf' = (1-d0-d1) pmf0 + d0 delta_0 + d1 delta_1, d0,d1 per stat. V5 minutes-variance zero inflation: d0 = logistic(a + b*cv + c*ln(min_mean10)), cv = min_std10/max(min_mean10,1) (D1 only). V6 hot-game tail (PTS, 3PT, AST only): mean-preserving mixture (1-c) NB(mu0, alpha) + c NB(m*mu0, alpha), mu0 = mu/(1+c(m-1)), m in {1.5, 2.0}, c in {.01,.02,.04,.07,.10,.15}, alpha in {0.5,0.75,1.0} x V2 alpha, chosen by fit log-likelihood.
Two fitting protocols: P-A (production-like): fit on the fold's training rows in sample, test on the fold's test month. P-B (honest): fit on out-of-sample V0 rows of earlier seasons: 2024-25 OOS rows for the 2025-26 test; 2024-25 + 2025-26 OOS rows for D2. P-B is primary for promotion.

## Statistics
Game-clustered bootstrap, 2000 draws, seed 20261211 (fresh default_rng(20261211) per statistic, cluster ids sorted). 95% percentile CI. Paired log-loss difference d = LL(V0) - LL(V) (positive = variant better), pooled over events within stat and set. Two-sided bootstrap p = 2*min(P(d*<=0), P(d*>=0)) (floor 1/2000); Holm over the 4 stats x 5-6 variants family for the primary sets.

## Pass / kill rules
R1 BUG: any live mapping path that, on the Dec 10 legs, reproduces recorded model_p only with P(Y>X) or P(Y>=X+1) rather than P(Y>=X). If model_p is reproduced to 1e-6 by P(Y>=X) (or 1 - that for NO) on >= 95% of legs for which a snapshot is found, no bug.
R2 exact-threshold deficiency is REAL for a stat iff, on D1 2025-26 S2, exact gap > 0 with CI lower bound > 0 AND the 2024-25 S2 exact gap point estimate > 0 AND the D2 S2 point estimate is not negative. It matters for money only if the tail gap passes the same test; an exact gap with a clean tail gap is a split-of-mass issue, not an edge or a risk.
R3 PROMOTE-RECOMMEND variant V for stat s iff all of: (a) P-B on 2025-26, set S2: d > 0, CI lower > 0 and Holm p < 0.05; (b) P-B on 2025-26, set S1: d point >= 0; (c) P-A on 2025-26 S2 d point > 0; (d) D2 forward S2 d point > 0; (e) S3 not worse: d point on S3 > -0.001. A promote is a recommendation only; no live wiring in this round.
R4 DROP a variant that fails R3. R5 If R2 is false for every stat and no variant passes R3, verdict KEEP (no change). BUG overrides.
Confidence labels: high only if the CI excludes 0 in both seasons and the sign holds forward; moderate if one season; low otherwise.

## Known limits stated up front
- 2024-25 is the season the served distribution family was chosen on, so V0 vs challengers there is not fully clean; 2025-26 is the frozen holdout. Both seasons were also in the training of the shipped pickle, but our refits never see the test month.
- Served pmfs are conditional on playing. DNPs do not appear. Kalshi leg voids/DNP handling is not modeled.
- D2 uses snapshots that include live adjustments (blowout, vacated, participation) that D1 refits do not have, and D2 lacks minutes features so V5 is not scored forward.
- Dec 10 slate: 6 tickets, 284 graded legs, correlated within games. Descriptive only, no promotion.
