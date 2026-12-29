# FBQ-FS-20261228-0809-0001 — Same-player NBA points + threes joint overs

**Verdict: POSITIVE DEPENDENCE CONFIRMED (research only; NO TRADEABLE EDGE CLAIM).**  
**Date:** 2026-12-28 (queued PT).  
**Scope:** Test whether a player's points over and threes-made over hit jointly more often than the product of their marginals, using pregame lines only. Check near-miss lines and the inverse side. Focus sport: NBA. No bets/orders/APIs; no live model edits; no DB access; no git push.

## 1. Main result

Joint points-over + threes-over (`OO`) hit **much more often** than the product of the two marginals in every out-of-sample fold, including the Dec-2026 real-Kalshi holdout. Joint under-under (`UU`) is also above product, and the mixed cells (`OU`, `UO`) are below product. This is a strong positive-dependence result for the same player.

| Fold | Cell | n | Joint hit | P(points side) | P(threes side) | Marginal product | Lift | 95% CI by ET date | 95% CI by game | p (positive) | BH q |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 (test 2024-25) | OO | 6,013 | 0.3431 | 0.4815 | 0.4570 | 0.2200 | 1.559 | [1.524, 1.594] | [1.528, 1.594] | 0.0005 | 0.0006 |
| F1 | UU | 6,013 | 0.4046 | 0.5185 | 0.5430 | 0.2816 | 1.437 | [1.410, 1.464] | [1.412, 1.463] | 0.0005 | 0.0006 |
| F1 | OU | 6,013 | 0.1384 | 0.4815 | 0.5430 | 0.2614 | 0.529 | [0.501, 0.557] | [0.504, 0.554] | 0.0005 | 0.0006 |
| F1 | UO | 6,013 | 0.1139 | 0.5185 | 0.4570 | 0.2370 | 0.481 | [0.454, 0.508] | [0.457, 0.506] | 0.0005 | 0.0006 |
| F2 (test 2025-26) | OO | 5,629 | 0.3525 | 0.4857 | 0.4601 | 0.2235 | 1.577 | [1.542, 1.612] | [1.542, 1.614] | 0.0005 | 0.0006 |
| F2 | UU | 5,629 | 0.4066 | 0.5143 | 0.5399 | 0.2777 | 1.465 | [1.440, 1.489] | [1.440, 1.491] | 0.0005 | 0.0006 |
| F2 | OU | 5,629 | 0.1332 | 0.4857 | 0.5399 | 0.2622 | 0.508 | [0.480, 0.535] | [0.481, 0.536] | 0.0005 | 0.0006 |
| F2 | UO | 5,629 | 0.1077 | 0.5143 | 0.4601 | 0.2366 | 0.455 | [0.430, 0.479] | [0.430, 0.481] | 0.0005 | 0.0006 |
| F3 (Dec-2026 Kalshi) | OO | 1,196 | 0.2609 | 0.4490 | 0.4231 | 0.1900 | 1.373 | [1.308, 1.453] | [1.302, 1.444] | 0.0005 | 0.0006 |
| F3 | UU | 1,196 | 0.3888 | 0.5510 | 0.5769 | 0.3179 | 1.223 | [1.178, 1.268] | [1.175, 1.275] | 0.0005 | 0.0006 |
| F3 | OU | 1,196 | 0.1881 | 0.4490 | 0.5769 | 0.2590 | 0.726 | [0.676, 0.777] | [0.672, 0.777] | 0.0005 | 0.0006 |
| F3 | UO | 1,196 | 0.1622 | 0.5510 | 0.4231 | 0.2331 | 0.696 | [0.642, 0.750] | [0.633, 0.754] | 0.0005 | 0.0006 |

- `lift = observed joint hit / (observed points-side rate × observed threes-side rate)`.
- `p (positive)` is the one-sided cluster-bootstrap test for positive dependence (`OO`/`UU` lift > 1; `OU`/`UO` lift < 1), using the larger of the ET-date and game-clustered p-values. `q` is BH across all 57 formal ledger variants.
- F3 is a zero-refit holdout using real Dec-2026 Kalshi mid probabilities. `OO` lift is lower than in F1/F2 (1.37 vs 1.56-1.58) but remains far above 1.

**Interpretation:** the product of marginals is not a valid joint probability for these two same-player legs. Points and threes share minutes, usage, pace and game script; the data show that dependence directly.

## 2. Data and provenance (derived, read-only; data used ≤ 2026-12-26)

- **Historical F1/F2:** `data/projection_cache/nba_points_scored.pkl` (41,805 rows; 19,468 modal) and `data/projection_cache/nba_threes_scored.pkl` (21,013 rows; 17,295 modal). These contain real sportsbook `over_decimal` / `under_decimal` odds and pregame consensus probability `market_p`. Main line = `modal` flag. Market marginal `p_over` is the real-vig devig from decimal odds: `(1/over_dec) / (1/over_dec + 1/under_dec)`.
- **F3 Dec-2026:** `research/freebuff_runs/fbq794_work/agent37_inputs/f3_nba_quotes.parquet` (7,181 settled point/threes tickers; 17 ET dates, 2026-12-03..2026-12-25) derived from `research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl`. Main line = pregame rung with `mid_yes` closest to 0.5.
- **F3 box/outcome verification:** `research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet` (Nov 18-Dec 26 box scores). Joined by `game_id + player`; ET date is `date_et` already converted from UTC; DNP and zero-minute rows excluded.
- **Shared `fs_nba_base.parquet` / `fs_parlay_legs.parquet` were absent at the top level and were not used.** No `translated_main_fair` or synthetic-ask rows were used (0 rows). No SQLite database was opened.
- **F3 global coverage audit (read-only):** quote_time_log has 574 files, 3,284,278 pregame rows, 74,704 unique legs, 27 ET dates (2026-12-03..2026-12-29; filtered to game dates ≤ 2026-12-26 for this study). `results.jsonl` has 34,399 rows and 33,913 finalized Dec-2026 results over 26 settled dates. Coverage gate (15+ ET dates, 23k+ legs, 23k+ results) = **True**.
- **F3 paired panel:** 6,714 valid non-DNP quote-rows with box match; 100% match between Kalshi settlement and box-score over outcome. Main paired player-games: 1,196 over 17 ET dates and 109 games (2,392 point/threes tickers). Historical main pairs: 17,045 over 462 dates and 1,256 games.

## 3. Leakage and validity checks

- **Pregame-only selection:** historical lines/odds are pregame consensus; F3 uses `minutes_to_tip > 0`, real Kalshi bids/asks with spread ≤ 0.05 and asks in `[0.05, 0.95]`, and main line chosen from pregame `mid_yes` only. No post-game information is used to select the main line or market marginal.
- **Chronological folds:** F1 train 2023-24 → test 2024-25; F2 train 2023-24 + 2024-25 → test 2025-26; F3 train all history (2023-24..2025-26) → test Dec-2026. Game-ID overlap = **0** in F1, F2 and F3.
  - F1: 5,403 train / 6,013 test rows; train dates 2023-11-01..2024-04-14; test 2024-10-22..2025-04-13.
  - F2: 11,416 train / 5,629 test rows; train dates 2023-11-01..2025-04-13; test 2025-10-21..2026-04-12.
  - F3: 17,045 train / 1,196 test rows; test 2026-12-03..2026-12-25.
- **Date limit:** historical max used 2026-04-12; F3 max used 2026-12-25. No data dated after 2026-12-26 enters fitting or evaluation. Nov 28-29 dates excluded from historical folds (standard guardrail).
- **DNP / unmatched:** 0 DNP among matched F3 box rows; unmatched quote rows dropped; F3 box-settlement agreement 100% on the paired panel.
- **Near-miss caveat:** the `near_miss_any` and `near_miss_missed_over` subsets use post-game actual-vs-line outcomes to define the subset. They are **diagnostics requested by the task, not pregame strategies**; no ROI/EDGE claim is made from them.
- **No combo ROI claim:** no real same-player 2-leg combo quotes exist on disk. Product-of-single-leg odds/asks is not a real combo price, so no taker/maker ROI or EDGE claim is made. The mandatory maker fill simulator is not applicable because no maker-priced ROI/EDGE claim is made.

## 4. Near-miss lines and inverse side

### 4.1 Near-miss outcome subsets (main lines; diagnostic, post-game-defined)

`near_miss_any`: at least one leg landed exactly 0.5 from its main line (`|actual − line| = 0.5`). `near_miss_missed_over`: at least one leg missed its over by 0.5 (`actual = line − 0.5`). For `near_miss_missed_over`, joint `OO` is identically zero by construction, so only the inverse side (`UU`) is tested and counted.

| Fold | Subset | Cell | n | Lift | 95% CI by date | p positive-direction | p two-sided | BH q (directional) | BH q two-sided |
|---|---|---|---:|---:|---|---:|---:|---:|---:|
| F1 | near_miss_any | OO | 3,690 | 1.372 | [1.326, 1.420] | 0.0005 | 0.0010 | 0.0006 | 0.0011 |
| F1 | near_miss_any | UU | 3,690 | 1.200 | [1.175, 1.225] | 0.0005 | 0.0010 | 0.0006 | 0.0011 |
| F1 | near_miss_any | OU | 3,690 | 0.743 | [0.709, 0.775] | 0.0005 | 0.0010 | 0.0006 | 0.0011 |
| F1 | near_miss_any | UO | 3,690 | 0.711 | [0.675, 0.744] | 0.0005 | 0.0010 | 0.0006 | 0.0011 |
| F1 | near_miss_missed_over | UU | 2,342 | 0.963 | [0.957, 0.969] | 1.0000 | 0.0010 | 1.0000 | 0.0011 |
| F2 | near_miss_any | OO | 3,376 | 1.400 | [1.356, 1.442] | 0.0005 | 0.0010 | 0.0006 | 0.0011 |
| F2 | near_miss_any | UU | 3,376 | 1.237 | [1.210, 1.264] | 0.0005 | 0.0010 | 0.0006 | 0.0011 |
| F2 | near_miss_any | OU | 3,376 | 0.706 | [0.673, 0.739] | 0.0005 | 0.0010 | 0.0006 | 0.0011 |
| F2 | near_miss_any | UO | 3,376 | 0.678 | [0.646, 0.711] | 0.0005 | 0.0010 | 0.0006 | 0.0011 |
| F2 | near_miss_missed_over | UU | 2,068 | 0.967 | [0.961, 0.972] | 1.0000 | 0.0010 | 1.0000 | 0.0011 |
| F3 | near_miss_any | OO | 616 | 1.086 | [0.992, 1.193] | 0.0465 | 0.0930 | 0.0519 | 0.0967 |
| F3 | near_miss_any | UU | 616 | 1.052 | [0.999, 1.112] | 0.0495 | 0.0990 | 0.0542 | 0.1009 |
| F3 | near_miss_any | OU | 616 | 0.932 | [0.845, 1.000] | 0.0510 | 0.1019 | 0.0548 | 0.1019 |
| F3 | near_miss_any | UO | 616 | 0.934 | [0.857, 1.006] | 0.0430 | 0.0860 | 0.0490 | 0.0913 |
| F3 | near_miss_missed_over | UU | 353 | 0.959 | [0.947, 0.973] | 1.0000 | 0.0010 | 1.0000 | 0.0011 |

- Near-miss-any pairs still show positive dependence (`OO` lift 1.37-1.40 historical; 1.09 F3 with CI touching/near 1; F3 BH q ≈ 0.052-0.055, just above 0.05).
- On the `near_miss_missed_over` subset, the inverse joint `UU` is **slightly below** the product of its marginals (lift 0.959-0.967; two-sided BH q ≈ 0.0011). The positive-direction test gives p = 1 because the observed lift is below 1. This is a post-game selection effect (conditioning on a leg narrowly missing its over guarantees that leg is under and changes the marginal selection), not evidence of exploitable inverse-side value.

### 4.2 Adjacent-rung pregame lines

`adj_lower` / `adj_upper`: shift both points and threes lines to the nearest available lower/upper pregame rung for that player-game, where both stats have that rung. Historical coverage is limited (682 lower-both, 1,929 upper-both pairs), so these are secondary checks.

| Fold | Rung | Cell | n | Lift | 95% CI by date | p positive | BH q |
|---|---|---|---:|---:|---|---:|---:|
| F1 | adj_lower | OO | 246 | 1.359 | [1.237, 1.504] | 0.0005 | 0.0006 |
| F1 | adj_lower | UU | 246 | 1.729 | [1.521, 1.983] | 0.0005 | 0.0006 |
| F1 | adj_upper | OO | 279 | 1.829 | [1.620, 2.084] | 0.0005 | 0.0006 |
| F1 | adj_upper | UU | 279 | 1.354 | [1.261, 1.472] | 0.0005 | 0.0006 |
| F2 | adj_lower | OO | 161 | 1.302 | [1.182, 1.451] | 0.0005 | 0.0006 |
| F2 | adj_lower | UU | 161 | 1.528 | [1.332, 1.762] | 0.0005 | 0.0006 |
| F2 | adj_upper | OO | 1,185 | 1.982 | [1.859, 2.123] | 0.0005 | 0.0006 |
| F2 | adj_upper | UU | 1,185 | 1.257 | [1.219, 1.300] | 0.0005 | 0.0006 |
| F3 | adj_lower | OO | 395 | 1.078 | [1.054, 1.104] | 0.0005 | 0.0006 |
| F3 | adj_lower | UU | 395 | 3.136 | [2.587, 3.768] | 0.0005 | 0.0006 |
| F3 | adj_upper | OO | 856 | 2.914 | [2.423, 3.466] | 0.0005 | 0.0006 |
| F3 | adj_upper | UU | 856 | 1.066 | [1.042, 1.092] | 0.0005 | 0.0006 |

Positive dependence is stronger at shifted tail rungs, where the independent product is small. These cells have much smaller n and some are near the tails of the ladder; treat them as secondary evidence, not a standalone trading signal. Mixed-cell results for all adjacent variants are in the ledger.

## 5. Calibration

### 5.1 Marginal market calibration (main-line test rows; real-vig / Kalshi mid)

| Fold | Stat | n | Observed over rate | Mean predicted | Brier | Log loss | ECE | Calibration intercept | Calibration slope |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | Points | 6,013 | 0.4815 | 0.4989 | 0.2490 | 0.6911 | 0.0174 | −0.0669 | 1.6789 |
| F1 | Threes | 6,013 | 0.4570 | 0.4783 | 0.2374 | 0.6670 | 0.0213 | −0.0774 | 1.1569 |
| F2 | Points | 5,629 | 0.4857 | 0.4987 | 0.2492 | 0.6915 | 0.0130 | −0.0494 | 1.5427 |
| F2 | Threes | 5,629 | 0.4601 | 0.4835 | 0.2407 | 0.6742 | 0.0234 | −0.0967 | 1.0094 |
| F3 | Points | 1,196 | 0.4490 | 0.4594 | 0.1839 | 0.5509 | 0.0273 | −0.0475 | 1.0593 |
| F3 | Threes | 1,196 | 0.4231 | 0.4166 | 0.1804 | 0.5438 | 0.0415 | 0.0731 | 1.1119 |

Marginal over probabilities are reasonably calibrated in aggregate. Mean predicted is slightly above observed in five of six cells (F3 threes is slightly under-predicted), and calibration slopes are above 1 (1.01-1.68). The independence joint model is much worse.

### 5.2 Joint calibration: independence vs train-fitted constant log-lift

`p_ind = q1 × q2` for `OO` (and `(1−q1)(1−q2)` for `UU`), where `q1,q2` are the pregame market marginals. The dependence model adds a single training-fold log-odds lift `c`: `p_dep = sigmoid(logit(p_ind) + c)`. F1/F2 fits use only the training seasons; F3 fit uses 2023-24..2025-26 only.

| Fold | Cell | n | Observed joint | Mean p_ind | Mean p_dep | Brier ind | Brier dep | ΔBrier (ind−dep) | ΔLogLoss | ECE ind | ECE dep | Calib intercept ind / dep | Calib slope | BH q (ΔBrier) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| F1 | OO | 6,013 | 0.3431 | 0.2386 | 0.3374 | 0.2324 | 0.2213 | +0.0112 | +0.0280 | 0.1048 | 0.0108 | 0.619 / 0.084 | 1.088 | 0.0006 |
| F1 | UU | 6,013 | 0.4046 | 0.2615 | 0.4018 | 0.2583 | 0.2377 | +0.0206 | +0.0490 | 0.1432 | 0.0154 | 0.604 / −0.010 | 0.945 | 0.0006 |
| F2 | OO | 5,629 | 0.3525 | 0.2411 | 0.3437 | 0.2380 | 0.2256 | +0.0123 | +0.0313 | 0.1114 | 0.0088 | 0.424 / −0.029 | 0.894 | 0.0006 |
| F2 | UU | 5,629 | 0.4066 | 0.2589 | 0.4002 | 0.2604 | 0.2386 | +0.0218 | +0.0522 | 0.1477 | 0.0094 | 0.569 / −0.016 | 0.892 | 0.0006 |
| F3 | OO | 1,196 | 0.2609 | 0.1937 | 0.2689 | 0.1650 | 0.1602 | +0.0048 | +0.0160 | 0.0684 | 0.0229 | 0.377 / −0.107 | 0.932 | 0.0378 |
| F3 | UU | 1,196 | 0.3888 | 0.3177 | 0.4423 | 0.2000 | 0.1998 | +0.0002 | +0.0066 | 0.0711 | 0.0733 | 0.300 / −0.287 | 0.883 | 0.5006 |

- Independence under-predicts joint `OO` by **10.4 pp** in F1, **11.1 pp** in F2, and **6.7 pp** in F3. Adding the training-fitted log-lift nearly removes the level bias and improves Brier/log loss in every fold; F3 `OO` ΔBrier is significant after BH (q = 0.0378).
- F3 `UU` is still under-predicted by independence (observed 0.389 vs p_ind 0.318), but the historical-fitted dependence lift is too large for F3 `UU` (mean p_dep 0.442), so the Brier gain is near zero and not significant. The dependence strength is lower in F3 than in F1/F2 for both `OO` and `UU`.
- Joint calibration slopes are near 1 (0.88-1.09) and unchanged by a constant log-lift, because a shift in log-odds moves the intercept, not the slope. The constant log-lift fixes calibration-in-the-large but not any remaining slope mis-calibration; a richer dependence model is needed for full calibration.

Reliability bins for joint `OO` under independence (`calibration_bins_oo_ind.csv`) show under-prediction in every populated bin: e.g. F1 `[0.20,0.30)` predicts 0.248 vs observed 0.359; F2 predicts 0.248 vs 0.362; F3 `[0.20,0.30)` predicts 0.234 vs 0.332, and F3 `[0.40,0.50)` predicts 0.474 vs 0.649. The gap is not confined to one segment.

## 6. Multiple-testing ledger

- **57 formal variants** are recorded in `fbq_fs_20261228_0809_0001_work/multiple_testing_ledger.csv`: 51 lift tests (12 main-line cells, 24 adjacent-rung cells, 12 near-miss-any cells, 3 near-miss-missed-over inverse cells) plus 6 dependence-calibration model comparisons.
- Primary directional family (57 tests): **BH q ≤ 0.05: 50**, **Holm ≤ 0.05: 48**; min BH q = 0.00059, min Holm q = 0.02849.
- Two-sided descriptive family (51 lift tests): **BH q ≤ 0.05: 47**, **Holm ≤ 0.05: 0** (min two-sided p = 0.001; Holm minimum = 0.051). The three `near_miss_missed_over` inverse cells are significant two-sided (q ≈ 0.0011) but not in the positive-dependence direction.
- Every tested variant (including non-significant and near-miss/adjacent variants) is in the ledger. Marginal calibration and reliability-bin tables are descriptive diagnostics, not additional hypothesis tests.

## 7. Limitations and interpretation

- **Dependence, not necessarily mispricing:** points and threes are both driven by minutes, usage, shot volume and game script. Positive dependence is expected and does not imply a betting edge. The market may already price same-player correlation into combo/RFQ quotes; no such real quotes were available here.
- **No real combo quote:** no real 2-leg same-player combo prices in the local ledger, so no taker/maker ROI or EDGE claim is made. A synthetic product of single-leg prices would not be a valid combo price.
- **Header/instrument change:** historical F1/F2 uses sportsbook consensus odds and main lines marked `modal`; F3 uses Kalshi strikes, multiple rungs per player, and a main line selected by pregame mid closeness. F3 has fewer paired player-games (1,196) over 17 ET dates.
- **Near-miss selection:** the near-miss outcome subset uses post-game actuals and is not a pregame strategy; the missed-over inverse result should not be read as an exploitable inverse-side signal.
- **Adjacent rungs:** historical adjacent-rung coverage is sparse (161-1,185 pairs), and F3 shifted rungs can lie near the tails of the ladder; large lifts there have wide uncertainty and should not be extrapolated as a broad pricing rule.

## 8. Next branch

1. Obtain a real **same-player 2-leg points+threes Kalshi combo / RFQ quote panel** (15+ ET dates) and compare the calibrated dependence model (not the independence product) against the real combo ask/mid. Gate on calibrated probability, fee-adjusted ROI, clustered CIs, and BH across variants.
2. If the market already charges a correlation haircut, test whether a richer calibrated copula/log-lift model (or a simple empirical joint table by line gap and player archetype) beats the market combo quote out of sample; only then consider a maker/taker claim, with the mandatory fill-conditional maker simulator.
3. For inverse-side work, use only pregame-observable selection rules (not post-game near-miss labels); the near-miss outcome result here is diagnostic only.

## 9. Artifacts

- Report: `research/freebuff_runs/FBQ-FS-20261228-0809-0001_same_player_points_threes_joint_overs.md`
- Script: `research/freebuff_runs/fbq_fs_20261228_0809_0001_study.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261228_0809_0001_work/results.json`
- Ledger CSV: `research/freebuff_runs/fbq_fs_20261228_0809_0001_work/multiple_testing_ledger.csv`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261228_0809_0001_work/calibration_summary.csv`
- Reliability bins: `research/freebuff_runs/fbq_fs_20261228_0809_0001_work/calibration_bins_oo_ind.csv`
- Run log: `research/freebuff_runs/fbq_fs_20261228_0809_0001_run.log`
- No raw prediction dumps retained. Shared input parquet files were not modified.
