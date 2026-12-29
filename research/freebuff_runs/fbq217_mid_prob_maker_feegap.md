# FBQ-217 — Mid-probability maker zone (p=0.45-0.80): fee-gap vs adverse selection

**Verdict: NO EDGE**

Research only. `data/odds_hist.db` opened read-only (`?mode=ro`); no database writes, no live orders/RFQs, no credential access.

## Hypothesis
At p=0.45-0.80 Kalshi taker fee rounds to 2c while maker fee rounds to 1c, a structural 1c (100-222 bps of price) gap. Applied to prior-fit calibrated + GH-008-style conformal-gated mid-probability legs with passive maker execution, does the fee gap plus 1c price improvement beat taker ROI after empirical adverse-selection markout in both F1 and F2?

## 1. Exact fee gap by price
| price p | taker raw (c) | maker raw (c) | taker fee (c) | maker fee (c) | gap (c) | gap (bps of price) |
|---:|---:|---:|---:|---:|---:|---:|
| 0.35 | 1.5925 | 0.3981 | 2.00 | 1.00 | 1.00 | 286 |
| 0.40 | 1.6800 | 0.4200 | 2.00 | 1.00 | 1.00 | 250 |
| 0.45 | 1.7325 | 0.4331 | 2.00 | 1.00 | 1.00 | 222 |
| 0.50 | 1.7500 | 0.4375 | 2.00 | 1.00 | 1.00 | 200 |
| 0.55 | 1.7325 | 0.4331 | 2.00 | 1.00 | 1.00 | 182 |
| 0.60 | 1.6800 | 0.4200 | 2.00 | 1.00 | 1.00 | 167 |
| 0.65 | 1.5925 | 0.3981 | 2.00 | 1.00 | 1.00 | 154 |
| 0.70 | 1.4700 | 0.3675 | 2.00 | 1.00 | 1.00 | 143 |
| 0.75 | 1.3125 | 0.3281 | 2.00 | 1.00 | 1.00 | 133 |
| 0.80 | 1.1200 | 0.2800 | 2.00 | 1.00 | 1.00 | 125 |
| 0.85 | 0.8925 | 0.2231 | 1.00 | 1.00 | 0.00 | 0 |
| 0.90 | 0.6300 | 0.1575 | 1.00 | 1.00 | 0.00 | 0 |
| 0.95 | 0.3325 | 0.0831 | 1.00 | 1.00 | 0.00 | 0 |
| 0.98 | 0.1372 | 0.0343 | 1.00 | 1.00 | 0.00 | 0 |

- Maker fee rounds up to 1c at every price in (0,1). Taker fee is 2c for p below 0.8273 and drops to 1c above it, so the 2c→1c taker break is at p≈0.83. In the 0.45-0.80 zone the gap is exactly 1c per contract (100 bps at p=1.00, 125 bps at 0.80, 222 bps at 0.45).

## 2. Empirical adverse-selection markout in p=0.45-0.80 (`odds_hist.db`, read-only)
Consensus implied probability transitions over paired snapshots (entry early >360 min to late <60 min, and mid 60-360 min to late). Conditional markout = close − limit given passive fill at limit = entry − offset. Negative means adverse.

| sport | transition | n pairs | entry mtt | horizon min | offset | fill prob | n fills | cond markout (c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | early_late | 5061 | 432.6 | 422.2 | 0c | 1.0000 | 5061 | -0.139 |
| NBA | early_late | 5061 | 432.6 | 422.2 | 1c | 0.3233 | 1636 | -2.202 |
| NBA | early_late | 5061 | 432.6 | 422.2 | 2c | 0.2039 | 1032 | -2.239 |
| NBA | mid_late | 562 | 353.8 | 337.0 | 0c | 1.0000 | 562 | -0.281 |
| NBA | mid_late | 562 | 353.8 | 337.0 | 1c | 0.3132 | 176 | -2.407 |
| NBA | mid_late | 562 | 353.8 | 337.0 | 2c | 0.1957 | 110 | -2.613 |
| NHL | early_late | 2786 | 366.4 | 356.6 | 0c | 1.0000 | 2786 | -0.023 |
| NHL | early_late | 2786 | 366.4 | 356.6 | 1c | 0.1371 | 382 | -1.188 |
| NHL | early_late | 2786 | 366.4 | 356.6 | 2c | 0.0531 | 148 | -1.433 |
| NFL | early_late | 7186 | 877.3 | 866.4 | 0c | 1.0000 | 7186 | -0.065 |
| NFL | early_late | 7186 | 877.3 | 866.4 | 1c | 0.1980 | 1423 | -1.485 |
| NFL | early_late | 7186 | 877.3 | 866.4 | 2c | 0.0935 | 672 | -1.717 |
| NFL | mid_late | 3820 | 359.4 | 347.0 | 0c | 1.0000 | 3820 | -0.033 |
| NFL | mid_late | 3820 | 359.4 | 347.0 | 1c | 0.1777 | 679 | -1.252 |
| NFL | mid_late | 3820 | 359.4 | 347.0 | 2c | 0.0683 | 261 | -1.637 |

- Pooled early_late (NBA+NHL+NFL, n=15033): off0 fill=1.0000 markout=-0.082c, off1 fill=0.2289 markout=-1.793c, off2 fill=0.1232 markout=-1.985c
- Pooled mid_late (NBA+NHL+NFL, n=4382): off0 fill=1.0000 markout=-0.065c, off1 fill=0.1951 markout=-1.490c, off2 fill=0.0847 markout=-1.927c

## 3. Data and walk-forward split
- Panel: `fs_parlay_legs.parquet` NBA/NHL/NFL; scored `p_prior` merged and NBA 2024-25/2025-26 rebuilt with the exact FBQ-188 `prior_over` formula. Mid-probability zone: `ask` and `p_prior` both in [0.45, 0.80]. Nov 28-29 excluded.
- Zone rows: 351,971. Folds: F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26. Zero gid overlap verified in code.
- Model: FBQ-188-style prior-fit CatBoost (300 trees, depth 5) trained strictly on earlier seasons, with a chronological 60/20/20 split-conformal calibration. Gate: conformal 90% lower bound `p_low > ask + taker_fee(ask)`.

| fold | zone train | zone test | fit/cal/conf | gate primary n | exact GH-008 n | lenient n | primary by sport |
|---|---:|---:|---|---:|---:|---:|---|
| F1_2024-25 | 112255 | 119916 | 64676/23528/24051 | 14013 | 0 | 31901 | {'NBA': 13307, 'NFL': 689, 'NHL': 17} |
| F2_2025-26 | 232171 | 119800 | 126979/54636/50556 | 11655 | 0 | 31040 | {'NBA': 10595, 'NFL': 1055, 'NHL': 5} |

- The exact GH-008 individual absolute-residual conformal bound (`quantile(|y−p|, 0.90)`) is vacuous in the mid-probability zone: it accepts 0 legs because the binary-outcome residual quantile is ~0.5. We therefore use the GH-008-style one-sided 90% cell calibration lower bound (`p_low = p_iso − 1.645·SE_cell(held-out residual)`) and report both counts. This is a documented adaptation, not an exact reproduction.

## 4. OOS execution backtest (empirical early→late markout, exact fees)
Maker offset 1c/2c: limit = ask − offset; fill probability and conditional markout are sport-specific from `odds_hist.db` (pooled fallback); filled ROI divides by executed capital (limit + maker fee). `roi/order` additionally scales by the fill probability. Taker buys at ask and pays the exact taker fee.

| fold | cell | policy | markout | n | hit | edge (c) | ROI filled % | date 95% CI | game 95% CI | p(date) | BH q | fill | maker ROI/order % |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| F1_2024-25 | ALL | taker | emp | 14013 | 0.6630 | +2.10 | +0.15 | [-1.49, +1.99] | [-1.39, +1.73] | 0.418 | 0.999 | 1.0000 | +0.15 |
| F1_2024-25 | ALL | maker_off1 | emp | 14013 | 0.6630 | +2.10 | -1.97 | [-3.63, -0.25] | [-3.73, -0.19] | 0.986 | 0.999 | 0.3169 | -0.63 |
| F1_2024-25 | ALL | maker_off2 | emp | 14013 | 0.6630 | +2.10 | -2.19 | [-4.16, -0.46] | [-3.89, -0.55] | 0.991 | 0.999 | 0.1983 | -0.44 |
| F1_2024-25 | ALL | taker | xres | 14013 | 0.6630 | +2.10 | +0.15 | [-1.55, +1.89] | [-1.59, +1.82] | 0.428 | 0.999 | 1.0000 | +0.15 |
| F1_2024-25 | ALL | maker_off1 | xres | 14013 | 0.6630 | +2.10 | -0.09 | [-1.79, +1.76] | [-1.75, +1.58] | 0.550 | 0.999 | 0.3169 | -0.03 |
| F1_2024-25 | ALL | maker_off2 | xres | 14013 | 0.6630 | +2.10 | -0.21 | [-1.90, +1.57] | [-1.85, +1.40] | 0.569 | 0.999 | 0.1983 | -0.04 |
| F1_2024-25 | NBA | taker | emp | 13307 | 0.6623 | +1.59 | -0.61 | [-2.38, +1.04] | [-2.31, +1.04] | 0.779 | 0.999 | 1.0000 | -0.61 |
| F1_2024-25 | NBA | maker_off1 | emp | 13307 | 0.6623 | +1.59 | -2.49 | [-4.30, -0.69] | [-4.21, -0.60] | 0.999 | 0.999 | 0.3233 | -0.80 |
| F1_2024-25 | NBA | maker_off2 | emp | 13307 | 0.6623 | +1.59 | -2.59 | [-4.44, -0.82] | [-4.37, -0.93] | 0.995 | 0.999 | 0.2039 | -0.53 |
| F1_2024-25 | NBA | taker | xres | 13307 | 0.6623 | +1.59 | -0.61 | [-2.30, +1.06] | [-2.28, +0.98] | 0.745 | 0.999 | 1.0000 | -0.61 |
| F1_2024-25 | NBA | maker_off1 | xres | 13307 | 0.6623 | +1.59 | -0.58 | [-2.37, +1.23] | [-2.39, +0.98] | 0.748 | 0.999 | 0.3233 | -0.19 |
| F1_2024-25 | NBA | maker_off2 | xres | 13307 | 0.6623 | +1.59 | -0.59 | [-2.42, +1.24] | [-2.34, +1.29] | 0.734 | 0.999 | 0.2039 | -0.12 |
| F1_2024-25 | NFL | taker | emp | 689 | 0.6821 | +12.04 | +17.25 | [+7.25, +26.84] | [+8.05, +25.88] | 0.002 | 0.020 | 1.0000 | +17.25 |
| F1_2024-25 | NFL | maker_off1 | emp | 689 | 0.6821 | +12.04 | +17.00 | [+7.10, +26.59] | [+7.59, +24.98] | 0.002 | 0.020 | 0.1980 | +3.37 |
| F1_2024-25 | NFL | maker_off2 | emp | 689 | 0.6821 | +12.04 | +16.89 | [+6.59, +27.66] | [+7.02, +25.81] | 0.001 | 0.015 | 0.0935 | +1.58 |
| F1_2024-25 | NFL | taker | xres | 689 | 0.6821 | +12.04 | +17.25 | [+7.23, +26.85] | [+9.11, +26.80] | 0.001 | 0.015 | 1.0000 | +17.25 |
| F1_2024-25 | NFL | maker_off1 | xres | 689 | 0.6821 | +12.04 | +17.92 | [+7.16, +27.94] | [+8.92, +26.67] | 0.001 | 0.015 | 0.1980 | +3.55 |
| F1_2024-25 | NFL | maker_off2 | xres | 689 | 0.6821 | +12.04 | +18.24 | [+8.33, +28.01] | [+8.92, +26.33] | 0.001 | 0.015 | 0.0935 | +1.71 |
| F1_2024-25 | band_45_60 | taker | emp | 3531 | 0.5961 | +2.77 | +1.31 | [-2.41, +4.82] | [-2.16, +4.66] | 0.232 | 0.942 | 1.0000 | +1.31 |
| F1_2024-25 | band_45_60 | maker_off1 | emp | 3531 | 0.5961 | +2.77 | -1.82 | [-4.86, +1.54] | [-5.39, +1.32] | 0.872 | 0.999 | 0.3037 | -0.56 |
| F1_2024-25 | band_45_60 | maker_off2 | emp | 3531 | 0.5961 | +2.77 | -2.50 | [-5.67, +0.95] | [-6.05, +0.65] | 0.924 | 0.999 | 0.1867 | -0.47 |
| F1_2024-25 | band_45_60 | taker | xres | 3531 | 0.5961 | +2.77 | +1.31 | [-2.32, +4.60] | [-2.10, +4.59] | 0.260 | 0.942 | 1.0000 | +1.31 |
| F1_2024-25 | band_45_60 | maker_off1 | xres | 3531 | 0.5961 | +2.77 | +0.21 | [-3.15, +3.54] | [-3.33, +3.46] | 0.457 | 0.999 | 0.3037 | +0.06 |
| F1_2024-25 | band_45_60 | maker_off2 | xres | 3531 | 0.5961 | +2.77 | -0.31 | [-3.62, +2.94] | [-3.67, +3.07] | 0.581 | 0.999 | 0.1867 | -0.06 |
| F1_2024-25 | band_60_80 | taker | emp | 10482 | 0.6856 | +1.88 | -0.18 | [-1.95, +1.55] | [-2.00, +1.42] | 0.605 | 0.999 | 1.0000 | -0.18 |
| F1_2024-25 | band_60_80 | maker_off1 | emp | 10482 | 0.6856 | +1.88 | -2.01 | [-3.83, -0.26] | [-3.71, -0.26] | 0.991 | 0.999 | 0.3213 | -0.65 |
| F1_2024-25 | band_60_80 | maker_off2 | emp | 10482 | 0.6856 | +1.88 | -2.11 | [-4.02, -0.27] | [-3.79, -0.41] | 0.986 | 0.999 | 0.2022 | -0.43 |
| F1_2024-25 | band_60_80 | taker | xres | 10482 | 0.6856 | +1.88 | -0.18 | [-1.80, +1.57] | [-1.88, +1.54] | 0.566 | 0.999 | 1.0000 | -0.18 |
| F1_2024-25 | band_60_80 | maker_off1 | xres | 10482 | 0.6856 | +1.88 | -0.17 | [-1.93, +1.58] | [-1.91, +1.54] | 0.560 | 0.999 | 0.3213 | -0.06 |
| F1_2024-25 | band_60_80 | maker_off2 | xres | 10482 | 0.6856 | +1.88 | -0.19 | [-1.95, +1.48] | [-1.92, +1.47] | 0.584 | 0.999 | 0.2022 | -0.04 |
| F2_2025-26 | ALL | taker | emp | 11655 | 0.6758 | +2.35 | +0.51 | [-1.66, +2.57] | [-1.61, +2.59] | 0.307 | 0.956 | 1.0000 | +0.51 |
| F2_2025-26 | ALL | maker_off1 | emp | 11655 | 0.6758 | +2.35 | -1.58 | [-3.72, +0.58] | [-3.75, +0.52] | 0.924 | 0.999 | 0.3118 | -0.50 |
| F2_2025-26 | ALL | maker_off2 | emp | 11655 | 0.6758 | +2.35 | -1.83 | [-3.90, +0.18] | [-3.92, +0.33] | 0.960 | 0.999 | 0.1939 | -0.36 |
| F2_2025-26 | ALL | taker | xres | 11655 | 0.6758 | +2.35 | +0.51 | [-1.49, +2.65] | [-1.45, +2.60] | 0.319 | 0.956 | 1.0000 | +0.51 |
| F2_2025-26 | ALL | maker_off1 | xres | 11655 | 0.6758 | +2.35 | +0.24 | [-1.90, +2.33] | [-1.86, +2.39] | 0.417 | 0.999 | 0.3118 | +0.07 |
| F2_2025-26 | ALL | maker_off2 | xres | 11655 | 0.6758 | +2.35 | +0.10 | [-2.07, +2.16] | [-2.15, +2.15] | 0.492 | 0.999 | 0.1939 | +0.02 |
| F2_2025-26 | NBA | taker | emp | 10595 | 0.6808 | +1.74 | -0.38 | [-2.38, +1.68] | [-2.44, +1.64] | 0.640 | 0.999 | 1.0000 | -0.38 |
| F2_2025-26 | NBA | maker_off1 | emp | 10595 | 0.6808 | +1.74 | -2.20 | [-4.57, -0.19] | [-4.34, -0.07] | 0.982 | 0.999 | 0.3233 | -0.71 |
| F2_2025-26 | NBA | maker_off2 | emp | 10595 | 0.6808 | +1.74 | -2.29 | [-4.61, -0.23] | [-4.53, -0.22] | 0.983 | 0.999 | 0.2039 | -0.47 |
| F2_2025-26 | NBA | taker | xres | 10595 | 0.6808 | +1.74 | -0.38 | [-2.44, +1.58] | [-2.40, +1.59] | 0.658 | 0.999 | 1.0000 | -0.38 |
| F2_2025-26 | NBA | maker_off1 | xres | 10595 | 0.6808 | +1.74 | -0.35 | [-2.64, +1.69] | [-2.28, +1.97] | 0.609 | 0.999 | 0.3233 | -0.11 |
| F2_2025-26 | NBA | maker_off2 | xres | 10595 | 0.6808 | +1.74 | -0.35 | [-2.46, +1.84] | [-2.40, +1.87] | 0.624 | 0.999 | 0.2039 | -0.07 |
| F2_2025-26 | NFL | taker | emp | 1055 | 0.6256 | +8.38 | +11.35 | [+2.77, +19.99] | [+2.55, +20.14] | 0.012 | 0.072 | 1.0000 | +11.35 |
| F2_2025-26 | NFL | maker_off1 | emp | 1055 | 0.6256 | +8.38 | +10.88 | [+1.30, +19.50] | [+1.30, +20.26] | 0.016 | 0.087 | 0.1980 | +2.15 |
| F2_2025-26 | NFL | maker_off2 | emp | 1055 | 0.6256 | +8.38 | +10.65 | [+1.21, +19.22] | [+1.43, +20.06] | 0.018 | 0.090 | 0.0935 | +1.00 |
| F2_2025-26 | NFL | taker | xres | 1055 | 0.6256 | +8.38 | +11.35 | [+2.28, +19.42] | [+2.62, +20.40] | 0.009 | 0.060 | 1.0000 | +11.35 |
| F2_2025-26 | NFL | maker_off1 | xres | 1055 | 0.6256 | +8.38 | +11.83 | [+2.41, +20.36] | [+2.39, +21.18] | 0.006 | 0.051 | 0.1980 | +2.34 |
| F2_2025-26 | NFL | maker_off2 | xres | 1055 | 0.6256 | +8.38 | +12.05 | [+2.91, +20.47] | [+3.25, +21.05] | 0.009 | 0.060 | 0.0935 | +1.13 |
| F2_2025-26 | band_45_60 | taker | emp | 3404 | 0.5723 | +2.06 | +0.11 | [-4.75, +4.34] | [-3.78, +4.50] | 0.494 | 0.999 | 1.0000 | +0.11 |
| F2_2025-26 | band_45_60 | maker_off1 | emp | 3404 | 0.5723 | +2.06 | -3.23 | [-7.79, +1.09] | [-7.66, +0.95] | 0.925 | 0.999 | 0.2870 | -0.93 |
| F2_2025-26 | band_45_60 | maker_off2 | emp | 3404 | 0.5723 | +2.06 | -4.14 | [-8.25, +0.59] | [-8.62, +0.22] | 0.961 | 0.999 | 0.1720 | -0.72 |
| F2_2025-26 | band_45_60 | taker | xres | 3404 | 0.5723 | +2.06 | +0.11 | [-4.30, +4.39] | [-4.12, +4.67] | 0.481 | 0.999 | 1.0000 | +0.11 |
| F2_2025-26 | band_45_60 | maker_off1 | xres | 3404 | 0.5723 | +2.06 | -1.26 | [-5.70, +2.86] | [-5.30, +2.87] | 0.730 | 0.999 | 0.2870 | -0.36 |
| F2_2025-26 | band_45_60 | maker_off2 | xres | 3404 | 0.5723 | +2.06 | -1.97 | [-6.39, +2.13] | [-6.22, +2.09] | 0.809 | 0.999 | 0.1720 | -0.34 |
| F2_2025-26 | band_60_80 | taker | emp | 8251 | 0.7185 | +2.46 | +0.65 | [-1.51, +2.56] | [-1.27, +2.67] | 0.281 | 0.942 | 1.0000 | +0.65 |
| F2_2025-26 | band_60_80 | maker_off1 | emp | 8251 | 0.7185 | +2.46 | -1.09 | [-3.12, +0.90] | [-3.08, +0.91] | 0.859 | 0.999 | 0.3221 | -0.35 |
| F2_2025-26 | band_60_80 | maker_off2 | emp | 8251 | 0.7185 | +2.46 | -1.18 | [-3.29, +0.78] | [-3.05, +0.78] | 0.882 | 0.999 | 0.2029 | -0.24 |
| F2_2025-26 | band_60_80 | taker | xres | 8251 | 0.7185 | +2.46 | +0.65 | [-1.30, +2.48] | [-1.31, +2.47] | 0.283 | 0.942 | 1.0000 | +0.65 |
| F2_2025-26 | band_60_80 | maker_off1 | xres | 8251 | 0.7185 | +2.46 | +0.67 | [-1.30, +2.66] | [-1.49, +2.63] | 0.259 | 0.942 | 0.3221 | +0.22 |
| F2_2025-26 | band_60_80 | maker_off2 | xres | 8251 | 0.7185 | +2.46 | +0.67 | [-1.39, +2.76] | [-1.37, +2.51] | 0.261 | 0.942 | 0.2029 | +0.14 |

## 5. Maker − taker paired difference (empirical markout)
| fold | n | maker ROI % | taker ROI % | maker − taker (pp) | date 95% CI (pp) | p(diff<=0) |
|---|---:|---:|---:|---:|---|---:|
| F1_2024-25 | 14013 | -1.97 | +0.15 | -2.12 | [-2.33, -1.93] | 1.000 |
| F2_2025-26 | 11655 | -1.58 | +0.51 | -2.09 | [-2.39, -1.84] | 1.000 |

## 6. Forward 2026-27 real-ask secondary check
Forward zone n=2663, conformal-selected n=20. Empirical markout uses historical sport-specific odds_hist values.

| policy | n | hit | mean ask | edge (c) | ROI filled % | date 95% CI | p(date) | fill | ROI/order % |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| taker | 20 | 0.5500 | 0.6410 | -9.10 | -16.79 | [-24.37, -3.22] | 0.990 | 1.0000 | -16.79 |
| maker_off1 | 20 | 0.5500 | 0.6410 | -9.10 | -19.19 | [-27.01, -4.76] | 0.996 | 0.3233 | -6.20 |
| maker_off2 | 20 | 0.5500 | 0.6410 | -9.10 | -19.55 | [-27.51, -6.63] | 0.997 | 0.2039 | -3.99 |

## 7. Gate, multiplicity, audit
- EDGE gate (maker off1, empirical markout, pooled ALL: positive date CI > 0, maker ROI > taker ROI, BH q<=0.05 in BOTH F1 and F2): **False**.
- F1_2024-25 gate detail: {'pass_gate': False, 'maker_emp_roi_pct': -1.9681441692351742, 'taker_emp_roi_pct': 0.1549092893611976, 'maker_ci_date': [-3.6332619753035664, -0.2495482195937831], 'maker_q_bh': 0.999000999000999, 'pos_ci': False, 'beats_taker': False, 'maker_ci_game': [-3.7312555571654005, -0.1884187397606754], 'maker_mean_fill': 0.31687295103901086}
- F2_2025-26 gate detail: {'pass_gate': False, 'maker_emp_roi_pct': -1.578227226570337, 'taker_emp_roi_pct': 0.5146007804324817, 'maker_ci_date': [-3.723187487859532, 0.5805539183925127], 'maker_q_bh': 0.999000999000999, 'pos_ci': False, 'beats_taker': False, 'maker_ci_game': [-3.747822644156252, 0.5157251080120628], 'maker_mean_fill': 0.3118405010671558}
- Multiplicity: 60 OOS ROI tests across folds × cells × policies × markout scenarios; BH q<=0.05 count = 6; Holm p<=0.05 count = 0; min BH q = 0.014985014985014984.
- Frozen evaluator (taker, stake=contract) and blind recompute: {'F1_2024-25': {'n': 14013, 'n_priced': 14013, 'roi_post_fee': 0.001549092893611976, 'roi_one_contract_post_fee': 0.001549092893611976, 'hit_rate': 0.6630271890387497, 'p_value_roi_post_fee_le0': 0.46053946053946054}, 'F2_2025-26': {'n': 11655, 'n_priced': 11655, 'roi_post_fee': 0.005146007804324817, 'roi_one_contract_post_fee': 0.005146007804324817, 'hit_rate': 0.6757614757614757, 'p_value_roi_post_fee_le0': 0.3106893106893107}, 'blind_recompute_F2': {'returncode': 0, 'result': 'PROMOTE_OK', 'split_status': 'CLEAN', 'split_checks': ['dates parseable (2025-09-04 .. 2026-04-16)'], 'comparisons': [{'claim_path': 'n', 'metric': 'n', 'claimed_raw': 11655, 'claimed': 11655.0, 'units': 'count', 'recomputed': 11655, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'roi_post_fee', 'metric': 'roi_post_fee', 'claimed_raw': 0.005146007804324817, 'claimed': 0.005146007804324817, 'units': 'fraction', 'recomputed': 0.005146007804324817, 'diff': 0.0, 'status': 'MATCH'}], 'blocks': [], 'n_recomputed': 11655}}

## 8. Mechanism and interpretation
- The 1c fee gap is real, but it is smaller than the empirical passive-fill adverse-selection markout: NBA −2.20c/−2.24c, NHL −1.19c/−1.43c, pooled about −2.0c at 1c/2c offsets. Maker net advantage versus taker per filled contract is approximately `m_cond + (taker_fee − maker_fee)` = markout + 1c, which is negative under empirical markout.
- At high probabilities (FBQ-186) the fee gap disappears (both fees round to 1c) and XRES −0.97c markout dominates. At mid probabilities the 1c gap appears, but the empirical early→late markout is roughly twice as large, so the gap does not survive adverse selection. Under the more favorable XRES −0.97c benchmark the maker/taker cost difference is near zero (+0.03c), so even there the maker does not gain a robust edge.
- No raw prediction dumps retained: taker prediction CSVs were deleted after frozen_evaluator/blind_recompute; only compact eval JSONs, this report, and the JSON/Script remain.
