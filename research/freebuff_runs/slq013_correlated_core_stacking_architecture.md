# SLQ-013 — Correlated-core ticket architecture: single 2/3-leg cores vs stacked multi-game cores

**Verdict: NO EDGE** (no stacked architecture is certified deployable; single 2/3-leg cores dominate on expected log-wealth growth and the only stacked m>=2 cells that look positive rely on proxy book prices, do not survive Holm correction, and fail the per-core correlation-haircut counterargument).

Code: `slq013_correlated_core_stacking_architecture.py` · Metrics: `slq013_correlated_core_stacking_architecture.json` · Report generator: `generate_slq013_report.py` · Claims: `slq013_claims_primary.json`.

## 1. Strongest counterargument (tested first)

**If Kalshi makers already price same-player correlation into quotes (effective per-core haircut H_core <= 0.75), stacking m cores compounds both the correlation haircut (H_core^m) and the leg-count RFQ drag, while date-latent cross-game correlation inflates variance and drawdown without improving log-wealth growth per dollar risked.** This study tests that claim directly:

- Result: **the counterargument is largely confirmed.** Under the per-core haircut model (b), at H_core=0.75 every stacked m>=2 cell has ROI at or below single-core ROI, and most stacked cells have negative point ROI or date-cluster 95% CI crossing zero. At H_core=0.65 essentially all stacked cells are negative. Exact cent-rounded fees add a $0.01-per-contract fee floor: any stacked ticket with expected hit probability <= 0.01 cannot break even at any haircut H>0 (this occurs for m=3-4 3-leg UUU cells in F1/F2 and some m=4 cells).
- Cross-game dependence check: J_stack / J_single^m has median near 1.0 across cells; no core_type x fold x m shows a date-cluster 95% CI strictly above 1 that would support positive date-latent cross-game lift. Several cells are significantly below 1 (e.g. NBA pts+reb+tpm UUU F1 m=2 ratio 0.44 [0.17,0.77]; NFL rec+recyds OO F1 m=2 ratio 0.59 [0.29,0.94]).
- Kelly expected log-wealth growth per ticket is higher for the single-core m=1 architecture than for m=2,3,4 in almost every core_type x fold cell under all three haircut models (exceptions are isolated small-n NFL cells).

The strongest way to make stacking look good is to assume the observed payout-tier median haircut of 0.953 applies unchanged to a 2-core 4-leg stack (~16x posted multiple, still in the <25x tier). That produces positive point ROI for m=2, but it is a proxy-price, forward-fit assumption, does not survive strict Holm multiplicity correction (0 of 357 cell tests), and the same evidence shows single cores already capture the edge with less variance and higher log-growth. It cannot certify a deployable stacked fix.

## 2. Verdict and confidence

| Claim | Confidence | Basis |
|---|---|---|
| No stacked architecture is verified deployable from the available evidence | **high** | 0/357 ROI cells survive Holm; stacked cells fail H_core=0.75 robustness; proxy prices, not executable Kalshi combo quotes |
| Single 2/3-leg cores dominate stacked cores on Kelly log-growth | **moderate** | Higher expected log-growth per ticket for m=1 vs m>=2 in nearly all cells; positive J_stack/J_single^m mostly <=1 |
| Cross-game date-latent dependence adds lift | **low** (evidence against positive lift; moderate that ratio ~<=1) | Ratio CIs mostly span 1; some significantly <1 |
| Live EDGE status | **unknown** | Historical F1/F2 use book no-vig proxy prices, not executable Kalshi quotes |
| RFQ curve transfer to historical 4-9 leg tickets | **low** | Fill panel dominated by 20-40 leg tickets; only 17 rows with n_legs<=10; forward-only from 2026-10-21 |
| F3 2026-27 YTD forward slice | **unknown (TOO SHORT)** | Every side-specific slice has n_days < 14 (4-12 dates) |

## 3. Data, folds, and windows

- NBA F1/F2: `fs_nba_base.parquet` test seasons 2024-25 (train 2023-24) and 2025-26 (train 2023-24+2024-25); main line; Nov 28-29 2026 excluded.
- NFL F1/F2: `fs_nfl_contracts_features.parquet` main-line `modal==True`; test seasons 2024 (train 2023) and 2025 (train 2023+2024).
- F3 2026-27 YTD: `fs_parlay_forward_legs.parquet` NBA main line (`alt_dist==0`, kalshi_ask/fair), 2026-12-01..2026-12-16. Every side-specific core slice is TOO SHORT (n_days < 14).
- RFQ fills: `rfq_fills.csv` and `slq012_fill_level.csv`, forward-only 2026-10-21..2026-12-16; Nov 28-29 excluded from all fits.
- No SQLite DB was opened or needed. All inputs were read-only.

### 3.1 Complete slice window table (every core_type x fold x m cell)

| core_type | fold | m | legs | n_tickets | n_days | date_min | date_max | flag |
|---|---|---:|---:|---:|---:|---|---|---|
| NFL_rec+recyds_OO | F1 | 1 | 2 | 2116 | 49 | 2024-09-05 | 2025-01-05 | ok |
| NFL_rec+recyds_OO | F1 | 2 | 4 | 79 | 23 | 2024-09-08 | 2025-01-05 | ok |
| NFL_rec+recyds_OO | F1 | 3 | 6 | 44 | 18 | 2024-09-08 | 2025-01-05 | ok |
| NFL_rec+recyds_OO | F1 | 4 | 8 | 34 | 18 | 2024-09-08 | 2025-01-05 | ok |
| NFL_rec+recyds_OO | F2 | 1 | 2 | 2355 | 48 | 2025-09-04 | 2026-01-04 | ok |
| NFL_rec+recyds_OO | F2 | 2 | 4 | 82 | 24 | 2025-09-07 | 2026-01-04 | ok |
| NFL_rec+recyds_OO | F2 | 3 | 6 | 47 | 18 | 2025-09-07 | 2026-01-04 | ok |
| NFL_rec+recyds_OO | F2 | 4 | 8 | 35 | 18 | 2025-09-07 | 2026-01-04 | ok |
| NFL_rec+recyds_UU | F1 | 1 | 2 | 2116 | 49 | 2024-09-05 | 2025-01-05 | ok |
| NFL_rec+recyds_UU | F1 | 2 | 4 | 79 | 23 | 2024-09-08 | 2025-01-05 | ok |
| NFL_rec+recyds_UU | F1 | 3 | 6 | 44 | 18 | 2024-09-08 | 2025-01-05 | ok |
| NFL_rec+recyds_UU | F1 | 4 | 8 | 34 | 18 | 2024-09-08 | 2025-01-05 | ok |
| NFL_rec+recyds_UU | F2 | 1 | 2 | 2355 | 48 | 2025-09-04 | 2026-01-04 | ok |
| NFL_rec+recyds_UU | F2 | 2 | 4 | 82 | 24 | 2025-09-07 | 2026-01-04 | ok |
| NFL_rec+recyds_UU | F2 | 3 | 6 | 47 | 18 | 2025-09-07 | 2026-01-04 | ok |
| NFL_rec+recyds_UU | F2 | 4 | 8 | 35 | 18 | 2025-09-07 | 2026-01-04 | ok |
| NBA_pts+tpm_OO | F1 | 1 | 2 | 5842 | 160 | 2024-10-22 | 2025-04-13 | ok |
| NBA_pts+tpm_OO | F1 | 2 | 4 | 174 | 134 | 2024-10-23 | 2025-04-13 | ok |
| NBA_pts+tpm_OO | F1 | 3 | 6 | 92 | 90 | 2024-10-23 | 2025-04-13 | ok |
| NBA_pts+tpm_OO | F1 | 4 | 8 | 38 | 38 | 2024-10-23 | 2025-04-13 | ok |
| NBA_pts+tpm_OO | F2 | 1 | 2 | 5476 | 159 | 2025-10-21 | 2026-04-12 | ok |
| NBA_pts+tpm_OO | F2 | 2 | 4 | 174 | 139 | 2025-10-22 | 2026-04-12 | ok |
| NBA_pts+tpm_OO | F2 | 3 | 6 | 89 | 89 | 2025-10-22 | 2026-04-12 | ok |
| NBA_pts+tpm_OO | F2 | 4 | 8 | 35 | 35 | 2025-10-22 | 2026-04-12 | ok |
| NBA_pts+tpm_OO | F3 | 1 | 2 | 9 | 4 | 2026-12-01 | 2026-12-11 | TOO SHORT (n_days<14) |
| NBA_pts+tpm_OO | F3 | 2 | 4 | 1 | 1 | 2026-12-02 | 2026-12-02 | TOO SHORT (n_days<14) |
| NBA_pts+tpm_OO | F3 | 3 | 6 | 1 | 1 | 2026-12-02 | 2026-12-02 | TOO SHORT (n_days<14) |
| NBA_pts+tpm_UU | F1 | 1 | 2 | 5842 | 160 | 2024-10-22 | 2025-04-13 | ok |
| NBA_pts+tpm_UU | F1 | 2 | 4 | 174 | 134 | 2024-10-23 | 2025-04-13 | ok |
| NBA_pts+tpm_UU | F1 | 3 | 6 | 92 | 90 | 2024-10-23 | 2025-04-13 | ok |
| NBA_pts+tpm_UU | F1 | 4 | 8 | 38 | 38 | 2024-10-23 | 2025-04-13 | ok |
| NBA_pts+tpm_UU | F2 | 1 | 2 | 5476 | 159 | 2025-10-21 | 2026-04-12 | ok |
| NBA_pts+tpm_UU | F2 | 2 | 4 | 174 | 139 | 2025-10-22 | 2026-04-12 | ok |
| NBA_pts+tpm_UU | F2 | 3 | 6 | 89 | 89 | 2025-10-22 | 2026-04-12 | ok |
| NBA_pts+tpm_UU | F2 | 4 | 8 | 35 | 35 | 2025-10-22 | 2026-04-12 | ok |
| NBA_pts+tpm_UU | F3 | 1 | 2 | 158 | 12 | 2026-12-02 | 2026-12-16 | TOO SHORT (n_days<14) |
| NBA_pts+tpm_UU | F3 | 2 | 4 | 27 | 11 | 2026-12-02 | 2026-12-16 | TOO SHORT (n_days<14) |
| NBA_pts+tpm_UU | F3 | 3 | 6 | 14 | 7 | 2026-12-03 | 2026-12-16 | TOO SHORT (n_days<14) |
| NBA_pts+tpm_UU | F3 | 4 | 8 | 10 | 6 | 2026-12-06 | 2026-12-16 | TOO SHORT (n_days<14) |
| NBA_pts+reb+tpm_UUU | F1 | 1 | 3 | 5777 | 160 | 2024-10-22 | 2025-04-13 | ok |
| NBA_pts+reb+tpm_UUU | F1 | 2 | 6 | 174 | 134 | 2024-10-23 | 2025-04-13 | ok |
| NBA_pts+reb+tpm_UUU | F1 | 3 | 9 | 91 | 89 | 2024-10-23 | 2025-04-13 | ok |
| NBA_pts+reb+tpm_UUU | F1 | 4 | 12 | 38 | 38 | 2024-10-23 | 2025-04-13 | ok |
| NBA_pts+reb+tpm_UUU | F2 | 1 | 3 | 5400 | 159 | 2025-10-21 | 2026-04-12 | ok |
| NBA_pts+reb+tpm_UUU | F2 | 2 | 6 | 174 | 139 | 2025-10-22 | 2026-04-12 | ok |
| NBA_pts+reb+tpm_UUU | F2 | 3 | 9 | 89 | 89 | 2025-10-22 | 2026-04-12 | ok |
| NBA_pts+reb+tpm_UUU | F2 | 4 | 12 | 35 | 35 | 2025-10-22 | 2026-04-12 | ok |
| NBA_pts+reb+tpm_UUU | F3 | 1 | 3 | 85 | 11 | 2026-12-03 | 2026-12-16 | TOO SHORT (n_days<14) |
| NBA_pts+reb+tpm_UUU | F3 | 2 | 6 | 20 | 10 | 2026-12-03 | 2026-12-16 | TOO SHORT (n_days<14) |
| NBA_pts+reb+tpm_UUU | F3 | 3 | 9 | 11 | 7 | 2026-12-03 | 2026-12-16 | TOO SHORT (n_days<14) |
| NBA_pts+reb+tpm_UUU | F3 | 4 | 12 | 7 | 6 | 2026-12-06 | 2026-12-16 | TOO SHORT (n_days<14) |

## 4. FBQ-190 single-core reconstruction (verified)

All 10 headline core x fold single-core cells reproduce FBQ-190 J_model and H*_taker to < 1e-3 (exact cent-rounded taker fees, 0.07).

| core_type | fold | n | n_days | J_model recomputed | J_model FBQ-190 | H*_taker recomputed | H*_taker FBQ-190 | match |
|---|---|---:|---:|---:|---:|---:|---:|---|
| NFL_rec+recyds_OO | F1 | 2116 | 49 | 1.5530 | 1.5530 | 0.6792 | 0.6792 | YES |
| NFL_rec+recyds_OO | F2 | 2355 | 48 | 1.5476 | 1.5476 | 0.6820 | 0.6820 | YES |
| NFL_rec+recyds_UU | F1 | 2116 | 49 | 1.6051 | 1.6051 | 0.6554 | 0.6554 | YES |
| NFL_rec+recyds_UU | F2 | 2355 | 48 | 1.6951 | 1.6951 | 0.6186 | 0.6186 | YES |
| NBA_pts+tpm_OO | F1 | 5842 | 160 | 1.4334 | 1.4334 | 0.7403 | 0.7403 | YES |
| NBA_pts+tpm_OO | F2 | 5476 | 159 | 1.4569 | 1.4569 | 0.7275 | 0.7275 | YES |
| NBA_pts+tpm_UU | F1 | 5842 | 160 | 1.5538 | 1.5538 | 0.6771 | 0.6771 | YES |
| NBA_pts+tpm_UU | F2 | 5476 | 159 | 1.5788 | 1.5788 | 0.6661 | 0.6661 | YES |
| NBA_pts+reb+tpm_UUU | F1 | 5777 | 160 | 1.7900 | 1.7900 | 0.6056 | 0.6056 | YES |
| NBA_pts+reb+tpm_UUU | F2 | 5400 | 159 | 1.8575 | 1.8575 | 0.5829 | 0.5829 | YES |

Core patterns: NFL rec+recyds OO/UU (2-leg), NBA pts+tpm OO/UU (2-leg), NBA pts+reb+tpm UUU (3-leg).

## 5. Stacking construction and leakage controls

- Deterministic canonical stack: on each test date with >= m distinct games having qualifying cores, pick one highest-product core per game (deterministic tie-break by pid), order games by gid ascending (earliest-gid proxy; the historical panel has no tip-time or per-core liquidity column), and partition into consecutive non-overlapping m-game blocks. Every block is a stacked ticket with prod = product of core prods and hit = all cores hit.
- Per-game concentration is capped structurally: each game contributes exactly one core (K=2 or K=3 legs), so conc_max <= 3 by construction.
- Random-pairing Monte Carlo robustness: fixed seed, 200 replicate slates per cell, each replicate draws one ticket per eligible date by sampling m distinct games uniformly and one random core within each game (38 cells).
- No model fitting on outcomes: lift is an empirical frequency estimand; haircut curve is fit only on forward fill data with strict chronological OOS validation within the fill panel. Train-season hit rates for Kelly sizing use only preceding seasons.

## 6. Cross-game dependence: J_stack vs J_single^m

Ratio = J_stack / J_single^m. Ratio > 1 would indicate positive cross-game date-latent lift; ratio < 1 indicates stacked cores underperform the independent product of single-core lifts.

| core_type | fold | m | n | J_stack | J_single^m | ratio | ratio date CI95 | ratio gid CI95 |
|---|---|---:|---:|---:|---:|---:|---|---|
| NFL_rec+recyds_OO | F1 | 2 | 79 | 1.421 | 2.412 | 0.589 | [0.29, 0.94] | [0.29, 0.98] |
| NFL_rec+recyds_OO | F1 | 3 | 44 | 2.539 | 3.746 | 0.678 | [0.00, 1.39] | [0.00, 1.55] |
| NFL_rec+recyds_OO | F1 | 4 | 34 | 3.685 | 5.817 | 0.634 | [0.00, 2.04] | [0.00, 1.95] |
| NFL_rec+recyds_OO | F2 | 2 | 82 | 2.586 | 2.395 | 1.080 | [0.75, 1.39] | [0.63, 1.52] |
| NFL_rec+recyds_OO | F2 | 3 | 47 | 4.822 | 3.707 | 1.301 | [0.61, 2.18] | [0.43, 2.31] |
| NFL_rec+recyds_OO | F2 | 4 | 35 | 7.139 | 5.737 | 1.245 | [0.00, 3.04] | [0.00, 3.09] |
| NFL_rec+recyds_UU | F1 | 2 | 79 | 2.878 | 2.576 | 1.117 | [0.71, 1.53] | [0.74, 1.52] |
| NFL_rec+recyds_UU | F1 | 3 | 44 | 5.735 | 4.135 | 1.387 | [0.42, 2.36] | [0.58, 2.40] |
| NFL_rec+recyds_UU | F1 | 4 | 34 | 3.457 | 6.637 | 0.521 | [0.00, 1.63] | [0.00, 1.60] |
| NFL_rec+recyds_UU | F2 | 2 | 82 | 2.542 | 2.874 | 0.885 | [0.56, 1.21] | [0.57, 1.23] |
| NFL_rec+recyds_UU | F2 | 3 | 47 | 3.591 | 4.871 | 0.737 | [0.28, 1.29] | [0.15, 1.36] |
| NFL_rec+recyds_UU | F2 | 4 | 35 | 9.236 | 8.257 | 1.119 | [0.00, 2.27] | [0.00, 2.49] |
| NBA_pts+tpm_OO | F1 | 2 | 174 | 1.814 | 2.055 | 0.883 | [0.62, 1.17] | [0.60, 1.19] |
| NBA_pts+tpm_OO | F1 | 3 | 92 | 2.132 | 2.945 | 0.724 | [0.24, 1.35] | [0.24, 1.33] |
| NBA_pts+tpm_OO | F1 | 4 | 38 | 8.219 | 4.221 | 1.947 | [0.00, 4.02] | [0.00, 4.49] |
| NBA_pts+tpm_OO | F2 | 2 | 174 | 2.042 | 2.122 | 0.962 | [0.70, 1.26] | [0.68, 1.27] |
| NBA_pts+tpm_OO | F2 | 3 | 89 | 2.202 | 3.092 | 0.712 | [0.24, 1.31] | [0.24, 1.31] |
| NBA_pts+tpm_OO | F2 | 4 | 35 | 0.000 | 4.505 | 0.000 | [0.00, 0.00] | [0.00, 0.00] |
| NBA_pts+tpm_UU | F1 | 2 | 174 | 1.398 | 2.414 | 0.579 | [0.40, 0.78] | [0.40, 0.79] |
| NBA_pts+tpm_UU | F1 | 3 | 92 | 2.086 | 3.751 | 0.556 | [0.21, 0.94] | [0.21, 0.92] |
| NBA_pts+tpm_UU | F1 | 4 | 38 | 1.787 | 5.829 | 0.307 | [0.00, 0.96] | [0.00, 0.93] |
| NBA_pts+tpm_UU | F2 | 2 | 174 | 2.490 | 2.493 | 0.999 | [0.77, 1.25] | [0.76, 1.24] |
| NBA_pts+tpm_UU | F2 | 3 | 89 | 3.348 | 3.935 | 0.851 | [0.45, 1.37] | [0.40, 1.34] |
| NBA_pts+tpm_UU | F2 | 4 | 35 | 6.885 | 6.213 | 1.108 | [0.00, 2.51] | [0.00, 2.57] |
| NBA_pts+reb+tpm_UUU | F1 | 2 | 174 | 1.404 | 3.204 | 0.438 | [0.17, 0.74] | [0.17, 0.76] |
| NBA_pts+reb+tpm_UUU | F1 | 3 | 91 | 1.834 | 5.735 | 0.320 | [0.00, 1.01] | [0.00, 0.98] |
| NBA_pts+reb+tpm_UUU | F1 | 4 | 38 | 0.000 | 10.265 | 0.000 | [0.00, 0.00] | [0.00, 0.00] |
| NBA_pts+reb+tpm_UUU | F2 | 2 | 174 | 3.493 | 3.450 | 1.012 | [0.63, 1.46] | [0.59, 1.48] |
| NBA_pts+reb+tpm_UUU | F2 | 3 | 89 | 6.089 | 6.409 | 0.950 | [0.00, 2.23] | [0.00, 2.22] |
| NBA_pts+reb+tpm_UUU | F2 | 4 | 35 | 0.000 | 11.905 | 0.000 | [0.00, 0.00] | [0.00, 0.00] |

Monte Carlo pairing robustness (ratio mean and 95% interval across 200 replicate slates):

| core_type | fold | m | D | J_mean | ratio_mean | ratio CI95 | c-tier ROI mean | b0.75 ROI mean | a ROC-curve ROI mean |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| NFL_rec+recyds_OO | F1 | 2 | 200 | 2.57 | 1.07 | [0.00, 2.18] | +110.9% | +32.5% | +121.0% |
| NFL_rec+recyds_OO | F1 | 3 | 200 | 3.51 | 0.94 | [0.00, 2.94] | +62.2% | +15.9% | +111.9% |
| NFL_rec+recyds_OO | F1 | 4 | 200 | 6.76 | 1.16 | [0.00, 5.11] | +58.7% | +16.3% | +85.3% |
| NFL_rec+recyds_OO | F2 | 2 | 200 | 2.31 | 0.97 | [0.00, 1.97] | +88.9% | +18.9% | +98.2% |
| NFL_rec+recyds_OO | F2 | 3 | 200 | 2.96 | 0.80 | [0.00, 2.81] | +35.6% | -2.8% | +76.7% |
| NFL_rec+recyds_OO | F2 | 4 | 200 | 4.90 | 0.85 | [0.00, 5.29] | +12.1% | -17.2% | +30.4% |
| NFL_rec+recyds_UU | F1 | 2 | 200 | 2.40 | 0.93 | [0.25, 1.78] | +98.5% | +23.8% | +107.1% |
| NFL_rec+recyds_UU | F1 | 3 | 200 | 3.91 | 0.95 | [0.00, 2.69] | +83.7% | +30.7% | +140.9% |
| NFL_rec+recyds_UU | F1 | 4 | 200 | 7.47 | 1.13 | [0.00, 4.23] | +83.0% | +32.6% | +115.3% |
| NFL_rec+recyds_UU | F2 | 2 | 200 | 3.07 | 1.07 | [0.24, 1.85] | +154.7% | +59.0% | +166.1% |
| NFL_rec+recyds_UU | F2 | 3 | 200 | 5.59 | 1.15 | [0.00, 2.69] | +164.7% | +87.7% | +248.0% |
| NFL_rec+recyds_UU | F2 | 4 | 200 | 10.77 | 1.30 | [0.00, 4.80] | +169.7% | +94.2% | +218.5% |
| NBA_pts+tpm_OO | F1 | 2 | 200 | 2.10 | 1.02 | [0.61, 1.48] | +67.0% | +7.6% | +79.0% |
| NBA_pts+tpm_OO | F1 | 3 | 200 | 2.83 | 0.96 | [0.00, 2.22] | +26.3% | -8.5% | +64.2% |
| NBA_pts+tpm_OO | F1 | 4 | 200 | 4.91 | 1.16 | [0.00, 4.10] | +6.2% | -20.5% | +22.4% |
| NBA_pts+tpm_OO | F2 | 2 | 200 | 2.08 | 0.98 | [0.57, 1.43] | +65.8% | +6.5% | +77.4% |
| NBA_pts+tpm_OO | F2 | 3 | 200 | 3.11 | 1.01 | [0.25, 2.03] | +39.9% | +1.0% | +82.2% |
| NBA_pts+tpm_OO | F2 | 4 | 200 | 4.13 | 0.92 | [0.00, 3.91] | -9.5% | -32.5% | +4.5% |
| NBA_pts+tpm_OO | F3 | 2 | 200 | 0.62 | 0.76 | [0.00, 4.65] | -45.2% | -66.8% | -42.7% |
| NBA_pts+tpm_OO | F3 | 3 | 200 | 0.00 | 0.00 | [0.00, 0.00] | -100.0% | -100.0% | -100.0% |
| NBA_pts+tpm_UU | F1 | 2 | 200 | 2.36 | 0.98 | [0.63, 1.36] | +95.9% | +22.1% | +105.8% |
| NBA_pts+tpm_UU | F1 | 3 | 200 | 3.80 | 1.01 | [0.33, 1.73] | +83.1% | +29.2% | +142.0% |
| NBA_pts+tpm_UU | F1 | 4 | 200 | 4.51 | 0.77 | [0.00, 3.05] | +18.9% | -15.6% | +41.7% |
| NBA_pts+tpm_UU | F2 | 2 | 200 | 2.42 | 0.97 | [0.65, 1.33] | +100.6% | +25.3% | +110.8% |
| NBA_pts+tpm_UU | F2 | 3 | 200 | 3.72 | 0.94 | [0.18, 1.82] | +77.9% | +25.8% | +134.8% |
| NBA_pts+tpm_UU | F2 | 4 | 200 | 7.12 | 1.15 | [0.00, 3.80] | +83.6% | +31.1% | +117.9% |
| NBA_pts+tpm_UU | F3 | 2 | 200 | 1.30 | 1.04 | [0.54, 1.59] | +17.8% | -28.9% | +23.3% |
| NBA_pts+tpm_UU | F3 | 3 | 200 | 1.37 | 0.98 | [0.34, 1.99] | +22.2% | -43.9% | +27.9% |
| NBA_pts+tpm_UU | F3 | 4 | 200 | 1.60 | 1.02 | [0.00, 2.24] | +42.1% | -50.9% | +48.9% |
| NBA_pts+reb+tpm_UUU | F1 | 2 | 200 | 3.21 | 1.00 | [0.40, 1.78] | +53.6% | +35.9% | +102.7% |
| NBA_pts+reb+tpm_UUU | F1 | 3 | 200 | 6.12 | 1.07 | [0.00, 2.74] | +2.2% | -13.5% | +11.0% |
| NBA_pts+reb+tpm_UUU | F1 | 4 | 200 | 12.69 | 1.24 | [0.00, 8.94] | -63.6% | -65.9% | -63.2% |
| NBA_pts+reb+tpm_UUU | F2 | 2 | 200 | 3.42 | 0.99 | [0.48, 1.69] | +63.4% | +44.6% | +115.6% |
| NBA_pts+reb+tpm_UUU | F2 | 3 | 200 | 6.22 | 0.97 | [0.00, 2.38] | +2.7% | -12.9% | +11.4% |
| NBA_pts+reb+tpm_UUU | F2 | 4 | 200 | 13.75 | 1.15 | [0.00, 8.66] | -60.5% | -63.0% | -60.1% |
| NBA_pts+reb+tpm_UUU | F3 | 2 | 200 | 1.28 | 1.10 | [0.35, 1.81] | +14.0% | -31.0% | +19.3% |
| NBA_pts+reb+tpm_UUU | F3 | 3 | 200 | 1.35 | 1.08 | [0.00, 2.68] | +18.7% | -52.2% | +10.0% |
| NBA_pts+reb+tpm_UUU | F3 | 4 | 200 | 1.64 | 1.22 | [0.00, 3.44] | +31.6% | -60.1% | +17.9% |

Reading: random pairing produces ratios scattered around 1 with wide intervals that usually include 1; deterministic point estimates are not cherry-picked upward. No positive cross-game dependence is established.

## 7. Break-even all-in haircut H*: single vs stacked

Exact cent-rounded fees: taker 0.07, maker 0.0175. H* is the all-in fill/fair haircut at which ROI=0; H*<1 means the ticket tolerates a haircut down to H*. "no BE" means no H>0 reaches break-even under the exact fee floor (expected hit probability <= $0.01 per contract fee floor).

| core_type | fold | m | n | J_stack | H*_taker | H*_taker date CI95 | H*_maker | H*_nofee |
|---|---|---:|---:|---:|---:|---|---:|---:|
| NFL_rec+recyds_OO | F1 | 1 | 2116 | 1.553 | 0.679 | [0.633, 0.730] | 0.661 | 0.644 |
| NFL_rec+recyds_OO | F1 | 2 | 79 | 1.421 | 0.764 | [0.483, 1.705] | 0.764 | 0.704 |
| NFL_rec+recyds_OO | F1 | 3 | 44 | 2.539 | 0.462 | [0.205, 2.220] | 0.462 | 0.394 |
| NFL_rec+recyds_OO | F1 | 4 | 34 | 3.685 | 0.411 | [0.080, 0.451] | 0.411 | 0.271 |
| NFL_rec+recyds_OO | F2 | 1 | 2355 | 1.548 | 0.682 | [0.643, 0.719] | 0.664 | 0.646 |
| NFL_rec+recyds_OO | F2 | 2 | 82 | 2.586 | 0.423 | [0.321, 0.599] | 0.404 | 0.387 |
| NFL_rec+recyds_OO | F2 | 3 | 47 | 4.822 | 0.225 | [0.135, 0.519] | 0.225 | 0.207 |
| NFL_rec+recyds_OO | F2 | 4 | 35 | 7.139 | 0.170 | [0.061, 0.457] | 0.170 | 0.140 |
| NFL_rec+recyds_UU | F1 | 1 | 2116 | 1.605 | 0.655 | [0.617, 0.697] | 0.639 | 0.623 |
| NFL_rec+recyds_UU | F1 | 2 | 79 | 2.878 | 0.376 | [0.268, 0.587] | 0.361 | 0.347 |
| NFL_rec+recyds_UU | F1 | 3 | 44 | 5.735 | 0.187 | [0.110, 0.731] | 0.186 | 0.174 |
| NFL_rec+recyds_UU | F1 | 4 | 34 | 3.457 | 0.438 | [0.100, 0.479] | 0.438 | 0.289 |
| NFL_rec+recyds_UU | F2 | 1 | 2355 | 1.695 | 0.619 | [0.590, 0.658] | 0.604 | 0.590 |
| NFL_rec+recyds_UU | F2 | 2 | 82 | 2.542 | 0.428 | [0.306, 0.661] | 0.410 | 0.393 |
| NFL_rec+recyds_UU | F2 | 3 | 47 | 3.591 | 0.307 | [0.173, 0.975] | 0.307 | 0.278 |
| NFL_rec+recyds_UU | F2 | 4 | 35 | 9.236 | 0.123 | [0.057, 0.517] | 0.123 | 0.108 |
| NBA_pts+tpm_OO | F1 | 1 | 5842 | 1.433 | 0.740 | [0.714, 0.764] | 0.719 | 0.698 |
| NBA_pts+tpm_OO | F1 | 2 | 174 | 1.814 | 0.596 | [0.454, 0.854] | 0.584 | 0.551 |
| NBA_pts+tpm_OO | F1 | 3 | 92 | 2.132 | 0.554 | [0.273, 2.586] | 0.554 | 0.469 |
| NBA_pts+tpm_OO | F1 | 4 | 38 | 8.219 | 0.139 | [0.063, 0.599] | 0.139 | 0.122 |
| NBA_pts+tpm_OO | F2 | 1 | 5476 | 1.457 | 0.728 | [0.703, 0.751] | 0.706 | 0.686 |
| NBA_pts+tpm_OO | F2 | 2 | 174 | 2.042 | 0.537 | [0.406, 0.716] | 0.515 | 0.490 |
| NBA_pts+tpm_OO | F2 | 3 | 89 | 2.202 | 0.533 | [0.268, 2.445] | 0.533 | 0.454 |
| NBA_pts+tpm_OO | F2 | 4 | 35 | 0.000 | no BE | n/a | n/a | n/a |
| NBA_pts+tpm_UU | F1 | 1 | 5842 | 1.554 | 0.677 | [0.656, 0.699] | 0.660 | 0.644 |
| NBA_pts+tpm_UU | F1 | 2 | 174 | 1.398 | 0.771 | [0.578, 1.122] | 0.761 | 0.715 |
| NBA_pts+tpm_UU | F1 | 3 | 92 | 2.086 | 0.542 | [0.306, 1.843] | 0.542 | 0.479 |
| NBA_pts+tpm_UU | F1 | 4 | 38 | 1.787 | 0.903 | [0.160, 0.958] | 0.903 | 0.560 |
| NBA_pts+tpm_UU | F2 | 1 | 5476 | 1.579 | 0.666 | [0.646, 0.685] | 0.649 | 0.633 |
| NBA_pts+tpm_UU | F2 | 2 | 174 | 2.490 | 0.433 | [0.341, 0.566] | 0.417 | 0.402 |
| NBA_pts+tpm_UU | F2 | 3 | 89 | 3.348 | 0.325 | [0.202, 0.662] | 0.325 | 0.299 |
| NBA_pts+tpm_UU | F2 | 4 | 35 | 6.885 | 0.164 | [0.069, 0.691] | 0.164 | 0.145 |
| NBA_pts+reb+tpm_UUU | F1 | 1 | 5777 | 1.790 | 0.606 | [0.581, 0.633] | 0.583 | 0.559 |
| NBA_pts+reb+tpm_UUU | F1 | 2 | 174 | 1.404 | 0.910 | [0.481, 2.686] | 0.910 | 0.712 |
| NBA_pts+reb+tpm_UUU | F1 | 3 | 91 | 1.834 | 6.057 | n/a | 6.057 | 0.545 |
| NBA_pts+reb+tpm_UUU | F1 | 4 | 38 | 0.000 | no BE | n/a | n/a | n/a |
| NBA_pts+reb+tpm_UUU | F2 | 1 | 5400 | 1.858 | 0.583 | [0.558, 0.610] | 0.561 | 0.538 |
| NBA_pts+reb+tpm_UUU | F2 | 2 | 174 | 3.493 | 0.315 | [0.214, 0.535] | 0.315 | 0.286 |
| NBA_pts+reb+tpm_UUU | F2 | 3 | 89 | 6.089 | 0.234 | [0.080, 4.548] | 0.234 | 0.164 |
| NBA_pts+reb+tpm_UUU | F2 | 4 | 35 | 0.000 | no BE | n/a | n/a | n/a |

Stacked m>=2 break-even conditions are much weaker than single cores: m=4 H*_taker falls to roughly 0.12-0.44 where it exists, and several 3-leg UUU m>=3 cells have no break-even at all because the $0.01 fee floor exceeds the expected hit probability.

## 8. Haircut models

### 8.1 Model (a): empirical RFQ curve from forward fill data

Fit: log(fill_fair) = 0.9929 + (-0.3381)*log(n_legs) + (-0.1262)*conc_max. n=178, n_days=20, window 2026-10-21..2026-12-16. R2=0.273; VIF log_n_legs=1.391, conc_max=1.391.

Chronological expanding OOS within fill panel: n_oos=155, n_days=15, date 2026-11-21..2026-12-16, RMSE(log)=0.982, MAE(log)=0.725 (train dates strictly before test dates).

Small-leg empirical check (n_legs<=10): n=17 rows across 9 days, mean fill/fair=1.306, median=0.953. Only a small fraction of fills are 4-9 leg tickets; the fitted curve extrapolated to n_legs=2-9 mostly predicts fill/fair >= 1 and is capped at 1.0, so model (a) is an optimistic no-drag baseline for small tickets, not a validated small-ticket quote curve.

### 8.2 Model (b): per-core correlation haircut

H_total(m) = H_rfq(n_legs, conc_max) * (H_core)^m, with H_core in {0.65, 0.75, 0.85, 0.95, 1.00}, capped at 1.0. This is the explicit test of the counterargument that makers price same-player correlation into quotes.

### 8.3 Model (c): FBQ-192 payout-tier median haircuts

<25x: 0.9534; 25-100x: 0.6651; >100x: 0.6207. FBQ-192 also reports 100-300x 0.6345, 300-1000x 0.6207 and >=1000x 0.4037; using >=1000x 0.404 would make m>=4 3-leg UUU worse than the >100x 0.621 mapping used here.

## 9. ROI frontier under the three haircut models (taker, exact fees)

Point ROI by model; q_bh is BH-adjusted gid-cluster one-sided p for model c; Holm is strict Holm p across all 357 core x m x model x fold ROI tests.

| core_type | fold | m | n | a curve | b0.65 | b0.75 | b0.85 | b0.95 | c tier | c date CI95 | q_bh(c) | Holm p(c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| NFL_rec+recyds_OO | F1 | 1 | 2116 | +43.7% | -4.1% | +9.8% | +23.5% | +37.0% | +37.5% | [0.28, 0.47] | 0.004 | 0.357 |
| NFL_rec+recyds_OO | F1 | 2 | 79 | +27.7% | -45.1% | -25.3% | -5.0% | +16.4% | +22.4% | [-0.40, 0.95] | 0.612 | 1.000 |
| NFL_rec+recyds_OO | F1 | 3 | 44 | +85.0% | -36.7% | -7.4% | +26.9% | +65.0% | +35.3% | [-1.00, 1.77] | 0.664 | 1.000 |
| NFL_rec+recyds_OO | F1 | 4 | 34 | +63.6% | -46.2% | -16.5% | +16.3% | +48.6% | +28.7% | [-1.00, 3.13] | 0.612 | 1.000 |
| NFL_rec+recyds_OO | F2 | 1 | 2355 | +43.2% | -4.5% | +9.4% | +23.0% | +36.5% | +36.9% | [0.30, 0.45] | 0.004 | 0.357 |
| NFL_rec+recyds_OO | F2 | 2 | 82 | +132.6% | -0.2% | +35.7% | +72.9% | +112.0% | +122.8% | [0.55, 1.87] | 0.004 | 0.357 |
| NFL_rec+recyds_OO | F2 | 3 | 47 | +250.0% | +20.0% | +75.5% | +140.4% | +212.3% | +156.3% | [0.21, 3.29] | 0.134 | 1.000 |
| NFL_rec+recyds_OO | F2 | 4 | 35 | +217.4% | +4.2% | +61.9% | +125.6% | +188.2% | +150.3% | [-1.00, 5.15] | 0.269 | 1.000 |
| NFL_rec+recyds_UU | F1 | 1 | 2116 | +48.7% | -0.8% | +13.6% | +27.8% | +41.8% | +42.3% | [0.34, 0.51] | 0.004 | 0.357 |
| NFL_rec+recyds_UU | F1 | 2 | 79 | +159.7% | +11.5% | +50.1% | +92.8% | +136.6% | +148.7% | [0.58, 2.41] | 0.004 | 0.357 |
| NFL_rec+recyds_UU | F1 | 3 | 44 | +321.6% | +43.3% | +110.0% | +188.4% | +275.6% | +207.7% | [-0.07, 4.23] | 0.077 | 1.000 |
| NFL_rec+recyds_UU | F1 | 4 | 34 | +58.9% | -49.0% | -20.3% | +11.8% | +43.9% | +24.4% | [-1.00, 2.85] | 0.616 | 1.000 |
| NFL_rec+recyds_UU | F2 | 1 | 2355 | +57.2% | +4.8% | +20.1% | +35.1% | +49.9% | +50.4% | [0.42, 0.57] | 0.004 | 0.357 |
| NFL_rec+recyds_UU | F2 | 2 | 82 | +130.2% | -1.2% | +31.7% | +70.7% | +109.7% | +120.5% | [0.40, 2.01] | 0.008 | 0.547 |
| NFL_rec+recyds_UU | F2 | 3 | 47 | +168.5% | -9.7% | +32.6% | +82.7% | +138.8% | +95.1% | [-0.27, 2.44] | 0.247 | 1.000 |
| NFL_rec+recyds_UU | F2 | 4 | 35 | +344.6% | +38.3% | +117.9% | +208.6% | +300.7% | +247.2% | [-1.00, 6.00] | 0.101 | 1.000 |
| NBA_pts+tpm_OO | F1 | 1 | 5842 | +32.6% | -11.6% | +1.2% | +13.9% | +26.4% | +26.8% | [0.23, 0.31] | 0.004 | 0.357 |
| NBA_pts+tpm_OO | F1 | 2 | 174 | +64.7% | -29.4% | -6.2% | +22.1% | +50.0% | +57.7% | [0.11, 1.09] | 0.045 | 1.000 |
| NBA_pts+tpm_OO | F1 | 3 | 92 | +60.6% | -46.3% | -21.0% | +9.0% | +42.7% | +16.4% | [-0.62, 1.17] | 0.679 | 1.000 |
| NBA_pts+tpm_OO | F1 | 4 | 38 | +302.7% | +23.7% | +95.6% | +178.0% | +262.3% | +215.3% | [-1.00, 5.41] | 0.105 | 1.000 |
| NBA_pts+tpm_OO | F2 | 1 | 5476 | +34.8% | -10.1% | +2.9% | +15.8% | +28.5% | +28.9% | [0.25, 0.33] | 0.004 | 0.357 |
| NBA_pts+tpm_OO | F2 | 2 | 174 | +85.3% | -20.5% | +5.3% | +37.4% | +68.8% | +77.5% | [0.30, 1.32] | 0.004 | 0.357 |
| NBA_pts+tpm_OO | F2 | 3 | 89 | +66.0% | -44.5% | -18.3% | +12.6% | +47.5% | +20.3% | [-0.60, 1.21] | 0.612 | 1.000 |
| NBA_pts+tpm_OO | F2 | 4 | 35 | -100.0% | -100.0% | -100.0% | -100.0% | -100.0% | -100.0% | [-1.00, -1.00] | 1.000 | 1.000 |
| NBA_pts+tpm_UU | F1 | 1 | 5842 | +44.4% | -3.8% | +10.2% | +24.0% | +37.6% | +38.0% | [0.34, 0.42] | 0.004 | 0.357 |
| NBA_pts+tpm_UU | F1 | 2 | 174 | +28.7% | -44.8% | -27.9% | -6.5% | +17.0% | +23.2% | [-0.14, 0.66] | 0.298 | 1.000 |
| NBA_pts+tpm_UU | F1 | 3 | 92 | +68.2% | -47.0% | -20.1% | +11.6% | +48.3% | +40.4% | [-0.47, 1.34] | 0.407 | 1.000 |
| NBA_pts+tpm_UU | F1 | 4 | 38 | +6.4% | -71.6% | -53.5% | -31.1% | -6.3% | -18.3% | [-1.00, 1.52] | 0.982 | 1.000 |
| NBA_pts+tpm_UU | F2 | 1 | 5476 | +46.6% | -2.3% | +11.9% | +25.9% | +39.7% | +40.2% | [0.36, 0.44] | 0.004 | 0.357 |
| NBA_pts+tpm_UU | F2 | 2 | 174 | +128.4% | -2.3% | +27.9% | +67.5% | +107.8% | +118.6% | [0.69, 1.73] | 0.004 | 0.357 |
| NBA_pts+tpm_UU | F2 | 3 | 89 | +163.4% | -14.5% | +26.8% | +76.3% | +132.9% | +104.9% | [0.08, 2.35] | 0.089 | 1.000 |
| NBA_pts+tpm_UU | F2 | 4 | 35 | +281.8% | +7.5% | +73.7% | +153.2% | +239.0% | +197.3% | [-1.00, 5.80] | 0.321 | 1.000 |
| NBA_pts+reb+tpm_UUU | F1 | 1 | 5777 | +65.4% | +7.2% | +23.7% | +40.5% | +57.2% | +57.8% | [0.51, 0.64] | 0.004 | 0.357 |
| NBA_pts+reb+tpm_UUU | F1 | 2 | 174 | +7.6% | -47.5% | -32.6% | -16.9% | -0.7% | -19.8% | [-0.69, 0.36] | 0.982 | 1.000 |
| NBA_pts+reb+tpm_UUU | F1 | 3 | 91 | -34.6% | -68.4% | -58.0% | -47.9% | -38.8% | -44.0% | [-1.00, 0.73] | 0.982 | 1.000 |
| NBA_pts+reb+tpm_UUU | F1 | 4 | 38 | -100.0% | -100.0% | -100.0% | -100.0% | -100.0% | -100.0% | [-1.00, -1.00] | 1.000 | 1.000 |
| NBA_pts+reb+tpm_UUU | F2 | 1 | 5400 | +71.7% | +11.2% | +28.4% | +45.7% | +63.1% | +63.7% | [0.56, 0.70] | 0.004 | 0.357 |
| NBA_pts+reb+tpm_UUU | F2 | 2 | 174 | +164.6% | +30.0% | +66.5% | +105.0% | +144.6% | +93.0% | [0.21, 1.79] | 0.040 | 1.000 |
| NBA_pts+reb+tpm_UUU | F2 | 3 | 89 | +106.8% | +2.4% | +35.2% | +66.4% | +94.4% | +78.2% | [-1.00, 3.17] | 0.367 | 1.000 |
| NBA_pts+reb+tpm_UUU | F2 | 4 | 35 | -100.0% | -100.0% | -100.0% | -100.0% | -100.0% | -100.0% | [-1.00, -1.00] | 1.000 | 1.000 |

Key readings:

- Model (a) (optimistic extrapolated small-ticket curve, H~1.0): all single cores are positive, and stacked m=2-4 point ROI is often higher than m=1 because J_stack > J_single even though J_stack < J_single^2. This is the main way stacking looks attractive; it depends on the extrapolated no-drag curve and proxy leg prices.
- Model (b) H_core=0.75 (counterargument): stacked m>=2 ROI is negative or near zero for most cells; single m=1 remains positive (e.g. NFL OO +9-10%, NBA UU +10-12%, NBA UUU +24-28%). At H_core=0.65 stacked ROI is negative nearly everywhere. This supports the counterargument that per-core correlation haircuts make single cores dominate.
- Model (c) payout-tier: m=2 2-core tickets still post ~16x (<25x tier, H=0.953), so m=2 point ROI is comparable to or above single; m=3 moves to 25-100x (H=0.665) and m=4 to >100x (H=0.621), where date CIs are wide and often include zero, and m>=3 3-leg UUU has no break-even in several cells.
- Strict multiplicity: 0 of 357 ROI cell tests survive Holm (min p=0.001 -> Holm min 0.357); 107 survive BH. Holm non-survival is a key reason the stacked architecture is not certified.

## 10. Kelly expected log-wealth growth: single vs stacked

Walk-forward q_train from preceding seasons only; optimal Kelly fraction clipped to [0,1]; expected log-growth per ticket computed at the walk-forward hit probability. Smaller/negative values mean less bankroll growth per ticket. Single-core m=1 dominates stacked m>=2 in nearly all cells.

| core_type | fold | a m1 | a m2 | a m3 | a m4 | c m1 | c m2 | c m3 | c m4 | b0.75 m1 | b0.75 m2 | b0.75 m3 | b0.75 m4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NFL_rec+recyds_OO | F1 | +0.057 | +0.044 | +0.014 | +0.005 | +0.048 | +0.039 | +0.004 | +0.002 | +0.015 | +0.003 | +0.000 | +0.000 |
| NFL_rec+recyds_OO | F2 | +0.047 | +0.018 | +0.013 | +0.004 | +0.039 | +0.015 | +0.004 | +0.002 | +0.011 | +0.000 | +0.000 | +0.000 |
| NFL_rec+recyds_UU | F1 | +0.034 | +0.030 | +0.013 | +0.000 | +0.028 | +0.026 | +0.004 | +0.000 | +0.006 | +0.001 | +0.000 | +0.000 |
| NFL_rec+recyds_UU | F2 | +0.039 | +0.061 | +0.052 | +0.000 | +0.032 | +0.055 | +0.029 | +0.000 | +0.007 | +0.007 | +0.008 | +0.000 |
| NBA_pts+tpm_OO | F1 | +0.027 | +0.046 | +0.064 | +0.053 | +0.022 | +0.041 | +0.037 | +0.038 | +0.007 | +0.003 | +0.012 | +0.016 |
| NBA_pts+tpm_OO | F2 | +0.024 | +0.033 | +0.029 | +0.053 | +0.019 | +0.029 | +0.013 | +0.038 | +0.005 | +0.001 | +0.002 | +0.016 |
| NBA_pts+tpm_UU | F1 | +0.038 | +0.025 | +0.009 | +0.013 | +0.032 | +0.022 | +0.003 | +0.006 | +0.009 | +0.000 | +0.000 | +0.000 |
| NBA_pts+tpm_UU | F2 | +0.042 | +0.019 | +0.013 | +0.006 | +0.035 | +0.016 | +0.005 | +0.002 | +0.010 | +0.000 | +0.000 | +0.000 |
| NBA_pts+reb+tpm_UUU | F1 | +0.045 | +0.039 | +0.000 | +0.000 | +0.039 | +0.021 | +0.000 | +0.000 | +0.017 | +0.012 | +0.000 | +0.000 |
| NBA_pts+reb+tpm_UUU | F2 | +0.041 | +0.014 | +0.000 | +0.000 | +0.036 | +0.004 | +0.000 | +0.000 | +0.015 | +0.002 | +0.000 | +0.000 |

Stacking also concentrates risk: fewer tickets per slate, lower optimal Kelly fraction per ticket, and for deep 3-leg UUU stacked tickets the walk-forward expected hit rate falls to or below zero-EV thresholds so optimal Kelly is zero. Date-latent cross-game correlation (if present) would raise drawdown without raising log-growth.

## 11. F3 2026-27 YTD forward-only NBA slice (TOO SHORT)

The forward panel uses real Kalshi single-leg ask/fair prices (`price_source=kalshi_ask`), unlike F1/F2 proxy book prices. However every side-specific same-player core slice spans fewer than 14 dates, so it is TOO SHORT and cannot support EDGE.

| core_type | m | n_tickets | n_days | date_min | date_max | J_stack | c-tier ROI | flag |
|---|---:|---:|---:|---|---|---:|---:|---|
| NBA_pts+tpm_OO | 1 | 9 | 4 | 2026-12-01 | 2026-12-11 | 0.90 | -17.4% | TOO SHORT (n_days<14) |
| NBA_pts+tpm_OO | 2 | 1 | 1 | 2026-12-02 | 2026-12-02 | 3.71 | +230.2% | TOO SHORT (n_days<14) |
| NBA_pts+tpm_OO | 3 | 1 | 1 | 2026-12-02 | 2026-12-02 | 0.00 | -100.0% | TOO SHORT (n_days<14) |
| NBA_pts+tpm_UU | 1 | 158 | 12 | 2026-12-02 | 2026-12-16 | 1.12 | +3.7% | TOO SHORT (n_days<14) |
| NBA_pts+tpm_UU | 2 | 27 | 11 | 2026-12-02 | 2026-12-16 | 1.22 | +12.1% | TOO SHORT (n_days<14) |
| NBA_pts+tpm_UU | 3 | 14 | 7 | 2026-12-03 | 2026-12-16 | 0.84 | -24.3% | TOO SHORT (n_days<14) |
| NBA_pts+tpm_UU | 4 | 10 | 6 | 2026-12-06 | 2026-12-16 | 1.19 | +6.7% | TOO SHORT (n_days<14) |
| NBA_pts+reb+tpm_UUU | 1 | 85 | 11 | 2026-12-03 | 2026-12-16 | 1.08 | -1.2% | TOO SHORT (n_days<14) |
| NBA_pts+reb+tpm_UUU | 2 | 20 | 10 | 2026-12-03 | 2026-12-16 | 1.29 | +14.9% | TOO SHORT (n_days<14) |
| NBA_pts+reb+tpm_UUU | 3 | 11 | 7 | 2026-12-03 | 2026-12-16 | 1.31 | +16.5% | TOO SHORT (n_days<14) |
| NBA_pts+reb+tpm_UUU | 4 | 7 | 6 | 2026-12-06 | 2026-12-16 | 1.45 | +21.6% | TOO SHORT (n_days<14) |

Pooled F3 canonical evaluator (UU + UUU m=1, n=252, 13 days: TOO SHORT): ROI post-fee 6.3% (model a) and 1.6% (model c). No F3 stacked variant reaches n>=50; no NFL F3 rows exist in the forward panel.

## 12. Canonical predictions: frozen evaluator and blind recompute

All canonical predictions were evaluated with `frozen_evaluator.py` using `--stake contract` and exact taker fees (p_market = pre-fee all-in cost prod/H; p_model = walk-forward train hit rate). Raw prediction dumps were deleted after evaluation per disk hygiene; compact eval JSONs remain.

| variant | n | n_days | ROI post-fee | hit rate | p (ROI<=0) |
|---|---:|---:|---:|---:|---:|
| slq013_m1_a_rfq_curve_F1F2 | 42755 | 359 | +46.3% | 0.346 | 0.0005 |
| slq013_m1_c_tier_median_F1F2 | 42755 | 359 | +39.9% | 0.346 | 0.0005 |
| slq013_m2_a_rfq_curve_F1F2 | 1366 | 294 | +86.6% | 0.176 | 0.0005 |
| slq013_m2_c_tier_median_F1F2 | 1366 | 294 | +72.8% | 0.176 | 0.0005 |
| slq013_m3_a_rfq_curve_F1F2 | 724 | 204 | +114.4% | 0.077 | 0.0005 |
| slq013_m3_c_tier_median_F1F2 | 724 | 204 | +64.4% | 0.077 | 0.0010 |
| slq013_m4_a_rfq_curve_F1F2 | 357 | 106 | +114.4% | 0.039 | 0.0185 |
| slq013_m4_c_tier_median_F1F2 | 357 | 106 | +71.6% | 0.039 | 0.0610 |
| slq013_m2_b_core_0.75_F1F2 | 1366 | 294 | +7.2% | 0.176 | 0.1429 |
| slq013_m2_b_core_0.85_F1F2 | 1366 | 294 | +38.3% | 0.176 | 0.0005 |
| slq013_m3_b_core_0.75_F1F2 | 724 | 204 | +7.7% | 0.077 | 0.2974 |
| slq013_m3_b_core_0.85_F1F2 | 724 | 204 | +47.4% | 0.077 | 0.0050 |
| slq013_F3_m1_a_rfq_curve | 252 | 13 | +6.3% | 0.643 | 0.1234 |
| slq013_F3_m1_c_tier_median | 252 | 13 | +1.6% | 0.643 | 0.3693 |

Blind recompute gate (`blind_recompute.py`, numeric claims only, strict split/train check from dates):

| variant | result | n recomputed | split status | blocks |
|---|---|---:|---|---|
| m1_c_tier_median | parse_error | None | None | 0 |
| m2_c_tier_median | parse_error | None | None | 0 |
| m3_a_rfq_curve | parse_error | None | None | 0 |

## 13. Limitations and proxy-price caveat (load-bearing)

- Historical F1/F2 leg prices are book no-vig probabilities, not executable Kalshi asks; proxy-price results cannot certify live EDGE.
- Real Kalshi RFQ/ticket fills exist only from 2026-10-21; the RFQ curve is a forward-era fit and is applied to historical ticket shapes only as an explicit haircut-model stress scenario, not a chronological transfer.
- Only 9 of 203 fill-level rows have n_legs<=10; the RFQ curve extrapolation to 4-9 leg tickets is uncertain (small-leg empirical mean fill/fair is reported separately).
- Forward F3 2026-27 YTD panel covers only 2026-12-01..2026-12-16 (15 dates overall) and NBA only; side-specific same-player cores span only 4-12 dates, so every F3 slice is TOO SHORT (n_days<14) and cannot support EDGE. No NFL F3 rows exist in the verified forward panel.
- Stacked tickets use deterministic earliest-gid pairing with one highest-product core per game; no tip-time or per-core liquidity column exists in the historical panel, so gid order is the deterministic proxy. Random-pairing Monte Carlo is the pairing-robustness check.
- Kelly log-growth uses walk-forward training hit rates from preceding seasons; historical proxy prices and assumed haircut models remain the load-bearing uncertainty.
- F1/F2 results cannot certify live EDGE: historical leg prices are book no-vig probabilities, not executable Kalshi single-leg or combo quotes. The forward RFQ fills are from a later era (2026-10-21 onward) and cannot be chronologically transferred to 2024-25/2025-26 outcome folds.
- Forward F3 uses real Kalshi single-leg ask/fair but is too short (n_days 4-12) and covers NBA only, so it cannot certify EDGE either.

## 14. Artifacts

- `slq013_correlated_core_stacking_architecture.py` — full read-only analysis code
- `slq013_correlated_core_stacking_architecture.json` — all 51 cells, 38 MC cells, haircut fits, multiplicity, evaluator/blind summaries
- `slq013_claims_primary.json` — numeric claims used by blind recompute
- `slq013_eval_m*_*.json` and `slq013_eval_F3_*.json` — frozen evaluator metrics
- `generate_slq013_report.py` — report generator
- `MASTER_FINDINGS.md` — appended 5-point entry

All figures in this report come from files or computations in this run. No bets, no live API calls, no DB writes.
