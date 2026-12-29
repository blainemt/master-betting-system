# Exp 171 part B PREREG — scout-2026-12-02-169: CBB closing-spread sigma as a function of games played

Frozen Dec 3 2026 ~4:25 PM PT before any holdout number is computed. Paper/offline, read-only. Not a Kalshi price test (cannot be a WINNER).

## Data
data/cbb/features.parquet (final games, margin = home - away, min_games = prior games of the lower-count team) inner-joined on game_id to
data/cbb/closing_lines.parquet (one explicit_close row per game; close home margin cm = -home_spread). Rows need margin, home_spread.
FIT = seasons 2024, 2025, 2026 (2023-24..2025-26). HOLDOUT = season 2027 (2026-27) with PT start date <= 2026-11-30 (no Dec 1+ CBB outcome is read: IDEA-97 / Exp 166 forward locks).
Secondary chronological check: train 2024-2025, test 2026.

## Models (both centred on the close, e = margin - cm, mean 0)
- FIXED: sigma0 = sqrt(mean(e^2)) on the train set.
- STAGE: sigma(g) = a + b/(g+1), g = min_games, (a, b) by normal max likelihood on the train set (scipy Nelder-Mead, start a=11, b=0).
p_home = Phi(cm / sigma). y = 1 if margin > 0.

## Metric and rule
dLL = mean log loss(FIXED) - mean log loss(STAGE) on the test set (positive = STAGE better). PT-date cluster bootstrap B=4000, seed 1712, 95% CI.
Also: Gaussian NLL of e (density, both models), and favourite reliability at p_fav >= .80 by stage (g 0-2, 3-4, 5-8, 9+) with Wilson 95% CIs, for both models.
PASS only if holdout dLL CI lower > 0 AND the secondary 2026 test dLL > 0 (same sign). Kill (scout's rule): holdout dLL CI includes or is below 0, or P>=.80 favourite reliability under FIXED is at or above the diagonal at every stage (then the fixed sd is already safe for the 80% gate).
m: +2 (holdout dLL, secondary dLL).
