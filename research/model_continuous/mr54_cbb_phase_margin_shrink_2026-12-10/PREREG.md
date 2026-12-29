# MR-54 PREREG: phase-dependent shrinkage of CBB model mean_margin toward the closing market spread
Written 2026-12-10 before any outcome-based quantity (hit, margin error, log loss, Brier, fitted w) was computed. Paper only. Follow-up to MR-52 (research/model_continuous/mr52_cbb_fav_ml_reliability_2026-12-10/).
Pre-scoring looks (no outcomes used): column list and dtypes; row counts and closing-spread / moneyline coverage; sign check corr(mean_margin, -home_spread) = +0.908 (so market home margin = -home_spread, confirmed); p_home_win vs Normal(mean_margin/sd_margin): Phi(m/sd) - p_home_win is in [-0.0071, 0] with mean -0.0022 (p_home_win is slightly lower than the plain normal); sd_margin is 11.73 for almost all games and up to 15.6 early season; for the 2027 shadow games the closing_lines spread rows (DraftKings, priority 0) all have fetched_at AFTER start_utc (no pre-tip timestamp can be verified).

## Hypothesis
MR-52 found past model favorites at p >= 0.75 were overconfident in Jan-Mar (-5.8 pp) but not Nov-Dec (+1.5 pp), with exploratory margin slopes ~0.75 in Jan-Mar and ~1.12 in Nov-Dec. If the model mean is too extreme only in Jan-Mar, a phase-specific shrink toward the market margin should help in Jan-Mar and hurt nothing in Nov-Dec, and beat one global shrink weight. Expectation going in (stated so it can be wrong): the market is much better than the model, so any fitted w will be large in both phases and gains will mostly be "market information", not "phase information". The rule below is designed to separate those two.

## Data (read-only)
- `data/cbb/oos_predictions.parquet`, seasons 2025 and 2026 (season = end year), 12,592 finals. Out-of-sample construction taken as given.
- Outcome: home_win = home_score > away_score; home margin = home_score - away_score. Ties do not occur (assert).
- Market home margin m_mkt = -home_spread, using the file's own `home_spread` column (closing; 11,476 games, 91.6% / 90.7% by season). Games without home_spread: all arms equal M0 (shrink arms unchanged), coverage reported. The file's `phase` column is a line-source label and is NOT used.
- Power de-vig close: from the same file's `home_ml`, `away_ml`. Raw implied ph, pa (American), valid if both |odds| >= 100 and overround ph + pa in [0.99, 1.25]; solve k in [0.1, 5] with ph^k + pa^k = 1 (brentq); p_pow_home = ph^k. Games without a valid ML keep no power-close comparator (excluded from comparisons that need it, counted).
- Season phase: Pacific tip date from `start_utc`. ND = months 11-12; JM = months 1-3; OTHER = all other months (Oct, Apr), which appear only in "all phases" rows, never in a phase row.
- Bootstrap clusters = Pacific tip date.

## Arms (home-win probability for every game)
- M0 (primary baseline): p_home_win as given. Control M0n = Phi(mean_margin / sd_margin) (reported so the p_home_win vs Normal difference is visible; M0 vs M0n is not a decision input).
- Shrunk mean: m' = (1 - w) * mean_margin + w * (-home_spread); p' = Phi(m' / sd_margin) (sd_margin unchanged). Games with no home_spread: p' = p_home_win (unchanged).
- S_global: one w, fit leave-one-season-out (LOSO) on ALL training-season games that have a spread (ND, JM, OTHER).
- S_phase (PRIMARY candidate): w_ND and w_JM each fit LOSO on the other season's games of the SAME phase with a spread. Test-season OTHER-phase games use that fold's S_global w (those games appear only in all-phase totals).
- Fit objective (primary, fixed): minimize mean log loss of home-win p' = Phi(m'/sd_margin) on the training games; grid w in {0.000, 0.001, ..., 1.000}, argmin, ties to the smaller w. w is CLIPPED to [0, 1] (stated in advance, by construction of the grid). The 2025 test fold uses a w fit on 2026; the 2026 test fold uses a w fit on 2025.
- Secondary variants (reported, not used in the rule):
  - S_phase_mse: same, w fit by minimizing squared margin error of m' (closed-form OLS of (margin - m) on (m_mkt - m), clipped to [0, 1]), p' = Phi(m'/sd_margin).
  - S_phase_sd: S_phase with a second parameter k scaling the sd: p' = Phi(m'/(k * sd_margin)); (w, k) fit LOSO per phase on log loss over w in {0, 0.01, ..., 1} x k in {0.70, 0.72, ..., 1.30}.
  - S_ml_phase: shrink toward the power-de-vig-implied margin m_ml = sd_margin * Phi^-1(p_pow_home) (so w = 1 reproduces the power close probability), w fit per phase LOSO on log loss over training games with valid ML; applied only to test games with valid ML (others stay M0). Not natural enough to be primary; primary is the spread version.
- Comparators (not arms to beat in the rule): C_pow = p_pow_home; C_sp = Phi(-home_spread / sd_month) with sd 11.55 (Nov-Dec), 11.01 (Jan-Feb), 10.9 (Mar, Apr) as used in MR-52 (not re-verified); C_sp_file = Phi(-home_spread / sd_margin).

## Scoring
- Sets: ALL = all 12,592 games (each arm as defined, unchanged where no spread); V = games with a spread; C = games with both a spread and a valid ML (complete case for market comparisons).
- Groups: season (2025, 2026, pooled) x phase (ND, JM, all phases).
- Metrics: win-probability log loss (p clipped to [1e-6, 1-1e-6]) and Brier on the home-win outcome; margin RMSE of m' vs actual margin on V; favorite reliability.
- Favorite reliability: favorite side and set are DEFINED BY M0 (p_home_win >= 0.75 on either side, as MR-52; pf = max(p, 1-p)); the SAME games are scored for every arm; hit - p for each arm's favorite-side probability (arm p for the M0 favorite side). Also report the alternative where each arm defines its own favorites (sample changes) as a robustness table.
- Differences are (M0 - arm) so positive = arm better, and (S_global - S_phase) so positive = S_phase better.
- Bootstrap: date-clustered, B = 2000, numpy default_rng(20261210), percentile 95% CI; per-group generators drawn sequentially from one generator in fixed group order (stated in run.py). Fitted w are single point fits per fold (no CI on w, stated).

## Decision rule (fixed). KEEP for further PAPER work only if ALL hold, else DROP
R1. S_phase beats M0 on ALL-game log loss by >= 0.001 in BOTH 2025 and 2026 (point estimates).
R2. The pooled (2025 + 2026) date-clustered 95% CI of that gain has lower bound > 0.
R3. In Jan-Mar, S_phase beats S_global on log loss (S_global - S_phase > 0, all JM games) in BOTH seasons (point).
R4. Jan-Mar M0-defined favorite gap (hit - p) moves toward 0 under S_phase: |gap_S_phase| < |gap_M0| in BOTH seasons.
R5 (guard, added by me for the Nov-Dec live use case): S_phase is not worse than M0 on Nov-Dec log loss by more than 0.001 in either season (M0 - S_phase >= -0.001).
Separately reported, NOT in the rule: whether S_phase beats the power close C_pow (set C, log loss and Brier; edge vs market is not expected; a KEEP is NOT an edge claim), and S_phase vs S_global / S_phase_sd / S_phase_mse.
Even a KEEP is only a recommendation to run a forward paper test; nothing is promoted.

## 2027 descriptive (no rule)
Frozen weights = mean of the two LOSO-fold weights per phase (w_ND_frozen = average of the 2025-fold and 2026-fold ND weights; w_global_frozen likewise). Forecasts: research/cbb_track_2026-11-30/shadow/forecasts.jsonl, non-dry-run rows, Pacific date 2026-12-01..2026-12-09, latest observed_at strictly before start_utc per game (as MR-53). Market spread: `closing_lines.parquet` season-2027 row with home_spread, best priority; NOTE its fetched_at is after tip for all matching games, so it is the captured close, not a verified pre-tip quote (same object as in the backtest). Kalshi spread-ladder implied margins are NOT used (skipped, stated). Finals from `games.parquet` (season 2027, final). Games without a spread keep M0. Scored: ALL-games log loss/Brier, M0-defined favorites >= 0.75 hit - p for M0 / S_global / S_phase(ND frozen), vs power close from closing_lines ML where valid; date-clustered bootstrap, same seed. The 2027 forecasts are a travel-adjusted model (cbb_track_travel_v1), not the exact oos model; 9 tip dates, not independent confirmation.

## Outputs / verification
Scripts: run.py (results.json), verify.py (independent plain-python re-computation of fitted w, log loss differences, favorite gaps, using math.erf and golden-section / separate loops, own bootstrap seed), REPORT.md (counterarguments first, confidence levels, numbers copied from outputs). Keep files small.
