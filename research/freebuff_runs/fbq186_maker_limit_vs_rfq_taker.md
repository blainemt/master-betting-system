# FBQ-186: Passive maker/limit execution vs RFQ taker on conformal-gated 95%+ legs

**Verdict: NO EDGE**

Research only. Read-only SQLite on `data/odds_hist.db` (`?mode=ro`); no database writes, no live orders/RFQs, no credential access.

## Hypothesis
Crossing the Kalshi ask or paying the ~0.75 RFQ combo haircut destroys +3% to +10% gross leg edges; posting passive maker limit orders retains positive net EV after partial fills and adverse-selection markout.

## Data and fixed split
- `fs_nba_base.parquet`: 73,943 rows; GH-008 conformal gate reproduced exactly on NBA AST/REB `p_model` 0.95-1.00 cells: F1 ast 332, reb 544; F2 ast 354, reb 714 (n=1,944 accepted legs).
- `data/odds_hist.db` read-only: 480,392 NBA `prop_lines` rows, 1,298 events. Paired consensus snapshot transitions: early->late n=2979, mid->late n=336; Nov 28-29 excluded.
- `rfq_fills.csv`: Dec 1-16 fills n=123, median fill/fair 0.6397; pre-Dec 9 median 0.5891, post-Dec 9 median 0.7224. `real_kalshi_combos.jsonl`: 1,431 rows, 138 with fills.
- Fixed chronological folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Zero gid overlap. Accepted-leg snapshot `lead_min` median 9.37 min (mean 10.57).
- Dec 1-16 2026 real Kalshi ask legs from `fs_parlay_forward_legs.parquet` used only as zero-refit forward execution sanity check.

## Empirical fill probability and adverse-selection markout (odds_hist.db early-to-close drift)
Prices are consensus implied probabilities in cents (1c = 0.01). Offset 0 = marketable at ask; offsets 1-3 = passive limit at ask minus offset. Conditional markout = close minus limit price given fill (negative = adverse).

| time-to-tip bucket | entry mtt (min) | horizon (min) | n | offset | fill prob | cond markout (c) | source |
|---|---:|---:|---:|---:|---:|---:|---|
| early_gt360m | 429.7 | 419.2 | 2979 | 0c | 1.0000 | -0.076 | odds_hist NBA pair |
| early_gt360m | 429.7 | 419.2 | 2979 | 1c | 0.3333 | -1.962 | odds_hist NBA pair |
| early_gt360m | 429.7 | 419.2 | 2979 | 2c | 0.1984 | -2.002 | odds_hist NBA pair |
| early_gt360m | 429.7 | 419.2 | 2979 | 3c | 0.1114 | -2.194 | odds_hist NBA pair |
| mid_60_360m | 353.6 | 336.7 | 336 | 0c | 1.0000 | -0.017 | odds_hist NBA pair |
| mid_60_360m | 353.6 | 336.7 | 336 | 1c | 0.3214 | -1.938 | odds_hist NBA pair |
| mid_60_360m | 353.6 | 336.7 | 336 | 2c | 0.1994 | -1.884 | odds_hist NBA pair |
| mid_60_360m | 353.6 | 336.7 | 336 | 3c | 0.1131 | -2.038 | odds_hist NBA pair |
| late_lt60m | 9.4 | 9.4 | 1944 | 0c | 1.0000 | -0.970 | diffusion fill; XRES-010 -0.97c benchmark markout |
| late_lt60m | 9.4 | 9.4 | 1944 | 1c | 0.0799 | -0.970 | diffusion fill; XRES-010 -0.97c benchmark markout |
| late_lt60m | 9.4 | 9.4 | 1944 | 2c | 0.0005 | -0.970 | diffusion fill; XRES-010 -0.97c benchmark markout |
| late_lt60m | 9.4 | 9.4 | 1944 | 3c | 0.0000 | -0.970 | diffusion fill; XRES-010 -0.97c benchmark markout |

- Diffusion sigma from NBA mid->late pairs: 0.1865 cents/sqrt(min). At accepted-leg horizon 9.37 min, estimated passive fill probabilities are off1 0.0799, off2 0.00046, off3 0.00000; deep limits near tip almost never fill on consensus paths.
- XRES-010 forward fill benchmark: -0.97c per leg close markout. This is used as the base late-horizon adverse-selection markout; odds_hist NBA paired conditional markout is more negative (-1.96c off1, -2.00c off2, -2.19c off3) and is used as an adverse stress.

## OOS execution policy results (GH-008 conformal-gated AST/REB 95%+ legs)
Base scenario: XRES-010 -0.97c markout for passive fills, late-horizon diffusion fill probabilities, one contract per leg, exact fee `ceil(rate*p*(1-p)*100)/100`, capital = price + fee. Maker standard fee uses 0.0175 rate; `_f0` is the zero-maker-fee stress.

| fold | cell | n | policy | fee | ROI/order % | ROI/filled % | date 95% CI (order) | game 95% CI (order) | p(date) | BH q | fill |
|---|---|---:|---|---|---:|---:|---|---|---:|---:|---:|
| F1_2024-25 | ALL | 876 | taker | standard | +3.79 | +3.79 | [+1.27, +6.30] | [+1.14, +6.33] | 0.003 | 0.007 | 1.00000 |
| F1_2024-25 | ALL | 876 | rfq_h75 | standard | -29.80 | -29.80 | [-31.56, -28.16] | [-31.48, -28.11] | 1.000 | 1.000 | 1.00000 |
| F1_2024-25 | ALL | 876 | rfq_obs | standard | -40.12 | -40.12 | [-41.58, -38.65] | [-41.67, -38.63] | 1.000 | 1.000 | 1.00000 |
| F1_2024-25 | ALL | 876 | maker_off1 | standard | +0.24 | +2.98 | [+0.03, +0.45] | [+0.02, +0.45] | 0.011 | 0.021 | 0.07986 |
| F1_2024-25 | ALL | 876 | maker_off1_f0 | zero | +0.34 | +4.21 | [+0.12, +0.55] | [+0.13, +0.56] | 0.002 | 0.005 | 0.07986 |
| F1_2024-25 | ALL | 876 | maker_off2 | standard | +0.00 | +3.02 | [+0.00, +0.00] | [+0.00, +0.00] | 0.009 | 0.021 | 0.00046 |
| F1_2024-25 | ALL | 876 | maker_off2_f0 | zero | +0.00 | +4.27 | [+0.00, +0.00] | [+0.00, +0.00] | 0.002 | 0.006 | 0.00046 |
| F1_2024-25 | ALL | 876 | maker_off3 | standard | +0.00 | +3.05 | [+0.00, +0.00] | [+0.00, +0.00] | 0.015 | 0.026 | 0.00000 |
| F1_2024-25 | ALL | 876 | maker_off3_f0 | zero | +0.00 | +4.32 | [+0.00, +0.00] | [+0.00, +0.00] | 0.001 | 0.005 | 0.00000 |
| F1_2024-25 | ast | 332 | taker | standard | +4.06 | +4.06 | [-0.26, +7.88] | [-0.04, +8.20] | 0.032 | 0.048 | 1.00000 |
| F1_2024-25 | ast | 332 | rfq_h75 | standard | -30.31 | -30.31 | [-33.05, -27.73] | [-33.02, -27.70] | 1.000 | 1.000 | 1.00000 |
| F1_2024-25 | ast | 332 | rfq_obs | standard | -40.56 | -40.56 | [-42.91, -38.44] | [-42.83, -38.39] | 1.000 | 1.000 | 1.00000 |
| F1_2024-25 | ast | 332 | maker_off1 | standard | +0.26 | +3.31 | [-0.07, +0.59] | [-0.07, +0.58] | 0.060 | 0.081 | 0.07986 |
| F1_2024-25 | ast | 332 | maker_off1_f0 | zero | +0.36 | +4.56 | [-0.01, +0.69] | [+0.00, +0.70] | 0.027 | 0.042 | 0.07986 |
| F1_2024-25 | ast | 332 | maker_off2 | standard | +0.00 | +3.35 | [-0.00, +0.00] | [-0.00, +0.00] | 0.067 | 0.087 | 0.00046 |
| F1_2024-25 | ast | 332 | maker_off2_f0 | zero | +0.00 | +4.62 | [+0.00, +0.00] | [+0.00, +0.00] | 0.025 | 0.040 | 0.00046 |
| F1_2024-25 | ast | 332 | maker_off3 | standard | +0.00 | +3.39 | [-0.00, +0.00] | [-0.00, +0.00] | 0.063 | 0.083 | 0.00000 |
| F1_2024-25 | ast | 332 | maker_off3_f0 | zero | +0.00 | +4.68 | [+0.00, +0.00] | [+0.00, +0.00] | 0.022 | 0.037 | 0.00000 |
| F1_2024-25 | reb | 544 | taker | standard | +3.62 | +3.62 | [+0.48, +6.86] | [+0.34, +6.81] | 0.014 | 0.025 | 1.00000 |
| F1_2024-25 | reb | 544 | rfq_h75 | standard | -29.49 | -29.49 | [-31.71, -27.38] | [-31.76, -27.29] | 1.000 | 1.000 | 1.00000 |
| F1_2024-25 | reb | 544 | rfq_obs | standard | -39.86 | -39.86 | [-41.76, -38.02] | [-41.67, -37.94] | 1.000 | 1.000 | 1.00000 |
| F1_2024-25 | reb | 544 | maker_off1 | standard | +0.22 | +2.78 | [-0.04, +0.46] | [-0.04, +0.48] | 0.046 | 0.065 | 0.07986 |
| F1_2024-25 | reb | 544 | maker_off1_f0 | zero | +0.32 | +4.00 | [+0.05, +0.59] | [+0.06, +0.58] | 0.010 | 0.021 | 0.07986 |
| F1_2024-25 | reb | 544 | maker_off2 | standard | +0.00 | +2.81 | [-0.00, +0.00] | [-0.00, +0.00] | 0.043 | 0.063 | 0.00046 |
| F1_2024-25 | reb | 544 | maker_off2_f0 | zero | +0.00 | +4.05 | [+0.00, +0.00] | [+0.00, +0.00] | 0.008 | 0.020 | 0.00046 |
| F1_2024-25 | reb | 544 | maker_off3 | standard | +0.00 | +2.85 | [-0.00, +0.00] | [-0.00, +0.00] | 0.048 | 0.067 | 0.00000 |
| F1_2024-25 | reb | 544 | maker_off3_f0 | zero | +0.00 | +4.10 | [+0.00, +0.00] | [+0.00, +0.00] | 0.014 | 0.025 | 0.00000 |
| F2_2025-26 | ALL | 1068 | taker | standard | +6.24 | +6.24 | [+4.09, +8.38] | [+4.20, +8.33] | 0.000 | 0.002 | 1.00000 |
| F2_2025-26 | ALL | 1068 | rfq_h75 | standard | -28.49 | -28.49 | [-29.92, -27.11] | [-29.86, -27.19] | 1.000 | 1.000 | 1.00000 |
| F2_2025-26 | ALL | 1068 | rfq_obs | standard | -39.01 | -39.01 | [-40.20, -37.84] | [-40.32, -37.84] | 1.000 | 1.000 | 1.00000 |
| F2_2025-26 | ALL | 1068 | maker_off1 | standard | +0.44 | +5.54 | [+0.27, +0.62] | [+0.28, +0.61] | 0.000 | 0.002 | 0.07986 |
| F2_2025-26 | ALL | 1068 | maker_off1_f0 | zero | +0.54 | +6.81 | [+0.37, +0.71] | [+0.37, +0.71] | 0.000 | 0.002 | 0.07986 |
| F2_2025-26 | ALL | 1068 | maker_off2 | standard | +0.00 | +5.60 | [+0.00, +0.00] | [+0.00, +0.00] | 0.000 | 0.002 | 0.00046 |
| F2_2025-26 | ALL | 1068 | maker_off2_f0 | zero | +0.00 | +6.89 | [+0.00, +0.00] | [+0.00, +0.00] | 0.000 | 0.002 | 0.00046 |
| F2_2025-26 | ALL | 1068 | maker_off3 | standard | +0.00 | +5.67 | [+0.00, +0.00] | [+0.00, +0.00] | 0.000 | 0.002 | 0.00000 |
| F2_2025-26 | ALL | 1068 | maker_off3_f0 | zero | +0.00 | +6.98 | [+0.00, +0.00] | [+0.00, +0.00] | 0.000 | 0.002 | 0.00000 |
| F2_2025-26 | ast | 354 | taker | standard | +10.34 | +10.34 | [+7.18, +13.20] | [+7.23, +13.46] | 0.000 | 0.002 | 1.00000 |
| F2_2025-26 | ast | 354 | rfq_h75 | standard | -26.15 | -26.15 | [-28.12, -24.31] | [-28.23, -24.26] | 1.000 | 1.000 | 1.00000 |
| F2_2025-26 | ast | 354 | rfq_obs | standard | -37.01 | -37.01 | [-38.78, -35.44] | [-38.73, -35.28] | 1.000 | 1.000 | 1.00000 |
| F2_2025-26 | ast | 354 | maker_off1 | standard | +0.78 | +9.78 | [+0.54, +1.01] | [+0.51, +1.04] | 0.000 | 0.002 | 0.07986 |
| F2_2025-26 | ast | 354 | maker_off1_f0 | zero | +0.89 | +11.12 | [+0.64, +1.13] | [+0.63, +1.13] | 0.000 | 0.002 | 0.07986 |
| F2_2025-26 | ast | 354 | maker_off2 | standard | +0.00 | +9.90 | [+0.00, +0.01] | [+0.00, +0.01] | 0.000 | 0.002 | 0.00046 |
| F2_2025-26 | ast | 354 | maker_off2_f0 | zero | +0.01 | +11.26 | [+0.00, +0.01] | [+0.00, +0.01] | 0.000 | 0.002 | 0.00046 |
| F2_2025-26 | ast | 354 | maker_off3 | standard | +0.00 | +10.03 | [+0.00, +0.00] | [+0.00, +0.00] | 0.000 | 0.002 | 0.00000 |
| F2_2025-26 | ast | 354 | maker_off3_f0 | zero | +0.00 | +11.40 | [+0.00, +0.00] | [+0.00, +0.00] | 0.000 | 0.002 | 0.00000 |
| F2_2025-26 | reb | 714 | taker | standard | +4.23 | +4.23 | [+1.45, +6.88] | [+1.70, +6.87] | 0.001 | 0.005 | 1.00000 |
| F2_2025-26 | reb | 714 | rfq_h75 | standard | -29.65 | -29.65 | [-31.58, -27.82] | [-31.50, -27.84] | 1.000 | 1.000 | 1.00000 |
| F2_2025-26 | reb | 714 | rfq_obs | standard | -40.00 | -40.00 | [-41.59, -38.44] | [-41.59, -38.55] | 1.000 | 1.000 | 1.00000 |
| F2_2025-26 | reb | 714 | maker_off1 | standard | +0.28 | +3.46 | [+0.05, +0.50] | [+0.04, +0.49] | 0.011 | 0.021 | 0.07986 |
| F2_2025-26 | reb | 714 | maker_off1_f0 | zero | +0.38 | +4.70 | [+0.16, +0.60] | [+0.15, +0.58] | 0.001 | 0.004 | 0.07986 |
| F2_2025-26 | reb | 714 | maker_off2 | standard | +0.00 | +3.50 | [+0.00, +0.00] | [+0.00, +0.00] | 0.011 | 0.021 | 0.00046 |
| F2_2025-26 | reb | 714 | maker_off2_f0 | zero | +0.00 | +4.76 | [+0.00, +0.00] | [+0.00, +0.00] | 0.002 | 0.005 | 0.00046 |
| F2_2025-26 | reb | 714 | maker_off3 | standard | +0.00 | +3.54 | [+0.00, +0.00] | [+0.00, +0.00] | 0.011 | 0.021 | 0.00000 |
| F2_2025-26 | reb | 714 | maker_off3_f0 | zero | +0.00 | +4.82 | [+0.00, +0.00] | [+0.00, +0.00] | 0.002 | 0.005 | 0.00000 |

### Stress grid: pooled AST+REB 95%+ legs, maker off1 standard fee
| fold | markout | fill mult | ROI % | date 95% CI | p(date) | BH q (stress family) |
|---|---|---:|---:|---|---:|---:|
| F1_2024-25 | xres097 | 1.0 | +0.24 | [+0.03, +0.44] | 0.015 | 0.031 |
| F1_2024-25 | xres097 | 0.5 | +0.12 | [+0.02, +0.22] | 0.013 | 0.028 |
| F1_2024-25 | odds_emp | 1.0 | +0.14 | [-0.07, +0.34] | 0.092 | 0.120 |
| F1_2024-25 | odds_emp | 0.5 | +0.07 | [-0.03, +0.18] | 0.091 | 0.119 |
| F1_2024-25 | stress150 | 1.0 | +0.19 | [-0.02, +0.40] | 0.043 | 0.065 |
| F1_2024-25 | stress150 | 0.5 | +0.09 | [-0.01, +0.20] | 0.038 | 0.061 |
| F1_2024-25 | stress250 | 1.0 | +0.09 | [-0.12, +0.30] | 0.194 | 0.211 |
| F1_2024-25 | stress250 | 0.5 | +0.05 | [-0.05, +0.15] | 0.189 | 0.205 |
| F2_2025-26 | xres097 | 1.0 | +0.44 | [+0.28, +0.61] | 0.000 | 0.002 |
| F2_2025-26 | xres097 | 0.5 | +0.22 | [+0.13, +0.30] | 0.000 | 0.002 |
| F2_2025-26 | odds_emp | 1.0 | +0.35 | [+0.18, +0.51] | 0.000 | 0.002 |
| F2_2025-26 | odds_emp | 0.5 | +0.17 | [+0.09, +0.26] | 0.000 | 0.002 |
| F2_2025-26 | stress150 | 1.0 | +0.39 | [+0.23, +0.56] | 0.000 | 0.002 |
| F2_2025-26 | stress150 | 0.5 | +0.20 | [+0.11, +0.28] | 0.000 | 0.002 |
| F2_2025-26 | stress250 | 1.0 | +0.30 | [+0.12, +0.46] | 0.000 | 0.002 |
| F2_2025-26 | stress250 | 0.5 | +0.15 | [+0.06, +0.23] | 0.001 | 0.004 |

### Cost drag vs taker (per-contract all-in effective cost, cents; negative = maker cheaper)
| fold | cell | policy | fee | markout | maker - taker (c) | date 95% CI (c) |
|---|---|---|---|---|---:|---|
| F1_2024-25 | ALL | maker_off1 | standard | xres097 | +0.728 | [+0.701, +0.756] |
| F1_2024-25 | ALL | maker_off1 | standard | odds_emp | +1.720 | [+1.692, +1.750] |
| F1_2024-25 | ALL | maker_off1 | zero | xres097 | -0.272 | [-0.300, -0.245] |
| F1_2024-25 | ALL | maker_off1 | zero | odds_emp | +0.720 | [+0.692, +0.748] |
| F1_2024-25 | ALL | maker_off2 | standard | xres097 | +0.728 | [+0.702, +0.755] |
| F1_2024-25 | ALL | maker_off2 | standard | odds_emp | +1.760 | [+1.731, +1.788] |
| F1_2024-25 | ALL | maker_off2 | zero | xres097 | -0.272 | [-0.300, -0.246] |
| F1_2024-25 | ALL | maker_off2 | zero | odds_emp | +0.760 | [+0.731, +0.787] |
| F1_2024-25 | ALL | maker_off3 | standard | xres097 | +0.728 | [+0.701, +0.756] |
| F1_2024-25 | ALL | maker_off3 | standard | odds_emp | +1.952 | [+1.924, +1.978] |
| F1_2024-25 | ALL | maker_off3 | zero | xres097 | -0.272 | [-0.299, -0.245] |
| F1_2024-25 | ALL | maker_off3 | zero | odds_emp | +0.952 | [+0.923, +0.980] |
| F2_2025-26 | ALL | maker_off1 | standard | xres097 | +0.669 | [+0.639, +0.697] |
| F2_2025-26 | ALL | maker_off1 | standard | odds_emp | +1.661 | [+1.630, +1.690] |
| F2_2025-26 | ALL | maker_off1 | zero | xres097 | -0.331 | [-0.363, -0.302] |
| F2_2025-26 | ALL | maker_off1 | zero | odds_emp | +0.661 | [+0.631, +0.688] |
| F2_2025-26 | ALL | maker_off2 | standard | xres097 | +0.669 | [+0.639, +0.698] |
| F2_2025-26 | ALL | maker_off2 | standard | odds_emp | +1.700 | [+1.670, +1.729] |
| F2_2025-26 | ALL | maker_off2 | zero | xres097 | -0.331 | [-0.360, -0.302] |
| F2_2025-26 | ALL | maker_off2 | zero | odds_emp | +0.700 | [+0.672, +0.731] |
| F2_2025-26 | ALL | maker_off3 | standard | xres097 | +0.669 | [+0.638, +0.697] |
| F2_2025-26 | ALL | maker_off3 | standard | odds_emp | +1.892 | [+1.863, +1.922] |
| F2_2025-26 | ALL | maker_off3 | zero | xres097 | -0.331 | [-0.360, -0.301] |
| F2_2025-26 | ALL | maker_off3 | zero | odds_emp | +0.892 | [+0.862, +0.920] |

### Break-even adverse-selection markout and minimum fill rate (pooled AST+REB, maker off1)
Break-even markout = fee_maker - realized edge (cents, relative to fill limit). Positive means favorable drift needed; negative is max tolerable adverse markout magnitude. `min fill to beat taker` = taker EV per filled contract / maker EV per filled contract; >1 or n/a means maker cannot beat taker at any fill rate.
| fold | fee | markout | edge (c) | maker EV/fill (c) | breakeven m* (c) | min fill positive EV | min fill to beat taker |
|---|---|---|---:|---:|---:|---:|---:|
| F1_2024-25 | standard | xres097 | +4.49 | +2.52 | -3.49 | 0+ | 1.289 |
| F1_2024-25 | standard | odds_emp | +4.49 | +1.52 | -3.49 | 0+ | 2.128 |
| F1_2024-25 | standard | stress250 | +4.49 | +0.99 | -3.49 | 0+ | 3.289 |
| F1_2024-25 | zero | xres097 | +4.49 | +3.52 | -4.49 | 0+ | 0.923 |
| F1_2024-25 | zero | odds_emp | +4.49 | +2.52 | -4.49 | 0+ | 1.285 |
| F1_2024-25 | zero | stress250 | +4.49 | +1.99 | -4.49 | 0+ | 1.633 |
| F2_2025-26 | standard | xres097 | +6.62 | +4.65 | -5.62 | 0+ | 1.144 |
| F2_2025-26 | standard | odds_emp | +6.62 | +3.65 | -5.62 | 0+ | 1.454 |
| F2_2025-26 | standard | stress250 | +6.62 | +3.12 | -5.62 | 0+ | 1.706 |
| F2_2025-26 | zero | xres097 | +6.62 | +5.65 | -6.62 | 0+ | 0.941 |
| F2_2025-26 | zero | odds_emp | +6.62 | +4.65 | -6.62 | 0+ | 1.142 |
| F2_2025-26 | zero | stress250 | +6.62 | +4.12 | -6.62 | 0+ | 1.291 |

## Dec 1-16 2026 real Kalshi ask forward sanity check (zero refit)
| rule | n | hit | mean ask | policy | fee | markout | ROI % | date 95% CI | p(date) |
|---|---:|---:|---:|---|---|---|---:|---|---:|
| f_p_ge_095 | 53 | 0.9811 | 0.9696 | taker | standard | xres097 | +0.15 | [-5.43, +2.40] | 0.406 |
| f_p_ge_095 | 53 | 0.9811 | 0.9696 | maker_off1 | standard | xres097 | -0.07 | [-0.55, +0.11] | 0.638 |
| f_p_ge_095 | 53 | 0.9811 | 0.9696 | maker_off1_f0 | zero | xres097 | +0.02 | [-0.45, +0.19] | 0.425 |
| f_p_ge_095 | 53 | 0.9811 | 0.9696 | maker_off1 | standard | odds_emp | -0.15 | [-0.60, +0.03] | 0.702 |
| f_p_ge_095 | 53 | 0.9811 | 0.9696 | maker_off1 | standard | stress150 | -0.11 | [-0.56, +0.07] | 0.653 |
| f_p_ge_095 | 53 | 0.9811 | 0.9696 | maker_off2 | standard | xres097 | -0.00 | [-0.00, +0.00] | 0.663 |
| f_p_ge_095 | 53 | 0.9811 | 0.9696 | maker_off3 | standard | xres097 | -0.00 | [-0.00, +0.00] | 0.626 |
| f_p_ge_095 | 53 | 0.9811 | 0.9696 | rfq_h75 | standard | xres097 | -23.66 | [-27.88, -22.03] | 1.000 |
| ask_ge_095 | 98 | 0.9388 | 0.9622 | taker | standard | xres097 | -3.44 | [-7.86, +1.55] | 0.926 |
| ask_ge_095 | 98 | 0.9388 | 0.9622 | maker_off1 | standard | xres097 | -0.36 | [-0.73, +0.02] | 0.966 |
| ask_ge_095 | 98 | 0.9388 | 0.9622 | maker_off1_f0 | zero | xres097 | -0.28 | [-0.66, +0.13] | 0.919 |
| ask_ge_095 | 98 | 0.9388 | 0.9622 | maker_off1 | standard | odds_emp | -0.44 | [-0.82, -0.07] | 0.994 |
| ask_ge_095 | 98 | 0.9388 | 0.9622 | maker_off1 | standard | stress150 | -0.40 | [-0.77, -0.00] | 0.975 |
| ask_ge_095 | 98 | 0.9388 | 0.9622 | maker_off2 | standard | xres097 | -0.00 | [-0.00, +0.00] | 0.967 |
| ask_ge_095 | 98 | 0.9388 | 0.9622 | maker_off3 | standard | xres097 | -0.00 | [-0.00, +0.00] | 0.959 |
| ask_ge_095 | 98 | 0.9388 | 0.9622 | rfq_h75 | standard | xres097 | -26.28 | [-29.98, -22.56] | 1.000 |
| f_p_ge_095_ask_ge_090 | 53 | 0.9811 | 0.9696 | taker | standard | xres097 | +0.15 | [-5.50, +2.34] | 0.416 |
| f_p_ge_095_ask_ge_090 | 53 | 0.9811 | 0.9696 | maker_off1 | standard | xres097 | -0.07 | [-0.50, +0.11] | 0.609 |
| f_p_ge_095_ask_ge_090 | 53 | 0.9811 | 0.9696 | maker_off1_f0 | zero | xres097 | +0.02 | [-0.53, +0.19] | 0.412 |
| f_p_ge_095_ask_ge_090 | 53 | 0.9811 | 0.9696 | maker_off1 | standard | odds_emp | -0.15 | [-0.60, +0.03] | 0.710 |
| f_p_ge_095_ask_ge_090 | 53 | 0.9811 | 0.9696 | maker_off1 | standard | stress150 | -0.11 | [-0.61, +0.07] | 0.625 |
| f_p_ge_095_ask_ge_090 | 53 | 0.9811 | 0.9696 | maker_off2 | standard | xres097 | -0.00 | [-0.00, +0.00] | 0.649 |
| f_p_ge_095_ask_ge_090 | 53 | 0.9811 | 0.9696 | maker_off3 | standard | xres097 | -0.00 | [-0.00, +0.00] | 0.626 |
| f_p_ge_095_ask_ge_090 | 53 | 0.9811 | 0.9696 | rfq_h75 | standard | xres097 | -23.66 | [-28.22, -22.04] | 1.000 |

## Pass/fail gate and interpretation
- EDGE gate: primary maker off1 standard-fee policy positive date-clustered 95% CI in BOTH folds under base XRES (-0.97c) and empirical odds_hist markout, with BH q <= 0.05: **False**.
- DEPLOYABLE FIX gate: maker strictly reduces execution drag vs taker with replicated date-clustered CI < 0 on cost: **False**.
- Maker execution is far cheaper than the observed RFQ combo haircut (h=0.64-0.72, prompt 0.75; RFQ ROI roughly -30% on these legs), but it does not reliably beat taking the ask on these 95%+ legs. The 1c price improvement and any fee saving are offset by adverse selection (-0.97c XRES benchmark; -1.8 to -2.3c odds_hist conditional); standard maker fee rounds to 1c, close to the 1-2c taker fee at these prices (mean taker fee 1.27c), so zero-maker-fee is required for maker to be roughly fee-neutral.
- Under the base XRES-010 benchmark the primary standard-fee maker off1 pooled policy is positive with date-clustered CI > 0 in both F1/F2 and BH q <= 0.05, but per-cell F1 AST/REB CIs include zero. Under empirical odds_hist markout F1 pooled CI includes zero (p=0.092), so the replicated stress gate fails. A zero-maker-fee variant remains positive in pooled F1/F2 under both XRES and empirical markout, but zero maker fee is the favorable stress assumption, not the standard cent-rounded fee.

## Limitations
- GH-008 historical prices are market-implied consensus alt-line probabilities from `fs_nba_base.parquet`, not timestamped Kalshi bids/asks; real Dec Kalshi asks are higher, so historical ROI is a proxy.
- Near-tip passive fill probabilities are diffusion-scaled from odds_hist mid->late consensus transitions because odds_hist has no later pre-tip snapshot; real Kalshi quote jitter can raise short-horizon fills, but does not remove adverse selection.
- RFQ combos are modeled as a uniform fill/fair haircut applied to fair payout; realized combo outcomes are longshot-dominated.
- F3 2026-27 historical partition is not in `fs_nba_base`; Dec 2026 real-ask check is secondary and small (12 dates).

## Frozen-evaluator audit
- `frozen_evaluator.py` on the pooled taker baseline (one contract per leg, taker fee): F1 n=876 ROI +3.79% (cluster 95% CI [+1.11%, +6.43%]); F2 n=1068 ROI +6.24% ([+4.23%, +8.19%]). Matches the study's taker ROI.
- `blind_recompute.py` on F2 headline: returncode 0, **PROMOTE_OK**. Raw temporary prediction CSVs were deleted after the audit.

## Artifacts
- `fbq186_maker_limit_vs_rfq_taker.py`, `.json`, `.md`
- Compact frozen-evaluator JSONs in `fbq186_work/` (raw temporary preds deleted).
- 5-line summary appended to `MASTER_FINDINGS.md`.
