# Nightly deep 2026-12-27 — PREREG: NBA player-specific matchup elasticity

Backlog: P7 (B-MAT-01, B-MAT-02, B-FORM-03). Two-sided hypothesis.

## Novelty check
Checked research/NEGATIVE_RESULTS.md, research/freebuff_runs/MASTER_FINDINGS.md and git history.
Prior work tested generic defense-vs-position, generic pace, player-vs-specific-opponent head-to-head (FBQ-052), and NBA opponent-adjusted form (round 1471). No prior test found of estimating, for each NBA player and stat, how strongly that player's own production responds to the opponent's defensive allowance and to game pace.

## Factor
For each player-game and stat (points, rebounds, assists, threes), build strictly prior-day team defensive allowance: the opponent's shrunk average of the stat allowed per game relative to the league, and a pace proxy from combined team production.
Player-specific elasticity: exponentially weighted regression slope of the player's prior normalized production residual on the defensive allowance (and separately pace) faced in those prior games, shrunk toward zero.
Features:
- def_allow: current opponent defensive allowance.
- pace: current expected pace.
- personal_def: player-specific defensive elasticity × current def_allow.
- personal_pace: player-specific pace elasticity × current pace.
No current-day or future outcome enters any feature. Automated perturbation check required.

## Evaluation
1. Historical full-season walk-forward on research/freebuff_runs/fs_nba_base.parquet:
   - Fold 1: train 2023-24, test 2024-25.
   - Fold 2: train 2023-24 + 2024-25, test 2025-26.
   - 2026-27 if present.
   Baseline: L2 logistic regression on logit(no-vig market) + market dummies + generic def_allow and pace.
   Challenger: baseline + personal_def + personal_pace. Also report a market-only baseline.
   Secondary: high-alt NO rungs (synthetic historical thresholds, labeled as such).
2. Freeze coefficients fitted only on 2023-24 through 2025-26. Apply zero-refit to current 2026-27 forward-tracker NBA legs with real pre-tip Kalshi asks. Report Dec 26 separately.
   Current-season Kalshi dates before Dec 26 are previously exposed; all current comparisons are diagnostic and cannot alone certify a promotion.

## Metrics and decision
Log loss, Brier, game-clustered and date-clustered bootstrap 95% CIs (2,000 draws), Holm correction across registered primary tests, and ROI at Kalshi ask with fee ceil(0.07*p*(1-p)*100)/100 for legs where predicted probability exceeds ask + fee.
Winner requires: challenger improves both log loss and Brier versus baseline in both historical folds; pooled historical log-loss improvement survives Holm p<0.05; real-Kalshi challenger beats both the served model and the Kalshi ask on log loss and Brier; positive real-Kalshi ROI. Otherwise no promotion. Paper only.
