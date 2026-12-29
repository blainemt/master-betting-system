# FBQ-194: NBA AST/REB Hierarchical Minutes x Per-Minute Rate Model (2026-12-21)

**Verdict: NO EDGE.** The two-stage model is worse than the closing no-vig market on Brier and log-loss in both folds, and its conformal-style gated post-fee ROI is negative in both folds. The fixed-hyperparameter market-offset GBDT is also worse than the market. A Platt-recalibrated two-stage variant narrows the gap but still does not beat the market.

## Data and folds (read-only)
- Source: `research/freebuff_runs/fs_nba_base.parquet` (73,943 rows, read-only). `data/odds_hist.db` was **not opened**: closing no-vig (`nv_over`) and prices (`po`/`pu`) are already in the base.
- Panel: one row per (gid, pid, stat) main line for stat in {ast, reb}, 36,932 rows; Nov 28-29 excluded (all seasons). `over` matches `actual > line` on 100% of rows.
- F1: train 2023-24 -> test 2024-25 (12,646 pooled test rows, 433 games, 160 dates).
- F2: train 2023-24..2024-25 -> test 2025-26 (11,778 pooled test rows, 428 games, 159 dates).
- Zero gid overlap between train and test. Each training window is split by date: first 80% = fit, last 20% = calibration/gate.
- **No 2026-27 YTD fold**: `fs_nba_base` ends 2026-04-12.

## Model
- **Stage 1 (minutes):** Ridge mean `mu_min` and Ridge `|resid|` sd on pregame features: prior-10-game minutes mean and sd, |pregame spread| (`blowout_proxy`, verified = |`spread_proxy_home`|), squared spread, rest, B2B, 3-in-4, games last 7, `p_pf36` (foul rate), home, opponent pace. A low-minutes-regime mixture uses logistic `p_trunc` (~16% of rows in fit), with component offset about -10 min and sd about 3.7 min.
- **Stage 2 (rate):** per-minute EB rate `(prior_stat + k*r0)/(prior_min + k)`, with k chosen from {5,10,25,100,300,1000} by NB2 likelihood on the fit window (k*=25 in all four cells). NB2 regression of realized counts on `min * rate * exp(X beta)`, X = [opp DvP for stat, opp pace, home, B2B, opp B2B]. Opponent rebound-rate matchup is not available; DvP is the proxy.
- **Integration:** Monte Carlo, M=2,000 draws (minutes -> NB2 counts) -> P(stat > line) for the main line and alt rungs 1-6 (closed-form NB tail checked against MC, max diff 0.048 at 2,000 draws).
- **GBDT baseline:** LightGBM binary, `logit(nv_over)` init_score (market offset), fixed params (200 rounds, lr 0.03, 15 leaves), no tuning.
- **Gate:** Mondrian Wilson one-sided 95% bounds on calibration hit rate in 6 predicted-probability bins; bet over if `lo - (po+fee) > 0`, under if `(1-hi) - (pu+fee) > 0`. Taker fee `ceil(0.07 p (1-p) 100)/100`; maker stress `ceil(0.0175 p (1-p) 100)/100`.

## OOS results (pooled AST+REB; date-clustered bootstrap B=1000)

| Fold | Model | Brier | LogLoss | Brier diff vs market [date 95% CI] | LL diff vs market |
|---|---|---|---|---|---|
| F1 | market (no-vig close) | 0.2456 | 0.6842 | - | - |
| F1 | GBDT (market offset) | 0.2483 | 0.6900 | +0.0027 [+0.0016, +0.0039] | +0.0057 [+0.0034, +0.0082] |
| F1 | two-stage (raw) | 0.2616 | 0.7231 | **+0.0160 [+0.0135, +0.0187]** | +0.0389 [+0.0332, +0.0451] |
| F1 | two-stage + Platt (variant) | 0.2491 | 0.6913 | +0.0035 [+0.0025, +0.0045] | +0.0071 [+0.0050, +0.0092] |
| F2 | market (no-vig close) | 0.2456 | 0.6844 | - | - |
| F2 | GBDT (market offset) | 0.2471 | 0.6873 | +0.0014 [+0.0005, +0.0023] | +0.0030 [+0.0010, +0.0048] |
| F2 | two-stage (raw) | 0.2619 | 0.7230 | **+0.0163 [+0.0138, +0.0188]** | +0.0387 [+0.0329, +0.0444] |
| F2 | two-stage + Platt (variant) | 0.2489 | 0.6910 | +0.0033 [+0.0023, +0.0043] | +0.0066 [+0.0045, +0.0087] |

Two-stage vs GBDT: F1 +0.0133 [+0.0108, +0.0161]; F2 +0.0148 [+0.0124, +0.0175] (two-stage worse).
Two-stage + Platt vs GBDT: F1 +0.0008 [-0.0008, +0.0023] (not significant); F2 +0.0019 [+0.0005, +0.0032] (GBDT better).

Per stat (Brier, two-stage vs market): F1 AST 0.2606 vs 0.2448, REB 0.2625 vs 0.2463; F2 AST 0.2649 vs 0.2446, REB 0.2592 vs 0.2466. The gap is present in both stats and both folds.

Calibration-chosen blend weight (w on the two-stage probability, chosen on the calibration slice only): F1 AST 0.00, REB 0.25; F2 AST 0.20, REB 0.05. Pooled blend vs market: F1 +0.00017 [-0.00026, +0.00060]; F2 +0.00014 [-0.00026, +0.00051]. Neither is significant. The OOS-grid optimum is w=0.1 in F1 (-0.00024 Brier vs market), which is noise, not an edge.

## Post-fee gated ROI (pooled AST+REB; per contract, taker fee; date-clustered 95% CI)

| Fold | Gate | Bets | ROI | Date CI | Maker-stress ROI |
|---|---|---|---|---|---|
| F1 | two-stage | 1,279 | -6.21% | [-12.22%, -0.65%] | -3.99% |
| F1 | GBDT | 873 | -7.60% | [-14.66%, +0.04%] | -5.45% |
| F1 | market-only gate | 0 | - | - | - |
| F2 | two-stage | 1,894 | -12.30% | [-16.74%, -7.89%] | -10.13% |
| F2 | GBDT | 932 | -7.63% | [-14.29%, -1.41%] | -5.55% |
| F2 | market-only gate | 202 | -14.47% | [-28.33%, +1.19%] | -12.28% |

Ask proxy is the consensus closing `po`/`pu`, not an executable Kalshi ask. Maker stress only changes the fee, not fill quality.

## Multiplicity
- 90 tests in the BH/Holm family: ROI (3 models x 3 cells x 2 folds = 18) and Brier and log-loss diffs (6 comparisons x 2 metrics x 3 cells x 2 folds = 72). Bootstrap p-values are floored at 1/(B+1)=0.001.
- The core two-stage-vs-market Brier p-values are at the floor and survive BH. Two-stage gated ROI in F2 is significant but negative. Two-stage + Platt vs GBDT is not significant in F1.
- Full table: `fbq194_nba_ast_reb_minutes_rate_accuracy.json` -> `multiplicity`.

## Alt-rung probabilities (descriptive, not in BH family)
Two-stage alt-rung Brier is worse than the vig-inclusive implied price on every rung 1-6 in both folds (e.g., F2 rung 1 0.2292 vs 0.2142; rung 3 0.1011 vs 0.0921). The implied price is not de-vigged, so this is not a clean comparison, but it gives no sign of an edge.

## Verdict rules
- EDGE (gated ROI date CI > 0 in F1 and F2, BH q<=0.05): **not met**. Two-stage ROI is negative in both folds (F2 significantly).
- DEPLOYABLE FIX (beats market and GBDT on Brier and log-loss in both folds, CI upper < 0): **not met** for raw two-stage or for the Platt variant (the Platt variant fails on F1 vs GBDT).
- Final: **NO EDGE**.

## Why it missed
1. Miscalibration of the raw Monte Carlo probabilities (slope 0.68 with oracle minutes, 0.30 with the mixture on F1 AST). Platt recalibration on the calibration slice reduces the Brier gap from +0.016 to about +0.0035 but does not close it. The count model is roughly right in mean and variance (mean slope 0.90), so the mismatch is at the threshold level.
2. Information gap: the market (closing no-vig) already absorbs lineup, injury and minute news that this model lacks. Teammate-out features could not be built for 2023-26 (the injury CSV covers only 2026-12-08..17), so the minutes model has no lineup or availability signal.
3. Stage-1 minute errors: on F1 AST, predicted mean minutes is ~0.9 min above realized (28.1 vs 27.2; a 2024-25 level shift the model does not capture), and the low-minutes mixture pulls the mean back down to 26.5. Net effect is mean probability 0.45 vs realized 0.48.
4. The gate is conservative: Wilson bounds on 6 bins have little power, so few bets pass in F1, and the GBDT/market gates do no better.

## Next hypothesis
Market-offset two-stage: use `logit(nv_over)` as the offset and let the minutes and rate stages model only the residual, with lineup/availability features added from a pregame-snapshot source (not the Dec-2026 injury CSV). Test with the same F1/F2 folds and the same Brier/LL and gated-ROI tests, with the EDGE/DEPLOYABLE rules unchanged.

## Deviations from the spec
- **Conformal gate replaced:** GH-008's |y-p| quantile margin is degenerate for binary outcomes (margin about 0.5 at p=0.5, so no bets pass). Replaced with Mondrian Wilson bounds per calibration bin.
- **Teammate availability omitted** (not reconstructable from the read-only sources for 2023-26).
- **Platt variant added after** the raw result showed miscalibration; it is reported as a variant only. The pre-declared verdict uses the raw two-stage model.
- **EB grid extended** from {25,100,300,1000} to {5,10,25,100,300,1000} after k*=25 sat on the boundary. k*=25 remained the optimum.
- Stage-1 `p_trunc` is a low-minutes regime (foul trouble, minutes cuts, blowouts), not blowout-only.
- GBDT is fixed-parameter with no tuning, so the GBDT baseline is weak.
- No 2026-27 YTD fold (not in the base). Nov 28-29 excluded in all seasons.
- No SQLite opened. No bets, RFQs, or Kalshi calls. Nothing committed or pushed.

## Artifacts
- `fbq194_nba_ast_reb_minutes_rate.py`: pipeline (read-only parquet input)
- `fbq194_nba_ast_reb_minutes_rate_accuracy.json`: metrics, CIs, multiplicity, diagnostics, verdict
- `fbq194_nba_ast_reb_minutes_rate_accuracy.md`: this report
- `fbq194_work/fbq194_oos_predictions.parquet`: OOS row-level probabilities and gate outcomes (2.7 MB total work dir)
