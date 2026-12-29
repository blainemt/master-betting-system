# Exp 181 PREREG — scout-2026-12-03-181 own-scoring CV vs NBA points floor legs (paper only)
Written Dec 4 2026 ~12:05 AM PT, BEFORE any 2026-27 (holdout) row was scored. Only `--train` (2023-25) has been run.
Script: research/strategy_lab/exp181_scout181_cv_floor.py. Fixed params: research/strategy_lab/exp181_fixed_params.json.

## Data / universe (identical for train and holdout)
- 2023-25 (season labels 2023, 2024, 2025 = 2023-24..2025-26): data/nba_factors/player_features.pkl (read-only).
- 2026-27 holdout: ESPN box-score cache /workspace/strategy_lab_cache/exp175_espn_nba (same loader as Exp 178), through the last completed game cached (Dec 2 2026).
- Played rows only (dnp==0, min>0). Features rebuilt for all seasons from played rows: min_ewm10 = prior-played-minutes EWM halflife 5 (cross-season), n_prior = prior played games (cross-season), pmean/psd = within-season prior played points mean/sd, k = within-season prior played games.
- Universe: min_ewm10>=28, n_prior>=10, k>=8, pmean in #163 tiers [14,18),[18,22),[22,26),[26,99). No starter flag in primary (scout definition); starter==1 is a sensitivity only.
- Train replication: n=15,193, 170 players (matches scout exactly).

## Fixed on 2023-25 (not re-cut on holdout)
- CV = psd/pmean. Tercile cut points per tier (low: cv < c1; high: cv >= c2):
  [14,18): 0.39245 / 0.44695; [18,22): 0.33197 / 0.38342; [22,26): 0.30823 / 0.34573; [26,99): 0.26482 / 0.31500.
- NB overdispersion r = 11.1458 (single, method of moments; var = mu + mu^2/r, mu = pmean).
- Shrunk own-sd weight w_own = 0.1 (grid 0..1 step 0.1, minimizing mean log loss at 10+ and 15+ on 2023-25).

## Estimator
- Floors 10+ and 15+ (primary); 20+ descriptive only.
- Tier-adjusted high-minus-low tercile gap: residual = hit - holdout tier hit rate; gap = mean residual (high tercile) - mean residual (low tercile).
- Player-clustered bootstrap, 2000 reps, seed 181, 90% percentile CI.

## Decision rule (10+ is the decision cell)
- Holdout n < 3,000 => TOO THIN (no verdict on the claim; descriptive only).
- Else gap > -1.0 pp => KILLED.
- Else gap <= -1.0 pp and 90% CI upper bound < 0 => SURVIVES.
- Else => NOT KILLED, inconclusive.
- 15+ reported with the same rule as a secondary (no separate verdict).

## Calibration variant (descriptive, no pass/fail)
- Base p = NB(mu=pmean, r fixed) P(pts >= k). Variant: sd = w_own*psd + (1-w_own)*sd_NB, NB moment-matched (Poisson-floor if var<=mu).
- Report holdout Brier and log loss for both, delta (variant - base) with player-clustered bootstrap 90% CI, and >=0.80-p bucket predicted vs realized.

## Counting
- Exploratory: m +0 (stays 331).

## Look-ahead caveats (stated up front)
- Conditioning on non-DNP and min>0 uses the outcome of playing; real floor legs can lose on a late scratch/early injury exit (min>0 rows with injury exits remain in).
- min_ewm10>=28 is a pre-game proxy for starters; starter==1 (lineup known ~30 min pre-tip) only in sensitivity.
- pmean is a within-season expanding mean, not the live model's mu; this tests the CV effect, not the live model itself.
