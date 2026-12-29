# FBQ-303 — Edge-Sensitivity & Regime-Switching Compounding Architecture ($10 -> $1M)

**Verdict: EDGE** — EDGE=True (72 cells), DEPLOYABLE_FIX=True (36 cells).

## Design summary
- Paths: N=5000, horizons [365, 730] days, edges e (probability points) [0.0, 0.01, 0.02, 0.03, 0.05].
- Edge definition: p_true = clip(fair_market_probability + e, 0.005, 0.995); e is an additive probability-point edge over the market fair probability; post-fee net ROI is an outcome, not the definition of e.
- Calibration: market fair probability is the base; per-fold train-only isotonic fair->hit fitted and reported as diagnostic Brier check only (isotonic boundary overfit manufactured fake +EV legs at ask=fair=0.95); same-date cross-game residual correlation rho estimated on train; Dabble standard legs: architecture D selects standard near-even legs with fair in [0.45, 0.60], consistent with the fixed Dabble payout table.
- Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`; $1 minimum bet; per-market caps [50.0, 250.0, 1000.0].
- Architectures: A (0.25x/0.50x fractional Kelly singles), B (2-stage rollover), C (4/6-leg staggered + Kelly K-1 hedge), D (Dabble-style 8/16-leg partial-miss insurance), E (fixed $1 lotto 50x-500x), F (regime switch $100/$250/$500 from $1 lotto to 0.50x Kelly singles).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; Nov 28-29 excluded; zero gid overlap = True.
- Calendar: actual chronological test-fold date calendar repeated cyclically to the 365/730-day horizon (horizon stress paths, not new seasons).
- Same-date cross-game correlation rho: F1=0.0000, F2=0.0056.

## Fold summary
| Fold | Train seasons | Test season | Test dates | Test legs | Distinct gids | Zero gid overlap | rho |
|---|---|---|---:|---:|---:|---|---:|
| F1 | 2023-24 | 2024-25 | 198 | 291562 | 6408 | True | 0.0000 |
| F2 | 2023-24, 2024-25 | 2025-26 | 196 | 283594 | 6360 | True | 0.0056 |

## F3 Dec-2026 zero-refit real-ask sanity check
```json
{
  "status": "ok",
  "season": "2026-27-Dec",
  "n_rows": 20437,
  "n_dates": 16,
  "date_range": [
    "2026-12-01",
    "2026-12-16"
  ],
  "n_gids": 644,
  "mean_fair": 0.7599319815635681,
  "mean_ask": 0.7599319815635681,
  "mean_p_hat_zero_refit": 0.7574408650398254,
  "hit_rate": 0.753192738660273,
  "brier_p_hat": 0.16349557042121887,
  "brier_fair": 0.1634030044078827,
  "mean_net_roi_taker_at_e0_isotonic": -0.02538375775014191,
  "mean_net_roi_maker_at_e0_isotonic": -0.016757446529544612,
  "mean_net_roi_taker_at_e0_fair": -0.022360012355742767,
  "mean_net_roi_maker_at_e0_fair": -0.013731777296446434,
  "mean_break_even_prob_edge_taker_fair": 0.015681362235161728,
  "note": "Zero-refit F2 (2023-24 + 2024-25) isotonic calibration applied to Dec-2026 real-ask forward legs; descriptive sanity check only."
}
```

## Headline regime-switching comparison (taker fee, cap=$250, B0=$10, horizon=730d)
| Fold | e | Variant | Mean log growth | 95% CI | Median logW | P(ruin) | P($1k) | P($10k) | P($100k) | P($1M) | Term p5 | Term p50 | Term p95 | BH q abs |
|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 0.00 | A_0.50 | +0.0000 | [+0.0000,+0.0000] | +0.000 | 0.000 | 0.000 | 0.000 | 0.0000 | 0.0000 | 10.00 | 10.00 | 10.00 | 1 |
| F1 | 0.00 | B_roll2 | -15.7077 | [-15.7813,-15.6330] | -16.118 | 0.974 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.00 | C_k4 | -16.1049 | [-16.1148,-16.0916] | -16.118 | 0.999 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.00 | D_16 | -15.7299 | [-15.8007,-15.6509] | -16.118 | 0.979 | 0.007 | 0.003 | 0.0002 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.00 | E_lotto | -16.0856 | [-16.1040,-16.0634] | -16.118 | 0.998 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.00 | F_sw250 | -16.0854 | [-16.1039,-16.0629] | -16.118 | 0.998 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.01 | A_0.50 | +0.0000 | [+0.0000,+0.0000] | +0.000 | 0.000 | 0.000 | 0.000 | 0.0000 | 0.0000 | 10.00 | 10.00 | 10.00 | 1 |
| F1 | 0.01 | B_roll2 | -14.7822 | [-14.9094,-14.6603] | -16.118 | 0.920 | 0.002 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 11.58 | 0 |
| F1 | 0.01 | C_k4 | -15.9966 | [-16.0370,-15.9530] | -16.118 | 0.993 | 0.001 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.01 | D_16 | -15.1912 | [-15.3066,-15.0860] | -16.118 | 0.952 | 0.016 | 0.007 | 0.0018 | 0.0002 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.01 | E_lotto | -15.8712 | [-15.9258,-15.8092] | -16.118 | 0.986 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.01 | F_sw250 | -15.8706 | [-15.9254,-15.8083] | -16.118 | 0.986 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.02 | A_0.50 | -7.1007 | [-7.3356,-6.8633] | -0.061 | 0.485 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 9.41 | 88.26 | 0 |
| F1 | 0.02 | B_roll2 | -14.9864 | [-15.1019,-14.8741] | -16.118 | 0.935 | 0.011 | 0.001 | 0.0000 | 0.0000 | 0.00 | 0.00 | 12.16 | 0 |
| F1 | 0.02 | C_k4 | -15.5766 | [-15.6592,-15.4901] | -16.118 | 0.969 | 0.001 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.02 | D_16 | -14.8248 | [-14.9548,-14.6848] | -16.118 | 0.934 | 0.025 | 0.009 | 0.0012 | 0.0002 | 0.00 | 0.00 | 53.71 | 0 |
| F1 | 0.02 | E_lotto | -15.5581 | [-15.6490,-15.4683] | -16.118 | 0.970 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.02 | F_sw250 | -15.5533 | [-15.6448,-15.4630] | -16.118 | 0.970 | 0.001 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.03 | A_0.50 | -4.0414 | [-4.2759,-3.7859] | +1.764 | 0.354 | 0.024 | 0.000 | 0.0000 | 0.0000 | 0.00 | 58.33 | 615.15 | 2.963e-222 |
| F1 | 0.03 | B_roll2 | -14.2102 | [-14.3574,-14.0544] | -16.118 | 0.896 | 0.033 | 0.003 | 0.0000 | 0.0000 | 0.00 | 0.00 | 75.28 | 0 |
| F1 | 0.03 | C_k4 | -14.7674 | [-14.8968,-14.6319] | -16.118 | 0.924 | 0.007 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 28.57 | 0 |
| F1 | 0.03 | D_16 | -14.9288 | [-15.0482,-14.7991] | -16.118 | 0.938 | 0.020 | 0.009 | 0.0012 | 0.0002 | 0.00 | 0.00 | 43.19 | 0 |
| F1 | 0.03 | E_lotto | -15.2471 | [-15.3574,-15.1402] | -16.118 | 0.954 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.03 | F_sw250 | -15.2220 | [-15.3338,-15.1102] | -16.118 | 0.954 | 0.011 | 0.001 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.05 | A_0.50 | -7.4848 | [-7.7569,-7.1670] | -16.118 | 0.581 | 0.233 | 0.017 | 0.0000 | 0.0000 | 0.00 | 0.00 | 4364.58 | 0 |
| F1 | 0.05 | B_roll2 | -15.8538 | [-15.9178,-15.7824] | -16.118 | 0.988 | 0.028 | 0.009 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.05 | C_k4 | -16.0064 | [-16.0464,-15.9652] | -16.118 | 0.995 | 0.011 | 0.003 | 0.0002 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.05 | D_16 | -15.5956 | [-15.6781,-15.5093] | -16.118 | 0.972 | 0.008 | 0.004 | 0.0008 | 0.0002 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.05 | E_lotto | -15.1885 | [-15.3068,-15.0696] | -16.118 | 0.953 | 0.005 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F1 | 0.05 | F_sw250 | -15.0758 | [-15.2148,-14.9392] | -16.118 | 0.952 | 0.041 | 0.015 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.00 | A_0.50 | +0.0000 | [+0.0000,+0.0000] | +0.000 | 0.000 | 0.000 | 0.000 | 0.0000 | 0.0000 | 10.00 | 10.00 | 10.00 | 1 |
| F2 | 0.00 | B_roll2 | -15.7437 | [-15.8090,-15.6743] | -16.118 | 0.976 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.00 | C_k4 | -16.1083 | [-16.1181,-16.0954] | -16.118 | 0.999 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.00 | D_16 | -15.6619 | [-15.7418,-15.5770] | -16.118 | 0.976 | 0.009 | 0.004 | 0.0002 | 0.0002 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.00 | E_lotto | -16.1181 | [-16.1181,-16.1181] | -16.118 | 1.000 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.00 | F_sw250 | -16.1181 | [-16.1181,-16.1181] | -16.118 | 1.000 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.01 | A_0.50 | +0.0000 | [+0.0000,+0.0000] | +0.000 | 0.000 | 0.000 | 0.000 | 0.0000 | 0.0000 | 10.00 | 10.00 | 10.00 | 1 |
| F2 | 0.01 | B_roll2 | -14.1422 | [-14.2869,-13.9981] | -16.118 | 0.880 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 13.72 | 0 |
| F2 | 0.01 | C_k4 | -15.9291 | [-15.9758,-15.8809] | -16.118 | 0.989 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.01 | D_16 | -14.9336 | [-15.0668,-14.8024] | -16.118 | 0.938 | 0.022 | 0.008 | 0.0014 | 0.0006 | 0.00 | 0.00 | 39.27 | 0 |
| F2 | 0.01 | E_lotto | -15.9313 | [-15.9777,-15.8829] | -16.118 | 0.989 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.01 | F_sw250 | -15.9309 | [-15.9773,-15.8825] | -16.118 | 0.989 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.02 | A_0.50 | -4.9457 | [-5.1724,-4.7112] | +0.845 | 0.355 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 23.29 | 71.52 | 0 |
| F2 | 0.02 | B_roll2 | -12.3366 | [-12.5383,-12.1433] | -16.118 | 0.779 | 0.004 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 66.43 | 0 |
| F2 | 0.02 | C_k4 | -15.1756 | [-15.2856,-15.0659] | -16.118 | 0.945 | 0.001 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 10.19 | 0 |
| F2 | 0.02 | D_16 | -14.7463 | [-14.8821,-14.5956] | -16.118 | 0.929 | 0.025 | 0.009 | 0.0012 | 0.0004 | 0.00 | 0.00 | 68.24 | 0 |
| F2 | 0.02 | E_lotto | -15.5185 | [-15.6078,-15.4234] | -16.118 | 0.967 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.02 | F_sw250 | -15.5168 | [-15.6069,-15.4214] | -16.118 | 0.967 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.03 | A_0.50 | -0.5601 | [-0.7437,-0.3753] | +1.991 | 0.153 | 0.014 | 0.000 | 0.0000 | 0.0000 | 0.00 | 73.23 | 478.69 | 3.495e-09 |
| F2 | 0.03 | B_roll2 | -11.3548 | [-11.5915,-11.1464] | -16.118 | 0.734 | 0.032 | 0.001 | 0.0000 | 0.0000 | 0.00 | 0.00 | 215.26 | 0 |
| F2 | 0.03 | C_k4 | -14.2366 | [-14.3832,-14.0875] | -16.118 | 0.895 | 0.008 | 0.001 | 0.0000 | 0.0000 | 0.00 | 0.00 | 56.34 | 0 |
| F2 | 0.03 | D_16 | -14.8975 | [-15.0204,-14.7611] | -16.118 | 0.938 | 0.023 | 0.010 | 0.0016 | 0.0002 | 0.00 | 0.00 | 58.85 | 0 |
| F2 | 0.03 | E_lotto | -15.0708 | [-15.1903,-14.9590] | -16.118 | 0.944 | 0.000 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 46.97 | 0 |
| F2 | 0.03 | F_sw250 | -15.0561 | [-15.1783,-14.9413] | -16.118 | 0.944 | 0.007 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 46.10 | 0 |
| F2 | 0.05 | A_0.50 | -7.7306 | [-7.9867,-7.4601] | -16.118 | 0.586 | 0.174 | 0.008 | 0.0000 | 0.0000 | 0.00 | 0.00 | 2772.38 | 0 |
| F2 | 0.05 | B_roll2 | -16.0197 | [-16.0564,-15.9776] | -16.118 | 0.996 | 0.019 | 0.004 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.05 | C_k4 | -16.0877 | [-16.1085,-16.0641] | -16.118 | 0.999 | 0.007 | 0.002 | 0.0004 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.05 | D_16 | -15.6756 | [-15.7555,-15.5967] | -16.118 | 0.977 | 0.009 | 0.004 | 0.0006 | 0.0002 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.05 | E_lotto | -15.2631 | [-15.3874,-15.1550] | -16.118 | 0.957 | 0.004 | 0.000 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |
| F2 | 0.05 | F_sw250 | -15.1810 | [-15.3127,-15.0602] | -16.118 | 0.956 | 0.033 | 0.010 | 0.0000 | 0.0000 | 0.00 | 0.00 | 0.00 | 0 |

## Edge thresholds where mean log growth first turns positive (taker, cap=$250, 730d, B0=$10 and $100)
| B0 | Fold | Variant | First positive-growth e | First BH-significant positive-growth e |
|---:|---|---|---:|---:|
| $10 | F1 | A_0.25 | None | None |
| $10 | F1 | A_0.50 | None | None |
| $10 | F1 | B_roll2 | None | None |
| $10 | F1 | C_k4 | None | None |
| $10 | F1 | C_k6 | None | None |
| $10 | F1 | D_8 | None | None |
| $10 | F1 | D_16 | None | None |
| $10 | F1 | E_lotto | None | None |
| $10 | F1 | F_sw100 | None | None |
| $10 | F1 | F_sw250 | None | None |
| $10 | F1 | F_sw500 | None | None |
| $10 | F2 | A_0.25 | None | None |
| $10 | F2 | A_0.50 | None | None |
| $10 | F2 | B_roll2 | None | None |
| $10 | F2 | C_k4 | None | None |
| $10 | F2 | C_k6 | None | None |
| $10 | F2 | D_8 | None | None |
| $10 | F2 | D_16 | None | None |
| $10 | F2 | E_lotto | None | None |
| $10 | F2 | F_sw100 | None | None |
| $10 | F2 | F_sw250 | None | None |
| $10 | F2 | F_sw500 | None | None |
| $100 | F1 | A_0.25 | 0.02 | 0.02 |
| $100 | F1 | A_0.50 | 0.02 | 0.02 |
| $100 | F1 | B_roll2 | None | None |
| $100 | F1 | C_k4 | None | None |
| $100 | F1 | C_k6 | None | None |
| $100 | F1 | D_8 | None | None |
| $100 | F1 | D_16 | None | None |
| $100 | F1 | E_lotto | None | None |
| $100 | F1 | F_sw100 | None | None |
| $100 | F1 | F_sw250 | None | None |
| $100 | F1 | F_sw500 | None | None |
| $100 | F2 | A_0.25 | 0.02 | 0.02 |
| $100 | F2 | A_0.50 | 0.02 | 0.02 |
| $100 | F2 | B_roll2 | None | None |
| $100 | F2 | C_k4 | None | None |
| $100 | F2 | C_k6 | None | None |
| $100 | F2 | D_8 | None | None |
| $100 | F2 | D_16 | None | None |
| $100 | F2 | E_lotto | None | None |
| $100 | F2 | F_sw100 | None | None |
| $100 | F2 | F_sw250 | None | None |
| $100 | F2 | F_sw500 | None | None |

## Multiplicity & gates
- Absolute growth family: 2640 tests; BH q<=0.05: 2400; Holm q<=0.05: 2400; min BH q: 0.
- Dominance vs incumbent A_0.50 family: 2400 tests; BH q<=0.05: 2235; Holm q<=0.05: 2220.
- Regime F vs $1 lotto E family: 720 tests; BH q<=0.05: 516; Holm q<=0.05: 426.
- EDGE cells: 72; DEPLOYABLE FIX cells: 36; verdict **EDGE**.

## Interpretation
- This is a parametric edge-shift simulation using empirical historical slate calendars, price/ask distributions, and empirical fee/ask-gap friction. It separates ticket/compounding architecture from signal quality.
- At e=0 the calibrated market probability is below ask+fee for nearly all legs, so all architectures lose after fees. Positive edge e shifts true win probability above the offered cost.
- Crossover bankroll thresholds: compare A_0.50 (fractional Kelly singles) with E_lotto/rollover at B0=$10 and $100 across e; F variants implement the regime switch from $1 high-multiplier tickets below B_switch to 0.50x Kelly singles above.
- Caps ($50/$250/$1000) determine how much Kelly stake can be deployed once bankroll rises; below ~$1,000 the $1 minimum-bet friction and cap bind differently by architecture.

## Limitations
- Horizon paths repeat each fold's chronological test-season date calendar cyclically to 365/730 days; they are stress horizons, not new seasons.
- Outcomes are simulated from p_true = fair + e with a single same-date correlation factor estimated on train residuals; same-game multi-leg correlation is approximated by the date factor, and ticket legs are restricted to distinct gids.
- Daily candidate pool is capped at 40 legs per date (top 8 overall + distinct-gid leaders up to 16 + near-even distinct-gid leaders up to 16 + fill), preserving date-level opportunity counts and price distribution but not all thousands of daily legs.
- Architecture D applies the fixed Dabble payout schedule only to standard near-even legs (fair in [0.45, 0.60]); applying a fixed schedule to heavy favorites would create an artificial pricing exploit unrelated to the payout table definition.
- $1 minimum applies per ticket and hedge; capped fractional Kelly singles scale total daily stake to at most 100% of bankroll.
- No SQLite database was opened; only derived parquet inputs and embedded payout schedules were read. No bets, APIs, secrets, or git push.
- Artifacts: `fbq303_edge_sensitivity_10_to_1m_compounding_architecture_comparison.py/.json/.md`.
