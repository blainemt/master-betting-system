# FBQ-FS-20261228-2351-0049 — Same-player NBA points + threes joint overs

**Verdict: POSITIVE DEPENDENCE CONFIRMED (research only; NO TRADEABLE EDGE CLAIM).**  
**Date:** 2026-12-29 (queued PT 2026-12-28 23:51).  
**Scope:** Test whether a player's points over and threes-made over hit jointly more often than the product of their marginals, using pregame lines only. Focus sport: NBA. Check near-miss lines and the inverse side. Data used ≤ 2026-12-26. Research only: no bets/orders/APIs; no SQLite opened; no live model edits; no git commit/push.

## 1. Main result

Joint points-over + threes-over (`OO`) hits more often than the product of the two marginals in every out-of-sample fold, including the Dec-2026 real-Kalshi holdout through 2026-12-26 (18 ET dates). Joint under-under (`UU`) is also above product, and the mixed cells (`OU`, `UO`) are below product. This is strong positive dependence for the same player.

| Fold | Cell | n | Joint hit | P(points side) | P(threes side) | Marginal product | Lift | 95% CI by ET date | 95% CI by game | p (positive) | BH q |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 (test 2024-25) | OO | 6,013 | 0.3431 | 0.4815 | 0.4570 | 0.2200 | 1.559 | [1.525, 1.592] | [1.529, 1.593] | 0.0005 | 0.0006 |
| F1 | UU | 6,013 | 0.4046 | 0.5185 | 0.5430 | 0.2816 | 1.437 | [1.410, 1.465] | [1.412, 1.463] | 0.0005 | 0.0006 |
| F1 | OU | 6,013 | 0.1384 | 0.4815 | 0.5430 | 0.2614 | 0.529 | [0.501, 0.556] | [0.505, 0.555] | 0.0005 | 0.0006 |
| F1 | UO | 6,013 | 0.1139 | 0.5185 | 0.4570 | 0.2370 | 0.481 | [0.453, 0.508] | [0.456, 0.505] | 0.0005 | 0.0006 |
| F2 (test 2025-26) | OO | 5,629 | 0.3525 | 0.4857 | 0.4601 | 0.2235 | 1.577 | [1.543, 1.612] | [1.541, 1.614] | 0.0005 | 0.0006 |
| F2 | UU | 5,629 | 0.4066 | 0.5143 | 0.5399 | 0.2777 | 1.464 | [1.440, 1.489] | [1.441, 1.489] | 0.0005 | 0.0006 |
| F2 | OU | 5,629 | 0.1332 | 0.4857 | 0.5399 | 0.2622 | 0.508 | [0.481, 0.534] | [0.482, 0.535] | 0.0005 | 0.0006 |
| F2 | UO | 5,629 | 0.1077 | 0.5143 | 0.4601 | 0.2366 | 0.455 | [0.430, 0.480] | [0.430, 0.482] | 0.0005 | 0.0006 |
| F3 (Dec-2026 Kalshi, 18 ET dates) | OO | 1,276 | 0.2586 | 0.4483 | 0.4161 | 0.1865 | 1.386 | [1.322, 1.462] | [1.318, 1.455] | 0.0005 | 0.0006 |
| F3 | UU | 1,276 | 0.3942 | 0.5517 | 0.5839 | 0.3221 | 1.224 | [1.181, 1.265] | [1.178, 1.274] | 0.0005 | 0.0006 |
| F3 | OU | 1,276 | 0.1897 | 0.4483 | 0.5839 | 0.2617 | 0.725 | [0.680, 0.770] | [0.671, 0.775] | 0.0005 | 0.0006 |
| F3 | UO | 1,276 | 0.1575 | 0.5517 | 0.4161 | 0.2296 | 0.686 | [0.632, 0.739] | [0.629, 0.744] | 0.0005 | 0.0006 |

- `lift = observed joint hit / (observed points-side rate × observed threes-side rate)`.
- `p (positive)` is the one-sided cluster-bootstrap test for positive dependence (`OO`/`UU` lift > 1; `OU`/`UO` lift < 1), using the larger of the ET-date and game-clustered p-values (B = 2,000). `q` is BH across all 66 formal ledger variants.
- Risk difference (`joint − product`) is +12.3 pp (F1), +12.9 pp (F2), +7.2 pp (F3) for `OO`. The over-indicator phi correlation is 0.494 (F1), 0.518 (F2), 0.294 (F3).

**Interpretation:** the product of marginals is not a valid joint probability for these two same-player legs. Points and threes share minutes, usage, pace and game script; the data show that dependence directly.

## 2. Data and provenance (derived, read-only; data used ≤ 2026-12-26)

- **Historical F1/F2:** `data/projection_cache/nba_points_scored.pkl` (41,805 rows; 19,468 modal) and `data/projection_cache/nba_threes_scored.pkl` (21,013 rows; 17,295 modal). These contain real sportsbook `over_decimal` / `under_decimal` odds. Main line = `modal` flag. Market marginal `p_over` is the real-vig devig from decimal odds: `(1/over_dec) / (1/over_dec + 1/under_dec)`.
- **F3 Dec-2026:** rebuilt fresh from `research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl`, restricted to ET slate dates 2026-12-03..2026-12-26 (latest pregame snapshot with `minutes_to_tip` 5..240, yes/no quotes paired, spread ≤ 0.05, asks in [0.05, 0.95], settled in `results.jsonl`). Main line = pregame rung with `mid_yes` closest to 0.5. ET slate date = `game_start_utc` converted to America/New_York before grouping.
- **F3 box/outcome verification:** `research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet` (Nov 18-Dec 26 box scores, 6,579 rows). Joined by `game_id + player`; DNP and zero-minute rows excluded. `box_date == ET slate_date` match = 1.000000 for both legs.
- **Shared `fs_parlay_legs.parquet` / `translated_main_fair` were not used** (0 synthetic-ask rows; no ROI claim). No SQLite database was opened.
- **F3 global coverage audit (read-only):** quote_time_log has 600 files, 3,432,646 pregame rows, 77,338 unique legs, 28 ET dates (2026-12-03..2026-12-30; filtered to game dates ≤ 2026-12-26 for this study). `results.jsonl` has 34,399 rows and 33,913 finalized Dec-2026 results over 26 settled dates. Coverage gate (15+ ET dates, 23k+ legs, 23k+ results) = **True**.
- **F3 rebuild check vs prior shared panel (`fbq794_work/agent37_inputs/f3_nba_quotes.parquet`):** through 2026-12-25 the rebuilt ticker set is identical (7,181 / 7,181, 100% overlap). Adding 2026-12-26 gives 7,681 settled quote rows.
- **F3 paired panel:** 7,173 valid non-DNP quote rows with box match; 100% match between Kalshi settlement and box-score over outcome (pts and tpm). Main paired player-games: 1,276 over 18 ET dates and 117 games (2,552 point/threes tickers). Historical main pairs: 17,045 over 462 dates and 1,256 games.

## 3. Leakage and validity checks

- **Pregame-only selection:** historical lines/odds are pregame consensus; F3 uses `minutes_to_tip` 5..240, real Kalshi bids/asks with spread ≤ 0.05 and asks in `[0.05, 0.95]`, and main line chosen from pregame `mid_yes` only. No post-game information is used to select the main line or market marginal.
- **Chronological folds:** F1 train 2023-24 → test 2024-25; F2 train 2023-24 + 2024-25 → test 2025-26; F3 train all history (2023-24..2025-26) → test Dec-2026. Game-ID overlap = **0** in F1, F2 and F3; every test game is absent from its training fold.
  - F1: 5,403 train / 6,013 test rows; train dates 2023-11-01..2024-04-14; test 2024-10-22..2025-04-13.
  - F2: 11,416 train / 5,629 test rows; train dates 2023-11-01..2025-04-13; test 2025-10-21..2026-04-12.
  - F3: 17,045 train / 1,276 test rows; test 2026-12-03..2026-12-26 (18 ET dates).
- **Date limit:** all historical rows ≤ 2026-04-12 and all F3 rows ≤ 2026-12-26 (maximum date in the study = 2026-12-26).
- **Outcome integrity:** F3 Kalshi result equals box-score over outcome in 100% of paired rows for both points and threes; box date equals ET slate date in 100% of paired rows.
- **No target leakage in calibration models:** the log-odds dependence shift `c` is fitted on the training fold only, then applied out of sample. No hyperparameter or variable is selected on test outcomes.

## 4. Near-miss lines, inverse side, and adjacent rungs

### 4.1 Near-miss outcome subsets (main lines; diagnostics only)

`near_miss_any`: either leg's actual is 0.5 away from its line (post-game label). `near_miss_missed_over`: at least one leg's actual is 0.5 below its line (so joint `OO` is identically 0); test the inverse side `UU`. `near_miss_missed_under`: at least one leg's actual is 0.5 above its line; test `OO`.

| Fold | Subset / Cell | n | Joint hit | Marginal product | Lift | p (dir) | p (two) | BH q (dir) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | near_miss_any OO | 3,690 | 0.2450 | 0.1785 | 1.372 | 0.0005 | 0.0010 | 0.0006 |
| F1 | near_miss_any UU | 3,690 | 0.3995 | 0.3330 | 1.200 | 0.0005 | 0.0010 | 0.0006 |
| F1 | near_miss_any OU | 3,690 | 0.1919 | 0.2583 | 0.743 | 0.0005 | 0.0010 | 0.0006 |
| F1 | near_miss_any UO | 3,690 | 0.1637 | 0.2301 | 0.711 | 0.0005 | 0.0010 | 0.0006 |
| F1 | near_miss_missed_over UU | 2,342 | 0.6294 | 0.6535 | 0.963 | 1.0000 | 0.0010 | 1.0000 |
| F1 | near_miss_missed_under OO | 1,659 | 0.5449 | 0.5850 | 0.932 | 1.0000 | 0.0010 | 1.0000 |
| F2 | near_miss_any OO | 3,376 | 0.2645 | 0.1890 | 1.400 | 0.0005 | 0.0010 | 0.0006 |
| F2 | near_miss_any UU | 3,376 | 0.3948 | 0.3193 | 1.237 | 0.0005 | 0.0010 | 0.0006 |
| F2 | near_miss_any OU | 3,376 | 0.1813 | 0.2568 | 0.706 | 0.0005 | 0.0010 | 0.0006 |
| F2 | near_miss_any UO | 3,376 | 0.1594 | 0.2349 | 0.678 | 0.0005 | 0.0010 | 0.0006 |
| F2 | near_miss_missed_over UU | 2,068 | 0.6446 | 0.6667 | 0.967 | 1.0000 | 0.0010 | 1.0000 |
| F2 | near_miss_missed_under OO | 1,574 | 0.5673 | 0.6043 | 0.939 | 1.0000 | 0.0010 | 1.0000 |
| F3 | near_miss_any OO | 657 | 0.2070 | 0.1888 | 1.096 | 0.0195 | 0.0390 | 0.0243 |
| F3 | near_miss_any UU | 657 | 0.3379 | 0.3197 | 1.057 | 0.0295 | 0.0590 | 0.0354 |
| F3 | near_miss_any OU | 657 | 0.2268 | 0.2450 | 0.926 | 0.0325 | 0.0650 | 0.0376 |
| F3 | near_miss_any UO | 657 | 0.2283 | 0.2465 | 0.926 | 0.0285 | 0.0570 | 0.0348 |
| F3 | near_miss_missed_over UU | 383 | 0.5796 | 0.6050 | 0.958 | 1.0000 | 0.0010 | 1.0000 |
| F3 | near_miss_missed_under OO | 301 | 0.4518 | 0.4954 | 0.912 | 1.0000 | 0.0010 | 1.0000 |

- Near-miss `OO`/`UU` stay above product and mixed cells stay below, in the same direction as the full main-line panel. The lift is smaller in F3 (1.10 OO) than in F1/F2 (1.37-1.40), matching the full-panel shrink.
- **Inverse side:** when at least one leg missed over by 0.5, joint `UU` is slightly below product (lift 0.958-0.967); when at least one leg missed under by 0.5, joint `OO` is also slightly below product (lift 0.912-0.939). Both are significant two-sided (BH q = 0.0011), not in the positive-dependence direction. They are not an exploitable inverse signal: both subsets use post-game outcomes (not pregame-observable), and both effects are small and negative.
- **Adjacent rungs (shifted lines):** every adjacent-lower/upper `OO`/`UU` cell is above product (lifts 1.35-1.83 F1; 1.26-1.98 F2; 1.07-3.15 F3). Historical adjacent coverage is sparse (lower 246/161; upper 279/1,185), and F3 shifted rungs can sit near ladder tails (lower 422; upper 917). Treat as supporting diagnostics, not a pricing rule.

## 5. Calibration and dependence model

Single-leg market marginals are well calibrated. The failure is in the joint.

| Fold | Marginal | n | Observed over | Mean pred | Brier | Log loss | ECE | Slope |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | points | 6,013 | 0.4815 | 0.4989 | 0.2490 | 0.6911 | 0.0174 | 1.679 |
| F1 | threes | 6,013 | 0.4570 | 0.4783 | 0.2374 | 0.6670 | 0.0213 | 1.157 |
| F2 | points | 5,629 | 0.4857 | 0.4987 | 0.2492 | 0.6915 | 0.0130 | 1.543 |
| F2 | threes | 5,629 | 0.4601 | 0.4835 | 0.2407 | 0.6742 | 0.0234 | 1.009 |
| F3 | points | 1,276 | 0.4483 | 0.4589 | 0.1860 | 0.5559 | 0.0239 | 1.034 |
| F3 | threes | 1,276 | 0.4161 | 0.4164 | 0.1797 | 0.5422 | 0.0394 | 1.104 |

Joint calibration uses the market-implied product `p_ind = p_pts_side × p_tpm_side` as the independence baseline, and a train-fitted constant log-odds lift `p_dep = sigmoid(logit(p_ind) + c)` as the dependence model:

| Fold | Cell | n | Observed joint | Mean p_ind | Mean p_dep | Brier ind | Brier dep | ΔBrier (ind−dep) | ΔLogLoss | ECE ind | ECE dep | Calib intercept ind / dep | BH q (ΔBrier) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| F1 | OO | 6,013 | 0.3431 | 0.2386 | 0.3374 | 0.2324 | 0.2213 | +0.0112 | +0.0280 | 0.1048 | 0.0108 | 0.619 / 0.084 | 0.0006 |
| F1 | UU | 6,013 | 0.4046 | 0.2615 | 0.4018 | 0.2583 | 0.2377 | +0.0206 | +0.0490 | 0.1432 | 0.0154 | 0.604 / −0.010 | 0.0006 |
| F2 | OO | 5,629 | 0.3525 | 0.2411 | 0.3437 | 0.2380 | 0.2256 | +0.0123 | +0.0313 | 0.1114 | 0.0088 | 0.424 / −0.029 | 0.0006 |
| F2 | UU | 5,629 | 0.4066 | 0.2589 | 0.4002 | 0.2604 | 0.2386 | +0.0218 | +0.0522 | 0.1477 | 0.0094 | 0.569 / −0.016 | 0.0006 |
| F3 | OO | 1,276 | 0.2586 | 0.1937 | 0.2688 | 0.1643 | 0.1600 | +0.0043 | +0.0149 | 0.0660 | 0.0276 | 0.344 / −0.133 | 0.0376 |
| F3 | UU | 1,276 | 0.3942 | 0.3183 | 0.4429 | 0.2029 | 0.2016 | +0.0013 | +0.0097 | 0.0759 | 0.0713 | 0.306 / −0.265 | 0.3759 |

- Market-implied independence under-predicts joint `OO` by **10.5 pp** in F1, **11.1 pp** in F2, and **6.5 pp** in F3. Adding the training-fitted log-lift nearly removes the level bias and improves Brier/log loss in every fold; F3 `OO` ΔBrier is significant after BH (q = 0.0376).
- F3 `UU` is still under-predicted by independence (observed 0.394 vs p_ind 0.318), but the historical-fitted dependence lift is too large for F3 `UU` (mean p_dep 0.443), so the Brier gain is small and not significant (q = 0.3759).
- Mixed cells (`OU`, `UO`) improve strongly in F1/F2 but not in F3 (ΔBrier −0.0005 and −0.0029), so a symmetric constant log-lift is a rough extension there; the core result is the positive dependence in `OO`/`UU`.
- Reliability bins for joint `OO` under market-implied independence (`calibration_bins_oo_ind.csv`) show under-prediction in every populated bin above 0.10: e.g. F1 `[0.20,0.30)` predicts 0.2477 vs observed 0.3595; F2 predicts 0.2481 vs 0.3620; F3 `[0.20,0.30)` predicts 0.2351 vs 0.3305, and F3 `[0.40,0.50)` predicts 0.4741 vs 0.6579.

## 6. Multiple-testing ledger

- **66 formal variants** are recorded in `fbq_fs_20261228_2351_0049_work/multiple_testing_ledger.csv`: 54 lift tests (12 main-line cells, 12 near-miss-any cells, 6 near-miss inverse cells, 24 adjacent-rung cells) plus 12 dependence-calibration model comparisons (4 cells × 3 folds).
- Primary directional family (66 tests): **BH q ≤ 0.05: 57**, **Holm ≤ 0.05: 52**; min BH q = 0.00063, min Holm q = 0.03298.
- Two-sided descriptive family (54 lift tests): **BH q ≤ 0.05: 51**, **Holm ≤ 0.05: 0** (min two-sided BH q = 0.00108, min Holm q = 0.05397). The six `near_miss_missed_over` / `near_miss_missed_under` inverse cells are significant two-sided (q = 0.0011) but in the "less than independent" direction.
- Every tested variant (including non-significant and near-miss/adjacent variants) is in the ledger. Marginal calibration and reliability-bin tables are descriptive diagnostics, not additional hypothesis tests.

## 7. Limitations and interpretation

- **Dependence, not necessarily mispricing:** points and threes are both driven by minutes, usage, shot volume and game script. Positive dependence is expected and does not imply a betting edge. The market may already price same-player correlation into combo/RFQ quotes; no such real quotes were available here.
- **No real combo quote:** no real 2-leg same-player combo prices in the local ledger, so no taker/maker ROI or EDGE claim is made. A synthetic product of single-leg prices would not be a valid combo price.
- **Header/instrument change:** historical F1/F2 uses sportsbook consensus odds and main lines marked `modal`; F3 uses Kalshi strikes, multiple rungs per player, and a main line selected by pregame mid closeness. F3 has 1,276 paired player-games over 18 ET dates.
- **Near-miss selection:** the near-miss outcome subsets use post-game actuals and are not a pregame strategy; the missed-over and missed-under inverse results are diagnostics only.
- **Adjacent rungs:** historical adjacent-rung coverage is sparse, and F3 shifted rungs can lie near the tails of the ladder; large lifts there have wide uncertainty and should not be extrapolated as a broad pricing rule.
- **Same topic as prior same-day runs:** parallel runs (`FBQ-FS-20261228-0809-0001` and `FBQ-FS-20261228-1812-0025`) tested the same question. This run rebuilds the panels fresh, matches the prior Dec-26 F3 counts (1,276 pairs / 18 dates), adds the market-implied independence baseline and both near-miss inverse subsets, and confirms the same qualitative result.

## 8. Next branch

1. Obtain a real **same-player 2-leg points+threes Kalshi combo / RFQ quote panel** (15+ ET dates) and compare the calibrated dependence model (not the independence product) against the real combo ask/mid. Gate on calibrated probability, fee-adjusted ROI, clustered CIs, and BH across variants.
2. If the market already charges a correlation haircut, test whether a richer calibrated copula/log-lift model (or a simple empirical joint table by line gap and player archetype) beats the market combo quote out of sample; only then consider a maker/taker claim, with the mandatory fill-conditional maker simulator.
3. For inverse-side work, use only pregame-observable selection rules (not post-game near-miss labels); the near-miss inverse result here is diagnostic only.

## 9. Artifacts

- Report: `research/freebuff_runs/FBQ-FS-20261228-2351-0049_same_player_points_threes_joint_overs.md`
- Prep script: `research/freebuff_runs/fbq_fs_20261228_2351_0049_prep.py`
- Compute script: `research/freebuff_runs/fbq_fs_20261228_2351_0049_compute.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261228_2351_0049_work/results.json`
- Ledger CSV: `research/freebuff_runs/fbq_fs_20261228_2351_0049_work/multiple_testing_ledger.csv`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261228_2351_0049_work/calibration_summary.csv`
- Reliability bins: `research/freebuff_runs/fbq_fs_20261228_2351_0049_work/calibration_bins_oo_ind.csv`
- Run log: `research/freebuff_runs/fbq_fs_20261228_2351_0049_work/agent37_run.log`
- No raw prediction dumps retained. Shared input parquet files were not modified. Existing reports were not overwritten.
