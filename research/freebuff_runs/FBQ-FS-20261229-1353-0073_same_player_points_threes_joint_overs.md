# FBQ-FS-20261229-1353-0073 — Same-player NBA points + threes joint overs

**Verdict: POSITIVE DEPENDENCE CONFIRMED (research only; NO TRADEABLE EDGE CLAIM).**  
**Date:** 2026-12-29 (queued PT 13:53).  
**Scope:** Test whether a player's points over and three-pointers-made over hit jointly more often than the product of their marginals, using pregame lines only. Check near-miss lines and the inverse side. Focus sport: NBA. Data used ≤ 2026-12-26. Research only: no bets/orders/APIs; no SQLite database opened; no live model edits; no git commit/push.

## 0. Increment versus prior same-topic runs

The same question was already run twice on 2026-12-28 (`FBQ-FS-20261228-0809-0001` through 2026-12-25; `FBQ-FS-20261228-1812-0025` through 2026-12-26). Those reports were **not modified**; this is a new versioned file.

This run:
- Rebuilds the same panel from derived inputs and **replicates the core numbers exactly** (17,045 historical main pairs; 1,276 F3 main pairs over 18 ET dates; all main lifts and calibration deltas match the prior run to rounding).
- Adds **new pregame-conditional dependence tests**: 70 out-of-sample logistic recalibration models using pregame market features (all folds) and strictly-prior box-context features (F1/F2 only), compared with the constant log-lift dependence baseline.
- Adds **48 stratified descriptive lift tests** by pregame points-line level, threes-line level and threes-side probability.
- Counts every tested variant (175 rows) in one multiple-testing ledger with global and family-wise BH/Holm.

## 1. Main result (core replication)

Joint points-over + threes-over (`OO`) hit **much more often** than the product of the two observed marginals in every out-of-sample fold, including the Dec-2026 real-Kalshi holdout. Joint under-under (`UU`) is also above product, and mixed cells (`OU`, `UO`) are below product.

| Fold | Cell | n | Joint hit | P(points side) | P(threes side) | Marginal product | Lift | 95% CI by ET date | 95% CI by game | p (dir) | BH q |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 (test 2024-25) | OO | 6,013 | 0.3431 | 0.4815 | 0.4570 | 0.2200 | 1.559 | [1.526, 1.593] | [1.530, 1.591] | 0.0005 | 0.0009 |
| F1 | UU | 6,013 | 0.4046 | 0.5185 | 0.5430 | 0.2816 | 1.437 | [1.409, 1.466] | [1.412, 1.463] | 0.0005 | 0.0009 |
| F1 | OU | 6,013 | 0.1384 | 0.4815 | 0.5430 | 0.2614 | 0.529 | [0.501, 0.558] | [0.502, 0.554] | 0.0005 | 0.0009 |
| F1 | UO | 6,013 | 0.1139 | 0.5185 | 0.4570 | 0.2370 | 0.481 | [0.454, 0.508] | [0.456, 0.505] | 0.0005 | 0.0009 |
| F2 (test 2025-26) | OO | 5,629 | 0.3525 | 0.4857 | 0.4601 | 0.2235 | 1.577 | [1.544, 1.613] | [1.544, 1.614] | 0.0005 | 0.0009 |
| F2 | UU | 5,629 | 0.4066 | 0.5143 | 0.5399 | 0.2777 | 1.465 | [1.440, 1.489] | [1.440, 1.490] | 0.0005 | 0.0009 |
| F2 | OU | 5,629 | 0.1332 | 0.4857 | 0.5399 | 0.2622 | 0.508 | [0.482, 0.534] | [0.481, 0.535] | 0.0005 | 0.0009 |
| F2 | UO | 5,629 | 0.1077 | 0.5143 | 0.4601 | 0.2366 | 0.455 | [0.431, 0.480] | [0.430, 0.480] | 0.0005 | 0.0009 |
| F3 (Dec-2026 Kalshi, 18 ET dates) | OO | 1,276 | 0.2586 | 0.4483 | 0.4161 | 0.1865 | 1.386 | [1.320, 1.466] | [1.318, 1.455] | 0.0005 | 0.0009 |
| F3 | UU | 1,276 | 0.3942 | 0.5517 | 0.5839 | 0.3221 | 1.224 | [1.182, 1.265] | [1.181, 1.271] | 0.0005 | 0.0009 |
| F3 | OU | 1,276 | 0.1897 | 0.4483 | 0.5839 | 0.2617 | 0.725 | [0.680, 0.771] | [0.671, 0.776] | 0.0005 | 0.0009 |
| F3 | UO | 1,276 | 0.1575 | 0.5517 | 0.4161 | 0.2296 | 0.686 | [0.632, 0.738] | [0.625, 0.746] | 0.0005 | 0.0009 |

- `lift = observed joint hit / (observed points-side rate × observed threes-side rate)`.
- `p (dir)` is the one-sided cluster-bootstrap test in the expected direction (`OO`/`UU` lift > 1; `OU`/`UO` lift < 1), using the larger of the ET-date and game-clustered p-values. `q` is global BH across all 175 ledger rows.
- F3 is a zero-refit holdout using real Dec-2026 Kalshi mid probabilities; `OO` lift is lower than F1/F2 (1.386 vs 1.559/1.577) but stays far above 1.

## 2. Data coverage and provenance (derived, read-only; data ≤ 2026-12-26)

- **Historical F1/F2:** `data/projection_cache/nba_points_scored.pkl` (41,805 rows; 19,468 modal) and `data/projection_cache/nba_threes_scored.pkl` (21,013 rows; 17,295 modal). Real sportsbook `over_decimal` / `under_decimal` odds; market marginal `p_over` is the real-vig devig `(1/over_dec) / (1/over_dec + 1/under_dec)`. Main line = `modal`. 17,045 paired historical main rows over 462 ET dates and 1,256 games (`2023-24`: 5,403; `2024-25`: 6,013; `2025-26`: 5,629).
- **Strictly-prior context features:** `research/agent37_fleet/jobs/afl5_inputs/nba_box_history.parquet` (89,048 rows, 869 players). Features use `shift(1)` over played games sorted by `date_et`: prior-10 mean points/threes/minutes, prior-10 starter fraction, and rest days (99.0% / 99.95% coverage on historical pairs). No current-game information.
- **F3 Dec-2026:** rebuilt from `research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl`, filtered to ET slate dates 2026-12-03..2026-12-26 (`game_start_utc` → America/New_York), pregame `minutes_to_tip` 1–44 (>0), paired yes/no quotes, spread ≤ 0.05, asks in [0.05, 0.95], settled in `results.jsonl`. Main line = pregame rung with `mid_yes` closest to 0.5.
- **F3 coverage audit:** 613 quote files, 3,569,610 pregame rows, 80,750 unique legs, 28 ET dates (2026-12-03..2026-12-30); `results.jsonl` 35,508 rows, 35,005 finalized Dec-2026 rows over 27 settled dates. Multi-date coverage gate (15+ dates, 23k+ legs) = **True**.
- **F3 paired panel:** 7,681 settled quote rows through 2026-12-26; 7,173 valid non-DNP quote rows with box match (`research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet`); 1,276 main pairs over 18 ET dates and 117 games (2,552 tickers). Kalshi-vs-box over-outcome agreement = **1.000** for pts and tpm.
- **Rebuild check:** ticker set through 2026-12-25 is identical to the prior shared F3 panel (`fbq794_work/agent37_inputs/f3_nba_quotes.parquet`, 7,181 / 7,181 overlap).
- **Guardrails:** `translated_main_fair` rows used = 0; `fs_parlay_legs.parquet` not used; no SQLite opened; no synthetic-ask or maker ROI claim; all new files inside `research/freebuff_runs/`.

## 3. Leakage and validity checks

- **Pregame-only:** historical lines/odds are pregame consensus; F3 uses `pregame=true`, `minutes_to_tip > 0`, real Kalshi bids/asks, spread ≤ 0.05, and main line chosen from pregame `mid_yes`. No post-game data selects the main line or marginal. Context features are strictly prior (box `shift(1)`).
- **Chronological folds (zero game overlap):**
  - F1 train 5,403 rows / 399 games (2023-11-01..2024-04-14) → test 6,013 rows / 433 games (2024-10-22..2025-04-13); game overlap 0.
  - F2 train 11,416 rows / 832 games (2023-11-01..2025-04-13) → test 5,629 rows / 424 games (2025-10-21..2026-04-12); game overlap 0.
  - F3 train all 17,045 historical rows / 1,256 games → test 1,276 rows / 117 games (2026-12-03..2026-12-26); game overlap 0.
- **Date limit:** historical max 2026-04-12; F3 max 2026-12-26; rows after 2026-12-26 = 0 in both.
- **Other checks:** Nov 28–29 rows = 0 in both panels; F3 outcome match vs results = 1.000; DNP/unmatched rows dropped; no native 2-leg same-player combo quote exists on disk, so no ROI/EDGE claim is made.

## 4. Near-miss lines and the inverse side

"Near-miss lines" is checked two ways: (a) **near-miss outcomes** where at least one leg landed 0.5 from its main line (post-game diagnostic, not a pregame strategy); (b) **adjacent alternate lines** (the next lower/upper rung on each leg), which are pregame-observable.

### 4.1 Near-miss outcome subsets (main lines; diagnostics only)

`near_miss_any`: either leg's actual is 0.5 from its line (post-game label). `near_miss_missed_over`: at least one leg's actual is 0.5 below its line, so joint `OO` is identically 0; test the inverse side `UU`.

| Fold | Subset / Cell | n | Joint hit | Marginal product | Lift | 95% CI by date | p (dir) | BH q |
|---|---|---:|---:|---:|---:|---|---:|---:|
| F1 | near_miss_any OO | 3,690 | 0.2450 | 0.1785 | 1.372 | [1.327, 1.420] | 0.0005 | 0.0009 |
| F1 | near_miss_any UU | 3,690 | 0.3995 | 0.3330 | 1.200 | [1.174, 1.224] | 0.0005 | 0.0009 |
| F1 | near_miss_any OU | 3,690 | 0.1919 | 0.2583 | 0.743 | [0.708, 0.776] | 0.0005 | 0.0009 |
| F1 | near_miss_any UO | 3,690 | 0.1637 | 0.2301 | 0.711 | [0.677, 0.745] | 0.0005 | 0.0009 |
| F1 | near_miss_missed_over UU | 2,342 | 0.6294 | 0.6535 | 0.963 | [0.957, 0.969] | 1.000 | 1.000 |
| F2 | near_miss_any OO | 3,376 | 0.2645 | 0.1890 | 1.400 | [1.357, 1.444] | 0.0005 | 0.0009 |
| F2 | near_miss_any UU | 3,376 | 0.3948 | 0.3193 | 1.237 | [1.210, 1.265] | 0.0005 | 0.0009 |
| F2 | near_miss_any OU | 3,376 | 0.1813 | 0.2568 | 0.706 | [0.672, 0.737] | 0.0005 | 0.0009 |
| F2 | near_miss_any UO | 3,376 | 0.1594 | 0.2349 | 0.678 | [0.645, 0.711] | 0.0005 | 0.0009 |
| F2 | near_miss_missed_over UU | 2,068 | 0.6446 | 0.6667 | 0.967 | [0.962, 0.972] | 1.000 | 1.000 |
| F3 | near_miss_any OO | 657 | 0.2070 | 0.1888 | 1.096 | [1.004, 1.196] | 0.0230 | 0.0398 |
| F3 | near_miss_any UU | 657 | 0.3379 | 0.3197 | 1.057 | [1.004, 1.113] | 0.0305 | 0.0508 |
| F3 | near_miss_any OU | 657 | 0.2268 | 0.2450 | 0.926 | [0.852, 0.997] | 0.0245 | 0.0420 |
| F3 | near_miss_any UO | 657 | 0.2283 | 0.2465 | 0.926 | [0.847, 1.000] | 0.0280 | 0.0475 |
| F3 | near_miss_missed_over UU | 383 | 0.5796 | 0.6050 | 0.958 | [0.946, 0.970] | 1.000 | 1.000 |

- Near-miss `OO`/`UU` stay above product and mixed cells stay below, in the same direction as the main panel, but the F3 near-miss lift shrinks to ~1.10 (OO) / ~1.06 (UU).
- **Inverse side:** when at least one leg missed over by 0.5, joint under-under `UU` is *slightly below* product (lift 0.958–0.967; two-sided p ≈ 0.001, BH q for two-sided family ≈ 0.0011), not above. It is not an exploitable inverse signal: the subset is defined by post-game outcomes and the effect is small and in the "less than independent" direction.

### 4.2 Adjacent alternate lines ("near-miss lines", pregame-observable)

| Fold | Rung | Cell | n | Joint hit | Marginal product | Lift | 95% CI by date |
|---|---|---|---:|---:|---:|---:|---|
| F1 | adj_lower | OO | 246 | 0.4675 | 0.3441 | 1.359 | [1.235, 1.503] |
| F1 | adj_lower | UU | 246 | 0.2927 | 0.1693 | 1.729 | [1.526, 1.995] |
| F1 | adj_lower | OU | 246 | 0.0894 | 0.2128 | 0.420 | [0.266, 0.570] |
| F1 | adj_lower | UO | 246 | 0.1504 | 0.2738 | 0.549 | [0.419, 0.671] |
| F1 | adj_upper | OO | 279 | 0.2832 | 0.1549 | 1.829 | [1.617, 2.078] |
| F1 | adj_upper | UU | 279 | 0.4910 | 0.3627 | 1.354 | [1.258, 1.460] |
| F1 | adj_upper | OU | 279 | 0.1577 | 0.2860 | 0.551 | [0.450, 0.646] |
| F1 | adj_upper | UO | 279 | 0.0681 | 0.1964 | 0.347 | [0.204, 0.487] |
| F2 | adj_lower | OO | 161 | 0.4161 | 0.3195 | 1.302 | [1.187, 1.447] |
| F2 | adj_lower | UU | 161 | 0.2795 | 0.1829 | 1.528 | [1.338, 1.771] |
| F2 | adj_lower | OU | 161 | 0.0932 | 0.1898 | 0.491 | [0.293, 0.671] |
| F2 | adj_lower | UO | 161 | 0.2112 | 0.3078 | 0.686 | [0.561, 0.798] |
| F2 | adj_upper | OO | 1,185 | 0.2262 | 0.1141 | 1.982 | [1.859, 2.127] |
| F2 | adj_upper | UU | 1,185 | 0.5477 | 0.4356 | 1.257 | [1.218, 1.298] |
| F2 | adj_upper | OU | 1,185 | 0.1443 | 0.2564 | 0.563 | [0.509, 0.614] |
| F2 | adj_upper | UO | 1,185 | 0.0819 | 0.1939 | 0.422 | [0.356, 0.489] |
| F3 | adj_lower | OO | 422 | 0.7583 | 0.7017 | 1.081 | [1.058, 1.106] |
| F3 | adj_lower | UU | 422 | 0.0829 | 0.0263 | 3.148 | [2.663, 3.740] |
| F3 | adj_lower | OU | 422 | 0.0782 | 0.1348 | 0.580 | [0.453, 0.690] |
| F3 | adj_lower | UO | 422 | 0.0806 | 0.1372 | 0.587 | [0.453, 0.698] |
| F3 | adj_upper | OO | 917 | 0.0709 | 0.0231 | 3.066 | [2.531, 3.819] |
| F3 | adj_upper | UU | 917 | 0.7666 | 0.7189 | 1.066 | [1.043, 1.091] |
| F3 | adj_upper | OU | 917 | 0.0763 | 0.1241 | 0.615 | [0.522, 0.713] |
| F3 | adj_upper | UO | 917 | 0.0862 | 0.1339 | 0.643 | [0.509, 0.754] |

- Every adjacent `OO`/`UU` cell is above product and every mixed cell is below product. Historical adjacent coverage is sparse (161–1,185 pairs); F3 shifted rungs can sit near ladder tails (large lifts there have wide uncertainty and should not be extrapolated as a broad pricing rule).

## 5. Calibration and dependence model

Train-fitted constant log-odds lift `c` (`p_dep = sigmoid(logit(p_ind) + c)`), evaluated out of sample on each fold:

| Fold | Cell | n | Observed joint | Mean p_ind | Mean p_dep | Brier ind | Brier dep | ΔBrier (ind−dep) | ΔLogLoss | ECE ind | ECE dep | Calib slope | Calib intercept ind / dep | p (dir) | BH q |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| F1 | OO | 6,013 | 0.3431 | 0.2386 | 0.3374 | 0.23243 | 0.22126 | +0.01117 | +0.02795 | 0.1048 | 0.0108 | 1.088 | 0.619 / 0.084 | 0.0005 | 0.0009 |
| F1 | UU | 6,013 | 0.4046 | 0.2615 | 0.4018 | 0.25825 | 0.23768 | +0.02057 | +0.04904 | 0.1432 | 0.0154 | 0.945 | 0.604 / −0.010 | 0.0005 | 0.0009 |
| F2 | OO | 5,629 | 0.3525 | 0.2411 | 0.3437 | 0.23797 | 0.22564 | +0.01233 | +0.03128 | 0.1114 | 0.0088 | 0.894 | 0.424 / −0.029 | 0.0005 | 0.0009 |
| F2 | UU | 5,629 | 0.4066 | 0.2589 | 0.4002 | 0.26042 | 0.23861 | +0.02181 | +0.05223 | 0.1477 | 0.0094 | 0.892 | 0.569 / −0.016 | 0.0005 | 0.0009 |
| F3 | OO | 1,276 | 0.2586 | 0.1937 | 0.2688 | 0.16431 | 0.16003 | +0.00427 | +0.01488 | 0.0660 | 0.0276 | 0.919 | 0.344 / −0.133 | 0.0290 | 0.0488 |
| F3 | UU | 1,276 | 0.3942 | 0.3183 | 0.4429 | 0.20293 | 0.20162 | +0.00131 | +0.00971 | 0.0759 | 0.0713 | 0.859 | 0.306 / −0.265 | 0.3293 | 0.4648 |

- Independence under-predicts joint `OO` by **10.4 pp** in F1, **11.1 pp** in F2 and **6.5 pp** in F3. Adding the training-fitted constant log-lift nearly removes the level bias and improves Brier/log loss in every fold; F3 `OO` ΔBrier is significant after global BH (q = 0.0488).
- F3 `UU` is still under-predicted by independence (observed 0.394 vs p_ind 0.318), but the historical-fitted lift is too large for F3 `UU` (mean p_dep 0.443), so the gain is small and not significant (q = 0.4648).
- Reliability bins (in `calibration_bins_oo.csv`) show independence under-predicts `OO` in every F3 bin (e.g. bin [0.00,0.10): predicted 0.061 vs observed 0.120; bin [0.20,0.30): 0.235 vs 0.330), while the constant-lift model is near-centred in most bins.
- Marginal calibration (pts/tpm over) is close to the market in all folds (full table in `calibration_summary.csv`).

## 6. New: pregame-conditional dependence (OOS recalibration)

Each model fits logistic regression on train fold only with `[intercept, logit(p_ind), standardized feature(s)]` and is tested on the held-out fold against the constant-lift baseline. `ΔBrier = Brier(base) − Brier(model)`; positive is better. 70 tests in ledger (`recal_free_slope` 6, `feature_recal_market` 30, `feature_recal_context` 24, `feature_recal_combined` 10).

**Result: no robust pregame-conditional improvement.** Global Holm ≤ 0.05 = **0 of 175**. Global BH ≤ 0.05 hits among the new models = 4 rows, all concentrated in F3:
- F3 UU `mkt_logit_gap`: n=1,276, ΔBrier +0.00436, ΔLL +0.01113, p_dir 0.0005, family BH q=0.0075, family Holm q=0.0150.
- F3 UU `mkt_min_marg`: n=1,276, ΔBrier +0.00417, ΔLL +0.01029, p_dir 0.0005, family BH q=0.0075, family Holm q=0.0150.
- F3 UU `comb_market_all`: n=1,276, ΔBrier +0.00406, ΔLL +0.01066, p_dir 0.0005, family BH q=0.0050, family Holm q=0.0050.
- F2 OO `comb_market_all`: n=5,629, ΔBrier +0.00098, ΔLL +0.00214, p_dir 0.0130, global BH q=0.0227, family BH q=0.0650 (not family-significant).

None of these replicates across folds: the same features are ~0 or negative in the other folds (e.g. F1 OO `mkt_logit_gap` ΔBrier −0.00009, p=0.895; F2 OO −0.00002, p=0.565; F3 OO +0.00088, p=0.145). The F3 UU hits appear to correct the known F3 UU level/slope shift (constant lift over-predicts F3 UU mean 0.443 vs observed 0.394), not a stable conditioning signal. Free-slope (Platt) recalibration is also null (ΔBrier −0.00008 to +0.00090; p_dir 0.064–0.936).

**Context features (strictly-prior box; F1/F2 only):** all 24 tests null. Best is F2 UU `ctx_prior_m10_pts` (ΔBrier +0.000265, p_dir 0.048 uncorrected, family BH q=0.932). All F1 context rows are within ±0.00046 Brier and none has p_dir < 0.37. Combined all-pregame model: F2 OO ΔBrier +0.000715 (p=0.054), F1 OO +0.000131 (p=0.414), F1 UU −0.001072 (p=0.947), F2 UU +0.000079 (p=0.441). F3 context features are unavailable (no multi-week prior box context attached to F3), so F3 tests only market features.

## 7. New: stratified descriptive lift (pregame-observable strata)

All 48 strata (3 folds × 2 sides × 8 strata) have lift > 1 and family BH q ≤ 0.05. Ranges:
- OO lift: F1 1.426–1.643; F2 1.465–1.673; F3 1.224–1.564.
- UU lift: F1 1.358–1.542; F2 1.392–1.553; F3 1.138–1.641.

By pregame stratum:
- **Threes line (`line_tpm`):** OO lift is higher at lines ≥1.5 than at 0.5 in all folds (F1 1.595/1.634 vs 1.426; F2 1.624/1.608 vs 1.465; F3 1.456/1.542 vs 1.224); UU lift is lower at 0.5 than at higher lines in F1/F2 but higher at 0.5 in F3 (not stable).
- **Points line (`line_pts`):** OO lift declines with line in F1/F2 (≤10.5: 1.600/1.673; ≥18.5: 1.486/1.504) but is lowest in the ≤10.5 bin in F3 (1.338 vs 1.447/1.448); UU declines with line in all folds (1.46/1.52/1.41 → 1.39/1.39/1.17).
- **Threes-side probability (`p_tpm`):** consistent across folds for OO — lift is higher when `p_tpm < 0.50` (F1 1.643 vs 1.483; F2 1.673 vs 1.487; F3 1.564 vs 1.229) — and for UU the opposite (lower when `p_tpm < 0.50`: 1.379 vs 1.542; 1.407 vs 1.553; 1.138 vs 1.641). This is a descriptive gradient only; the corresponding feature models do not improve calibration robustly (see §6), so it is not a validated pricing rule.

## 8. Multiple testing and gates

- **Ledger = 175 tests** (`core_lift` 51, `stratified_lift` 48, `feature_recal_market` 30, `feature_recal_context` 24, `feature_recal_combined` 10, `calibration_const_lift` 6, `recal_free_slope` 6), all in `multiple_testing_ledger.csv` with one-sided and two-sided p-values and global + family-wise BH/Holm.
- **Global BH q ≤ 0.05: 104 (one-sided), 105 (two-sided); global Holm ≤ 0.05: 0.** With 175 tests and the bootstrap p floor 0.0005, the smallest possible global Holm value is 0.0005 × 175 ≈ 0.0875, so no test can pass global Holm at this ledger size.
- **Family-wise:** core_lift BH 48 / Holm 44; stratified_lift BH 48 / Holm 48; feature_recal_market BH 2 / Holm 2; feature_recal_context 0 / 0; feature_recal_combined BH 1 / Holm 1 (global BH 2); calibration_const_lift BH 5 / Holm 4; recal_free_slope 0 / 0.
- **Gates:** positive dependence replicated (`OO` lift > 1 in all folds; min main OO lift 1.386); constant lift beats independence Brier in all folds for OO; no robust pregame-conditional improvement (global Holm 0; F3-UU-only BH hits not replicated); no real same-player 2-leg combo quotes → **no tradeable ROI/EDGE claim**.

## 9. Limitations and interpretation

- **Dependence, not necessarily mispricing:** points and threes share minutes, usage, shot volume, pace and game script. Positive dependence is expected; the product of marginals is not a valid joint probability. The market likely prices same-player correlation into SGP/combo quotes, but no real combo quotes are on disk here, so this is a calibration result, not an edge.
- **No real combo quote / no ROI claim:** product-of-single-leg prices is not a valid combo price. No taker/maker ROI, EDGE=True, or deployable fix is claimed; the mandatory maker fill simulator is not applicable.
- **Instrument/header change:** historical F1/F2 uses sportsbook consensus devig and `modal` main lines; F3 uses Kalshi strikes with the main line selected by pregame `mid_yes` closeness. F3 has 1,276 paired player-games over 18 ET dates.
- **Near-miss selection:** near-miss outcome subsets use post-game actuals (diagnostic only); adjacent-rung shifts have sparse historical coverage and tail-heavy F3 rungs.
- **Conditional tests:** F3 lacks prior-box context features; F1/F2 context tests use a single prior-10-game window and simple logistic recalibration. The F3-UU feature hits likely reflect F3 level shift correction rather than stable conditioning.

## 10. Artifacts

- Report: `research/freebuff_runs/FBQ-FS-20261229-1353-0073_same_player_points_threes_joint_overs.md`
- Prep script: `research/freebuff_runs/fbq_fs_20261229_1353_0073_prep.py`
- Compute script: `research/freebuff_runs/fbq_fs_20261229_1353_0073_compute.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261229_1353_0073_work/results.json` and root `research/freebuff_runs/fbq_fs_20261229_1353_0073_same_player_points_threes_joint_overs.json`
- Ledger CSV: `research/freebuff_runs/fbq_fs_20261229_1353_0073_work/multiple_testing_ledger.csv`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261229_1353_0073_work/calibration_summary.csv`
- Reliability bins: `research/freebuff_runs/fbq_fs_20261229_1353_0073_work/calibration_bins_oo.csv`
- Logs: `research/freebuff_runs/fbq_fs_20261229_1353_0073_prep.log`, `research/freebuff_runs/fbq_fs_20261229_1353_0073_work/agent37_run.log`
- No raw prediction dumps retained. Shared input parquet files were not modified. Prior study reports were not overwritten.
