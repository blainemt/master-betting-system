# FBQ-FS-20261229-1554-0097 — Same-player NBA points + threes joint overs (refill v2)

**Verdict: POSITIVE DEPENDENCE CONFIRMED AND REPLICATED; NEW COHERENT 2x2 MODELS BEAT INDEPENDENCE OUT OF SAMPLE; NO PLAYER-HISTORY PERSISTENCE; F3 TIMING GRADIENT IS EXPLORATORY ONLY (research only; NO TRADEABLE EDGE CLAIM).**
**Date:** 2026-12-29 (queued PT 15:54).
**Scope:** Test whether a player's points over and three-pointers-made over hit jointly more often than the product of their marginals, using pregame lines only. Check near-miss lines and the inverse side. Focus sport: NBA. Data used ≤ 2026-12-26. Research only: no bets/orders/APIs; no SQLite database opened; no live model edits; no git commit/push.

## 0. Increment versus prior same-topic runs

The same question was already run four times on 2026-12-28/29 (most recently `FBQ-FS-20261229-1353-0073`). Those reports were **not modified**; this is a new versioned file with a new study ID.

This run:
- Rebuilds the same paired panel from derived inputs and **replicates the core numbers exactly** (17,045 historical main pairs over 462 ET dates and 1,256 games; 1,276 F3 main pairs over 18 ET dates and 117 games; all main lift point estimates, near-miss `near_miss_any` lift point estimates and constant-lift calibration deltas match the prior run to rounding (bootstrap CI endpoints use a new seed and differ only at the 3rd decimal)).
- Adds **directional near-miss subsets and their inverse sides**: `near_miss_hit_over` OO (a leg hit over by 0.5), `near_miss_missed_over_exact1` UU (exactly one leg missed over by 0.5), `near_miss_both_legs` (both legs within 0.5 of line), and a wider ±1.5 threshold `near_miss_15_any`.
- Adds **coherent full 2x2 joint-distribution models** trained only on the train fold (one-parameter odds-ratio lift preserving both marginals, and a Gaussian copula with a trained tetrachoric correlation), evaluated OOS on multiclass Brier/log loss against independence.
- Adds **strictly-prior player co-hit history features** (prior-10 / expanding residual and lift, prior y correlation, prior pair count) with OOS logistic recalibration on F1/F2/F3-holdout, plus a split-half persistence test across players.
- Adds **F3-internal temporal split** (first 9 ET dates train, last 9 ET dates test) with pregame quote-timing/spread features, F3 timing/spread strata, pregame context strata (books, prior minutes, rest), and a **within-ET-date permutation placebo** of the dependence.
- Counts every tested variant (186 rows) in one multiple-testing ledger with global and family-wise BH/Holm.

## 1. Main result (core replication)

Joint points-over + threes-over (`OO`) hit **much more often** than the product of the two observed marginals in every fold, including the Dec-2026 real-Kalshi holdout. Joint under-under (`UU`) is also above product, and mixed cells (`OU`, `UO`) are below product.

| Fold | Cell | n | Joint hit | P(points side) | P(threes side) | Marginal product | Lift | 95% CI by ET date | 95% CI by game | p (dir) | BH q |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 (test 2024-25) | OO | 6,013 | 0.3431 | 0.4815 | 0.4570 | 0.2200 | 1.559 | [1.525, 1.594] | [1.528, 1.591] | 0.0005 | 0.0009 |
| F1 | UU | 6,013 | 0.4046 | 0.5185 | 0.5430 | 0.2816 | 1.437 | [1.411, 1.464] | [1.412, 1.462] | 0.0005 | 0.0009 |
| F1 | OU | 6,013 | 0.1384 | 0.4815 | 0.5430 | 0.2614 | 0.529 | [0.502, 0.557] | [0.504, 0.555] | 0.0005 | 0.0009 |
| F1 | UO | 6,013 | 0.1139 | 0.5185 | 0.4570 | 0.2370 | 0.481 | [0.453, 0.508] | [0.456, 0.505] | 0.0005 | 0.0009 |
| F2 (test 2025-26) | OO | 5,629 | 0.3525 | 0.4857 | 0.4601 | 0.2235 | 1.577 | [1.543, 1.613] | [1.542, 1.614] | 0.0005 | 0.0009 |
| F2 | UU | 5,629 | 0.4066 | 0.5143 | 0.5399 | 0.2777 | 1.465 | [1.439, 1.488] | [1.439, 1.490] | 0.0005 | 0.0009 |
| F2 | OU | 5,629 | 0.1332 | 0.4857 | 0.5399 | 0.2622 | 0.508 | [0.481, 0.535] | [0.482, 0.534] | 0.0005 | 0.0009 |
| F2 | UO | 5,629 | 0.1077 | 0.5143 | 0.4601 | 0.2366 | 0.455 | [0.430, 0.480] | [0.430, 0.480] | 0.0005 | 0.0009 |
| F3 (Dec-2026 Kalshi, 18 ET dates) | OO | 1,276 | 0.2586 | 0.4483 | 0.4161 | 0.1865 | 1.386 | [1.326, 1.467] | [1.318, 1.453] | 0.0005 | 0.0009 |
| F3 | UU | 1,276 | 0.3942 | 0.5517 | 0.5839 | 0.3221 | 1.224 | [1.183, 1.265] | [1.178, 1.272] | 0.0005 | 0.0009 |
| F3 | OU | 1,276 | 0.1897 | 0.4483 | 0.5839 | 0.2617 | 0.725 | [0.681, 0.771] | [0.672, 0.775] | 0.0005 | 0.0009 |
| F3 | UO | 1,276 | 0.1575 | 0.5517 | 0.4161 | 0.2296 | 0.686 | [0.631, 0.740] | [0.623, 0.745] | 0.0005 | 0.0009 |

- `lift = observed joint hit / (observed points-side rate × observed threes-side rate)`.
- `p (dir)` is the one-sided cluster-bootstrap test in the expected direction (`OO`/`UU` lift > 1; `OU`/`UO` lift < 1), using the larger of the ET-date and game-clustered p-values (B = 2,000). `q` is global BH across all 186 ledger rows.
- **Placebo check:** permuting `y_tpm` within each ET date 500 times gives null mean lift 1.008 / 1.010 / 1.005 in F1/F2/F3 (95th pct 1.031 / 1.035 / 1.067). Observed lifts 1.559 / 1.577 / 1.386 are far outside the null (one-sided p = 0.002 in each fold; BH q = 0.0037). The dependence is not a date-composition artifact.

## 2. Data coverage and provenance (derived, read-only; data ≤ 2026-12-26)

- **Historical F1/F2:** `data/projection_cache/nba_points_scored.pkl` (41,805 rows; 19,468 modal) and `data/projection_cache/nba_threes_scored.pkl` (21,013 rows; 17,295 modal). Real sportsbook `over_decimal` / `under_decimal` odds; market marginal `p_over` is the real-vig devig `(1/over_dec) / (1/over_dec + 1/under_dec)`. Main line = `modal`. 17,045 paired historical main rows over 462 ET dates and 1,256 games (`2023-24`: 5,403; `2024-25`: 6,013; `2025-26`: 5,629).
- **Strictly-prior box context:** `research/agent37_fleet/jobs/afl5_inputs/nba_box_history.parquet` (89,048 rows, 869 players), `shift(1)` prior-10 / rest-days as in prior runs (99.0% / 99.95% coverage).
- **Strictly-prior player co-hit history:** derived from historical paired games only, computed per player with `shift(1)` rolling-10 / expanding over earlier paired games. Coverage: `prior10_cohit_resid` 86.3% historical, 89.7% F3 (attached by normalized player name from historical pairs through 2026-04-12 only; 525 players). First 5 games per player are NaN (`hist_first5_rows_prior10_nonnull = 0`, max prior pairs = 4), max rows per (player, date) = 1.
- **F3 Dec-2026:** rebuilt from `research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl`, filtered to ET slate dates 2026-12-03..2026-12-26 (`game_start_utc` → America/New_York), pregame `minutes_to_tip` 1–44 (>0), paired yes/no quotes, spread ≤ 0.05, asks in [0.05, 0.95], settled in `results.jsonl`. Main line = pregame rung with `mid_yes` closest to 0.5.
- **F3 coverage audit:** 613 quote files, 3,569,610 pregame rows, 80,750 unique legs, 28 ET dates (2026-12-03..2026-12-30); `results.jsonl` 35,508 rows, 35,005 finalized Dec-2026 rows over 27 settled dates. Multi-date coverage gate (15+ dates, 23k+ legs) = **True**.
- **F3 paired panel:** 7,681 settled quote rows through 2026-12-26; 7,173 valid non-DNP quote rows with box match; 1,276 main pairs over 18 ET dates and 117 games (2,552 tickers). Kalshi-vs-box over-outcome agreement = **1.000** for pts and tpm. Ticker set through 2026-12-25 is identical to the prior shared F3 panel (`fbq794_work/agent37_inputs/f3_nba_quotes.parquet`, 7,181 / 7,181 overlap).
- **F3 pregame timing fields:** `min_to_tip` = min minutes-to-tip across the two legs (median 30, range 1–44; within-game mean 8.6 distinct values, mean SD 6.6); `spr_max` median 0.02; `rung_dist_sum` median 0.475.
- **Guardrails:** `translated_main_fair` rows used = 0; `fs_parlay_legs.parquet` not used; no SQLite opened; no synthetic-ask or maker ROI claim; all new files inside `research/freebuff_runs/`.

## 3. Out-of-sample folds and leakage checks

| Fold | Train | Test | n train | n test | Train dates | Test dates | GID overlap |
|---|---|---|---:|---:|---|---|---:|
| F1 | 2023-24 | 2024-25 | 5,403 | 6,013 | 2023-11-01..2024-04-14 | 2024-10-22..2025-04-13 | 0 |
| F2 | 2023-24 + 2024-25 | 2025-26 | 11,416 | 5,629 | 2023-11-01..2025-04-13 | 2025-10-21..2026-04-12 | 0 |
| F3 | all historical (real-vig consensus) | Dec-2026 Kalshi | 17,045 | 1,276 | 2023-11-01..2026-04-12 | 2026-12-03..2026-12-26 | 0 |
| F3t (F3-internal) | first 9 ET dates | last 9 ET dates | 490 | 786 | 2026-12-03..2026-12-12 | 2026-12-13..2026-12-26 | 0 |

Leakage checks (all in `results.json`): max date allowed 2026-12-26; historical max 2026-04-12; F3 max 2026-12-26; 0 rows after max date; F3 `minutes_to_tip` 1–44 and all >0; no 11-28/11-29 rows; ET slate-date conversion before grouping; historical max date strictly before F3 min date; player prior features computed with `shift(1)` and F3 aggregates use historical pairs only; F3 Kalshi-box outcome match 1.000; no fold GID overlap (including F3t).

## 4. Near-miss lines and inverse side

### 4.1 Replicated near-miss subsets

`near_miss_any` (either leg within 0.5 of line) replicates the prior report: F1 OO lift 1.372 [1.328, 1.420], UU 1.200 [1.175, 1.225], OU 0.743, UO 0.711; F2 OO 1.400, UU 1.237, OU 0.706, UO 0.678; F3 OO 1.096 [1.008, 1.195], UU 1.057 [1.005, 1.116], OU 0.926, UO 0.926 (all family BH q ≤ 0.05).

### 4.2 New directional near-miss subsets and inverse side

All subsets are defined by post-game actuals (diagnostic selection subsets only, never features).

| Fold | Subset | Cell | n | Joint hit | Marginal product | Lift | 95% CI by date | p (dir) | BH q |
|---|---|---|---:|---:|---:|---:|---|---:|---:|
| F1 | one leg hit over by 0.5 (`hit_over`) | OO | 1,659 | 0.5449 | 0.5850 | 0.932 | [0.922, 0.941] | 1.000 | 1.000 |
| F2 | `hit_over` | OO | 1,574 | 0.5673 | 0.6043 | 0.939 | [0.929, 0.949] | 1.000 | 1.000 |
| F3 | `hit_over` | OO | 301 | 0.4518 | 0.4954 | 0.912 | [0.872, 0.945] | 1.000 | 1.000 |
| F1 | exactly one leg missed over by 0.5 (`missed_over_exact1`) | UU | 2,145 | 0.5953 | 0.6241 | 0.954 | [0.946, 0.961] | 1.000 | 1.000 |
| F2 | `missed_over_exact1` | UU | 1,920 | 0.6172 | 0.6428 | 0.960 | [0.953, 0.967] | 1.000 | 1.000 |
| F3 | `missed_over_exact1` | UU | 367 | 0.5613 | 0.5890 | 0.953 | [0.940, 0.967] | 1.000 | 1.000 |
| F1 | both legs within 0.5 (`both_legs`) | OO | 628 | 0.1911 | 0.1924 | 0.993 | [0.904, 1.082] | 0.568 | 0.699 |
| F2 | `both_legs` | OO | 547 | 0.2431 | 0.2363 | 1.029 | [0.950, 1.112] | 0.258 | 0.373 |
| F3 | `both_legs` | OO | 58 | 0.2586 | 0.2414 | 1.071 | [0.700, 1.527] | 0.353 | 0.490 |
| F1 | either leg within 1.5 (`near_miss_15_any`) | OO | 5,294 | 0.2877 | 0.1846 | 1.558 | [1.518, 1.602] | 0.0005 | 0.0009 |
| F1 | `near_miss_15_any` | UU | 5,294 | 0.4278 | 0.3248 | 1.317 | [1.295, 1.340] | 0.0005 | 0.0009 |
| F2 | `near_miss_15_any` | OO | 4,968 | 0.2989 | 0.1883 | 1.587 | [1.548, 1.629] | 0.0005 | 0.0009 |
| F2 | `near_miss_15_any` | UU | 4,968 | 0.4306 | 0.3200 | 1.346 | [1.322, 1.369] | 0.0005 | 0.0009 |
| F3 | `near_miss_15_any` | OO | 1,040 | 0.2154 | 0.1702 | 1.265 | [1.202, 1.338] | 0.0005 | 0.0009 |
| F3 | `near_miss_15_any` | UU | 1,040 | 0.3894 | 0.3442 | 1.131 | [1.095, 1.163] | 0.0005 | 0.0009 |

- **Inverse side:** when exactly one leg missed over by 0.5, joint under-under (`UU`) is slightly *below* the product of its subset marginals (lift 0.954–0.960, CI above 0, two-sided p ≈ 0.001); when one leg hit over by 0.5, joint `OO` is similarly slightly below product (0.912–0.939). These directional post-game selection subsets shrink the directional lift toward/below 1; they are not exploitable signals (subset is defined by post-game outcomes).
- Both-legs-near-miss subset lifts are statistically indistinguishable from 1 (lift 0.99–1.07, wide CIs; F3 n = 58). The wider ±1.5 near-miss subset preserves the full positive-dependence pattern in every fold.
- Adjacent-rung cells replicate the prior report unchanged: every `adj_lower`/`adj_upper` `OO`/`UU` lift is > 1 (F1 1.35–1.83; F2 1.26–1.98; F3 1.07–3.15) and mixed cells are < 1.

## 5. Coherent full 2x2 joint-distribution models (new, OOS)

Each fold fits **one** dependence parameter on train only while preserving both market marginals exactly: (a) odds-ratio lift OR (common odds ratio applied to all four cells), and (b) Gaussian copula with tetrachoric correlation `rho`. Models are evaluated OOS on the full 2x2 outcome vector (multiclass Brier = sum of squared errors over the four cells).

| Fold | OR (train) | rho (train) | Multiclass Brier ind / OR / copula | ΔBrier OR−ind | ΔBrier copula−ind | OR vs copula ΔBrier | Max marginal distortion |
|---|---:|---:|---|---:|---:|---:|---:|
| F1 | 9.349 | 0.708 | 0.73621 / 0.67431 / 0.67441 | +0.06190 (CI [0.0562, 0.0676]) | +0.06180 (CI [0.0562, 0.0676]) | +0.00010 (p=0.0045) | 0.0 |
| F2 | 9.822 | 0.718 | 0.73974 / 0.67246 / 0.67252 | +0.06728 (CI [0.0619, 0.0725]) | +0.06723 (CI [0.0619, 0.0727]) | +0.00005 (p=0.073) | 0.0 |
| F3 | 10.267 | 0.726 | 0.58703 / 0.56296 / 0.56313 | +0.02408 (CI [0.0165, 0.0309]) | +0.02390 (CI [0.0161, 0.0310]) | +0.00018 (p=0.265) | 0.0 |

- Both coherent models beat independence in every fold on multiclass Brier and log loss (all three `OR_vs_ind` and `COPULA_vs_ind` rows family Holm ≤ 0.05; family BH 0.00075). The odds-ratio and copula parameterizations are nearly indistinguishable (ΔBrier ≤ 0.0002), and the OR-versus-copula difference is significant only in F1 (tiny magnitude, family BH 0.006).
- **Cell calibration (F3):** observed vs independence vs OR vs copula means: UU 0.3942 / 0.3183 / 0.3913 / 0.3962; UO 0.1575 / 0.2227 / 0.1498 / 0.1449; OU 0.1897 / 0.2652 / 0.1922 / 0.1874; OO 0.2586 / 0.1937 / 0.2667 / 0.2715. Mean absolute bin gap in `calibration_bins_2x2.csv`: independence 0.158 / 0.110 / 0.082 (F1/F2/F3) vs OR 0.036 / 0.025 / 0.028 vs copula 0.036 / 0.046 / 0.032.
- Both models preserve the single-leg market marginals exactly (max distortion 0.0 by construction).

## 6. Calibration and constant log-lift dependence (replication)

Train-fitted constant log-odds lift `c` (`p_dep = sigmoid(logit(p_ind) + c)`), evaluated OOS on each fold:

| Fold | Cell | n | Observed joint | Mean p_ind | Mean p_dep | Brier ind / dep | ΔBrier | ΔLogLoss | ECE ind / dep | Calib slope dep | c | p (dir) | BH q |
|---|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---:|
| F1 | OO | 6,013 | 0.3431 | 0.2386 | 0.3374 | 0.23243 / 0.22126 | +0.01117 | +0.02795 | 0.1048 / 0.0108 | 1.088 | +0.493 | 0.0005 | 0.0009 |
| F1 | UU | 6,013 | 0.4046 | 0.2615 | 0.4018 | 0.25825 / 0.23768 | +0.02057 | +0.04904 | 0.1432 / 0.0154 | 0.945 | +0.649 | 0.0005 | 0.0009 |
| F2 | OO | 5,629 | 0.3525 | 0.2411 | 0.3437 | 0.23797 / 0.22564 | +0.01233 | +0.03128 | 0.1114 / 0.0088 | 0.894 | +0.506 | 0.0005 | 0.0009 |
| F2 | UU | 5,629 | 0.4066 | 0.2589 | 0.4002 | 0.26042 / 0.23861 | +0.02181 | +0.05223 | 0.1477 / 0.0094 | 0.892 | +0.656 | 0.0005 | 0.0009 |
| F3 | OO | 1,276 | 0.2586 | 0.1937 | 0.2688 | 0.16431 / 0.16003 | +0.00427 | +0.01488 | 0.0660 / 0.0276 | 0.919 | +0.519 | 0.0305 | 0.0502 |
| F3 | UU | 1,276 | 0.3942 | 0.3183 | 0.4429 | 0.20293 / 0.20162 | +0.00131 | +0.00971 | 0.0759 / 0.0713 | 0.859 | +0.665 | 0.3398 | 0.4753 |

- Independence under-predicts joint `OO` by 10.4 pp (F1), 11.1 pp (F2), 6.5 pp (F3); the constant log-lift removes nearly all of that bias and improves Brier/log loss in every fold for `OO`. F3 `UU` has a level shift relative to historical `c` (mean p_dep 0.443 vs observed 0.394).
- Marginal calibration is close to market in all folds (full table in `calibration_summary.csv`): e.g., F3 pts observed 0.4483 vs mean pred 0.4589 (ECE 0.0239), tpm 0.4161 vs 0.4164 (ECE 0.0394).

## 7. New: strictly-prior player co-hit history features (OOS recalibration)

Each model fits logistic regression on train fold only with `[intercept, logit(p_ind), standardized player-history feature(s)]` and is tested on the held-out fold against the constant-lift baseline. 42 tests (`feature_recal_player_history` 36; combined all-features `feature_recal_player_combined` 6).

**Result: no robust player-history conditioning.** Family-wise BH/Holm significant = **0** (min family BH q = 0.336). 17 of 42 point estimates have ΔBrier > 0; max ΔBrier = +0.000875, min = −0.001229. Three rows pass global BH only, in different folds/sides/features and not replicated:
- F1 UU `ctx_prior_all_cohit_resid`: n = 5,612, ΔBrier +0.000589, ΔLL +0.001194, date-cluster CI [−0.000015, 0.001184], p_dir = 0.0280, global BH q = 0.0469, family BH q = 0.336.
- F1 UU `ctx_prior_all_lift`: n = 5,612, ΔBrier +0.000591, ΔLL +0.001195, date-cluster CI [0.000019, 0.001131], p_dir = 0.0250, global BH q = 0.0430, family BH q = 0.336.
- F3 OO `ctx_prior10_y_corr`: n = 1,134, ΔBrier +0.000423, ΔLL +0.001137, date-cluster CI [0.000055, 0.000742], p_dir = 0.0120, global BH q = 0.0208, family BH q = 0.336.
- Combined all-player-history model: 0 family BH hits; e.g., F3 OO ΔBrier +0.000275 (p = 0.192), F3 UU −0.000002 (p = 0.510), F1/F2 small and non-significant.

**Split-half persistence:** among 372 players with ≥10 historical paired games, player mean `OO` residual in the first half does not predict the second half (Pearson r = −0.006, 95% bootstrap CI [−0.123, 0.110], permutation p_two = 0.919; Spearman r = +0.032, p_two = 0.542; `UU` residual Pearson r = −0.008, p_two = 0.886). Player-level dependence heterogeneity is not persistent in this panel.

## 8. New: F3 pregame timing/spread conditioning and F3-internal temporal split

F3 lacks the historical timing fields, so this is tested within F3 only: train = first 9 ET dates (2026-12-03..12-12, 490 pairs), test = last 9 ET dates (2026-12-13..12-26, 786 pairs). Models use the constant-lift baseline plus standardized feature(s). 10 tests (`f3_internal_recal`: free slope, 3 timing features, combined timing+market, × 2 sides) plus 8 descriptive strata (`stratified_f3_timing`).

| Side | Model / feature | n test | ΔBrier | ΔLogLoss | Coef (per SD) | 95% CI by date | p (dir) | Family BH | Family Holm |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| F3t OO | free slope | 786 | −0.00031 | −0.00086 | — | [−0.00059, −0.00002] | 0.9845 | 0.985 | 1.000 |
| F3t OO | `f3_min_to_tip` | 786 | +0.00706 | +0.01839 | +0.458 | [0.00336, 0.01031] | 0.0030 | 0.0075 | 0.021 |
| F3t OO | `f3_spr_max` | 786 | −0.00016 | −0.00063 | −0.019 | [−0.00053, 0.00016] | 0.8416 | 0.935 | 1.000 |
| F3t OO | `f3_rung_dist_sum` | 786 | +0.00061 | +0.00142 | −0.074 | [−0.00005, 0.00144] | 0.0715 | 0.143 | 0.429 |
| F3t OO | combined timing+market | 786 | +0.01050 | +0.03067 | — | [0.00681, 0.01437] | 0.0005 | 0.0017 | 0.005 |
| F3t UU | free slope | 786 | +0.00025 | +0.00160 | — | [−0.00026, 0.00097] | 0.1904 | 0.317 | 0.952 |
| F3t UU | `f3_min_to_tip` | 786 | +0.01328 | +0.03569 | −0.497 | [0.00983, 0.01878] | 0.0005 | 0.0017 | 0.005 |
| F3t UU | `f3_spr_max` | 786 | +0.00021 | +0.00127 | −0.049 | [−0.00050, 0.00115] | 0.2869 | 0.410 | 1.000 |
| F3t UU | `f3_rung_dist_sum` | 786 | −0.00038 | −0.00171 | −0.128 | [−0.00215, 0.00173] | 0.6672 | 0.834 | 1.000 |
| F3t UU | combined timing+market | 786 | +0.01748 | +0.04768 | — | [0.01161, 0.02399] | 0.0005 | 0.0017 | 0.005 |

- **`min_to_tip` gradient (pregame snapshot timing):** earlier pregame snapshots (larger minutes-to-tip) are associated with higher `OO` dependence and lower `UU` dependence relative to the market marginals; the sign replicates on both F3 halves (individual fit coefficients +0.46 / +0.56 SD for OO and −0.50 / −0.60 SD for UU) and survives controls for lines/margins/spread in the combined model. F3 descriptive strata (observed-marginal lift): OO lift 1.485 [1.375, 1.634] for `min_to_tip ≤ 30` vs 1.274 [1.207, 1.341] for `> 30`; UU lift 1.175 [1.126, 1.219] vs 1.276 [1.199, 1.361]. Relative to market product, `mean(y_joint)/mean(p1*p2)` is 1.677 for `> 30` vs 1.062 for `≤ 30` on OO, and 0.996 vs 1.439 on UU. All 8 timing/spread strata have positive dependence in OO/UU (family BH 0.0005).
- `f3_spr_max` (quote spread) is null; `f3_rung_dist_sum` is weak/non-significant.
- **Caveat:** this timing gradient is F3-only (no historical `minutes_to_tip` in the sportsbook panel to validate out-of-period); it is a descriptive dependence-shape shift, not a validated pricing rule, and there are no real same-player combo quotes to test a tradeable price.

## 9. New: pregame context strata (F1/F2, descriptive)

All 24 strata (2 folds × 2 sides × 6 strata) show lift > 1 with family BH q = 0.0005. `OO` lift ranges: F1 1.504–1.692; F2 1.491–1.614. `UU` lift ranges: F1 1.372–1.458; F2 1.398–1.492. There are no stable cross-fold extremes: single-book (`books_min = 1`) is higher than multi-book in F1 (1.692 vs 1.550) but lower in F2 (1.491 vs 1.587); low prior minutes (`≤ 30`) gives higher OO lift in both folds (1.594/1.514 vs 1.614/1.509; UU likewise 1.458/1.492 vs 1.403/1.415); rest `≤ 1` day is slightly higher in both folds. These are descriptive gradients only; prior feature recalibration was null (see prior report and §7).

## 10. Multiple testing and gates

- **Ledger = 186 tests:** `core_lift` 81 (51 replication + 30 new near-miss variants), `calibration_const_lift` 6, `joint_2x2_calibration` 9, `feature_recal_player_history` 36, `feature_recal_player_combined` 6, `f3_internal_recal` 10, `stratified_context` 24, `stratified_f3_timing` 8, `player_persistence` 3, `placebo_permutation` 3. All in `multiple_testing_ledger.csv` with one-sided and two-sided p-values and global + family-wise BH/Holm.
- **Global BH q ≤ 0.05: 112 (one-sided), 119 (two-sided); global Holm ≤ 0.05: 0.** With 186 tests and the bootstrap p floor 0.0005, the smallest possible global Holm value is 0.0005 × 186 ≈ 0.093, so no test can pass global Holm at this ledger size.
- **Family-wise:** core_lift BH 60 / Holm 56; calibration_const_lift BH 5 / Holm 4; joint_2x2_calibration BH 7 / Holm 7; feature_recal_player_history BH 0 / Holm 0; feature_recal_player_combined 0 / 0; f3_internal_recal BH 4 / Holm 4; stratified_context BH 24 / Holm 24; stratified_f3_timing BH 8 / Holm 8; player_persistence 0 / 0; placebo_permutation BH 3 / Holm 3.
- **Gates:** positive dependence replicated (`OO` lift > 1 in all folds; min main OO lift 1.386); placebo confirms dependence beyond date composition; coherent 2x2 odds-ratio and Gaussian copula models beat independence OOS in all folds; constant lift beats independence Brier in all folds for OO; new directional near-miss inverse-side subsets are slightly below product (diagnostic only); both-legs-near-miss ~1; wider ±1.5 subset preserves dependence; player-history persistence null; F3 `min_to_tip` gradient significant in F3-internal temporal test but unvalidated out-of-period; **no real same-player 2-leg combo quotes → no tradeable ROI/EDGE claim**.

## 11. Limitations and interpretation

- **Dependence, not mispricing:** points and threes share minutes, usage, shot volume, pace and game script. Positive dependence is expected; product of marginals is not a valid joint probability. The market likely prices same-player correlation into SGP/combo quotes, but no real combo quotes are on disk here, so this is a calibration result, not an edge.
- **No real combo quote / no ROI claim:** product-of-single-leg prices is not a valid combo price. No taker/maker ROI, EDGE=True, or deployable fix is claimed; the mandatory maker fill simulator is not applicable.
- **Instrument change:** historical F1/F2 uses sportsbook consensus devig and `modal` main lines; F3 uses Kalshi strikes with the main line selected by pregame `mid_yes` closeness. F3 has 1,276 paired player-games over 18 ET dates; F3t has 490/786 split pairs.
- **Near-miss selection:** directional near-miss subsets use post-game actuals (diagnostic only); F3 `both_legs` n is 58 with wide CIs.
- **F3 timing:** `min_to_tip` varies within game (mean 8.6 distinct values per game) and is pregame-observable, but the historical sportsbook panel lacks timing metadata, so the gradient cannot be validated on F1/F2 and could reflect quote-capture scheduling. Treat as exploratory.
- **Player-history features:** single prior-10 / expanding window and simple logistic recalibration; null family-wise results and null split-half persistence indicate dependence is not a stable player trait in this panel.

## 12. Artifacts

- Report: `research/freebuff_runs/FBQ-FS-20261229-1554-0097_same_player_points_threes_joint_overs.md`
- Prep script: `research/freebuff_runs/fbq_fs_20261229_1554_0097_prep.py`
- Compute script: `research/freebuff_runs/fbq_fs_20261229_1554_0097_compute.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261229_1554_0097_same_player_points_threes_joint_overs.json` and `research/freebuff_runs/fbq_fs_20261229_1554_0097_work/results.json`
- Ledger CSV: `research/freebuff_runs/fbq_fs_20261229_1554_0097_work/multiple_testing_ledger.csv`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261229_1554_0097_work/calibration_summary.csv`
- Reliability bins: `research/freebuff_runs/fbq_fs_20261229_1554_0097_work/calibration_bins_oo.csv`, `.../calibration_bins_2x2.csv`
- Logs: `research/freebuff_runs/fbq_fs_20261229_1554_0097_prep.log`, `.../fbq_fs_20261229_1554_0097_work/agent37_run.log`, `.../agent37_stdout.log`
- No raw prediction dumps retained. Shared input parquet files were not modified. Prior study reports were not overwritten.
