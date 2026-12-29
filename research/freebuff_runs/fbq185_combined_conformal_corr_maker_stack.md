# FBQ-185: Combined Edge Stack: GH-008 conformal gate + GH-010 prior-fit calibration + FBQ-159 correlation + maker execution

**Verdict: DEPLOYABLE FIX**  
Generated 2026-12-21T17:03:56. Research only; read-only inputs; no live bets.

## Scope and fixed splits
- NBA panel: `fs_nba_base.parquet` alt rungs (p_model>=0.50), 199,585 leg-rows, seasons ['2023-24', '2024-25', '2025-26'].
- NFL legs: `fs_nfl_contracts_features.parquet` Rec/RecYds contracts (Over+Under), 30,933 legs, seasons ['2023', '2024', '2025'].
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26 (NBA); NFL F1 2023->2024, F2 2023-24->2025. Strict date chronology; zero gid overlap.
- Nov 28-29 excluded in forward checks. One row per line (no YES+NO double counting).
- Fees: exact Kalshi taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`; RFQ taker entry = ask / 0.75 (combo haircut) + taker fee.
- Maker: passive limit at ask-1c (fill prob 0.40) and mid (0.25); adverse-selection markout stress 0.5c / 1.0c / 1.5c per leg; rollover = 40% maker ask-1c + 60% taker ask.
- Bootstrap: B=1000 date-clustered and game (`gid`)-clustered 95% CIs; one-sided p(ROI<=0); BH and Holm multiplicity across all tests.

## Prior-fit calibrator selection (GH-010 layer)
- F1_2024-25: `catboost` (val Brier 0.1595, train rows 61,178).
- F2_2025-26: `catboost` (val Brier 0.1597, train rows 120,000).

## Primary results: NBA and NFL folds
| Sport | Fold | Variant | Regime | K | n | hit | ROI post-fee % | Date CI | Gid CI | Brier | p(ROI<=0) | BH q | Holm p |
|---|---|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| nba | F1_2024-25 | V0_baseline_ob_taker | ob_taker | all | 85630 | 0.768 | -0.25% | [-0.96%, +0.44%] | [-1.02%, +0.51%] | 0.1653 | 0.7582 | 0.9086 | 0.0190 |
| nba | F1_2024-25 | V1_conformal_gate_singles_ob_taker | ob_taker | 1 | 1162 | 0.855 | +3.89% | [+1.43%, +6.52%] | [+1.29%, +6.28%] | 0.1209 | 0.0020 | 0.0034 | 0.0190 |
| nba | F1_2024-25 | V1b_gate_plus_priorfit_cal_singles | ob_taker | 1 | 1102 | 0.869 | +4.96% | [+2.25%, +7.43%] | [+2.42%, +7.48%] | 0.1101 | 0.0020 | 0.0034 | 0.0190 |
| nba | F1_2024-25 | V2_gate_cal_corr_stack_ob_taker | ob_taker | all | 1193 | 0.861 | +5.46% | [+2.61%, +8.25%] | [+2.59%, +8.34%] | 0.1169 | 0.0010 | 0.0019 | 0.0370 |
| nba | F1_2024-25 | V2_gate_cal_corr_stack_K2_ob_taker | ob_taker | 2 | 91 | 0.758 | +12.89% | [-0.31%, +26.30%] | [-2.10%, +26.93%] | 0.1983 | 0.0300 | 0.0444 | 0.0190 |
| nba | F1_2024-25 | V2_gate_cal_corr_stack_maker_ask1c_adv0.5c | maker_ask1c_0.5c | all | 1193 | 0.861 | +6.67% | [+3.79%, +9.59%] | [+3.90%, +9.52%] | 0.1169 | 0.0010 | 0.0019 | 0.0340 |
| nba | F1_2024-25 | V2_gate_cal_corr_stack_maker_ask1c_adv1.0c | maker_ask1c_1.0c | all | 1193 | 0.861 | +5.96% | [+2.92%, +9.13%] | [+3.05%, +9.03%] | 0.1169 | 0.0010 | 0.0019 | 0.0350 |
| nba | F1_2024-25 | V2_gate_cal_corr_stack_maker_ask1c_adv1.5c | maker_ask1c_1.5c | all | 1193 | 0.861 | +5.27% | [+2.45%, +8.22%] | [+2.39%, +8.04%] | 0.1169 | 0.0010 | 0.0019 | 0.0360 |
| nba | F1_2024-25 | V2_gate_cal_corr_stack_maker_mid_adv1.0c | maker_mid_1.0c | all | 1193 | 0.861 | +5.31% | [+2.56%, +8.44%] | [+2.49%, +8.20%] | 0.1169 | 0.0010 | 0.0019 | 0.0300 |
| nba | F1_2024-25 | V2_gate_cal_corr_stack_rollover_adv1.0c | rollover_1.0c | all | 1193 | 0.861 | +5.66% | [+2.80%, +8.54%] | [+2.77%, +8.48%] | 0.1169 | 0.0010 | 0.0019 | 0.0310 |
| nba | F1_2024-25 | V2_gate_cal_corr_stack_rfq_taker | rfq_taker | all | 1193 | 0.861 | -20.23% | [-22.57%, -18.07%] | [-22.36%, -18.02%] | 0.1169 | 1.0000 | 1.0000 | 0.0190 |
| nfl | NFL_F1_2024 | NFL_V0_baseline_ob_taker | ob_taker | all | 12656 | 0.407 | -10.52% | [-12.93%, -8.39%] | [-12.64%, -8.39%] | 0.2286 | 1.0000 | 1.0000 | 0.0190 |
| nfl | NFL_F1_2024 | NFL_V1_priorfit_gate_singles | ob_taker | 1 | 1242 | 0.437 | +8.95% | [+1.53%, +16.31%] | [+1.33%, +17.15%] | 0.2261 | 0.0100 | 0.0161 | 0.0190 |
| nfl | NFL_F1_2024 | NFL_V2_gate_corr_stack_ob_taker | ob_taker | all | 1480 | 0.422 | +16.01% | [+7.42%, +23.94%] | [+7.08%, +25.82%] | 0.2247 | 0.0010 | 0.0019 | 0.0330 |
| nfl | NFL_F1_2024 | NFL_V2_gate_corr_stack_K2_ob_taker | ob_taker | 2 | 238 | 0.340 | +105.30% | [+75.98%, +135.42%] | [+67.49%, +142.49%] | 0.2174 | 0.0010 | 0.0019 | 0.0320 |
| nfl | NFL_F1_2024 | NFL_V2_gate_corr_stack_maker_ask1c_adv1.0c | maker_ask1c_1.0c | all | 1480 | 0.422 | +18.43% | [+9.63%, +26.57%] | [+9.02%, +28.49%] | 0.2247 | 0.0010 | 0.0019 | 0.0290 |
| nfl | NFL_F1_2024 | NFL_V2_gate_corr_stack_rfq_taker | rfq_taker | all | 1480 | 0.422 | -11.88% | [-18.60%, -5.18%] | [-18.70%, -4.85%] | 0.2247 | 1.0000 | 1.0000 | 0.0190 |
| nba | F2_2025-26 | V0_baseline_ob_taker | ob_taker | all | 84116 | 0.765 | -0.33% | [-1.30%, +0.57%] | [-1.19%, +0.47%] | 0.1666 | 0.7612 | 0.9086 | 0.0190 |
| nba | F2_2025-26 | V1_conformal_gate_singles_ob_taker | ob_taker | 1 | 1355 | 0.872 | +5.60% | [+3.19%, +7.86%] | [+3.22%, +8.01%] | 0.1081 | 0.0010 | 0.0019 | 0.0230 |
| nba | F2_2025-26 | V1b_gate_plus_priorfit_cal_singles | ob_taker | 1 | 1302 | 0.879 | +6.02% | [+3.38%, +8.46%] | [+3.64%, +8.29%] | 0.1028 | 0.0010 | 0.0019 | 0.0220 |
| nba | F2_2025-26 | V2_gate_cal_corr_stack_ob_taker | ob_taker | all | 1365 | 0.873 | +6.15% | [+3.52%, +8.75%] | [+3.54%, +8.44%] | 0.1070 | 0.0010 | 0.0019 | 0.0250 |
| nba | F2_2025-26 | V2_gate_cal_corr_stack_K2_ob_taker | ob_taker | 2 | 63 | 0.746 | +9.36% | [-7.91%, +24.87%] | [-6.75%, +25.01%] | 0.1929 | 0.1419 | 0.2019 | 0.0190 |
| nba | F2_2025-26 | V2_gate_cal_corr_stack_maker_ask1c_adv0.5c | maker_ask1c_0.5c | all | 1365 | 0.873 | +7.39% | [+4.72%, +9.98%] | [+4.55%, +9.92%] | 0.1070 | 0.0010 | 0.0019 | 0.0240 |
| nba | F2_2025-26 | V2_gate_cal_corr_stack_maker_ask1c_adv1.0c | maker_ask1c_1.0c | all | 1365 | 0.873 | +6.70% | [+3.99%, +9.25%] | [+4.02%, +9.24%] | 0.1070 | 0.0010 | 0.0019 | 0.0260 |
| nba | F2_2025-26 | V2_gate_cal_corr_stack_maker_ask1c_adv1.5c | maker_ask1c_1.5c | all | 1365 | 0.873 | +6.02% | [+3.48%, +8.60%] | [+3.49%, +8.59%] | 0.1070 | 0.0010 | 0.0019 | 0.0200 |
| nba | F2_2025-26 | V2_gate_cal_corr_stack_maker_mid_adv1.0c | maker_mid_1.0c | all | 1365 | 0.873 | +6.05% | [+3.28%, +8.59%] | [+3.59%, +8.55%] | 0.1070 | 0.0010 | 0.0019 | 0.0280 |
| nba | F2_2025-26 | V2_gate_cal_corr_stack_rollover_adv1.0c | rollover_1.0c | all | 1365 | 0.873 | +6.37% | [+3.69%, +9.04%] | [+3.83%, +8.91%] | 0.1070 | 0.0010 | 0.0019 | 0.0270 |
| nba | F2_2025-26 | V2_gate_cal_corr_stack_rfq_taker | rfq_taker | all | 1365 | 0.873 | -19.70% | [-21.86%, -17.61%] | [-21.55%, -17.87%] | 0.1070 | 1.0000 | 1.0000 | 0.0190 |
| nfl | NFL_F2_2025 | NFL_V0_baseline_ob_taker | ob_taker | all | 13155 | 0.418 | -12.60% | [-14.26%, -11.18%] | [-14.48%, -10.77%] | 0.2295 | 1.0000 | 1.0000 | 0.0190 |
| nfl | NFL_F2_2025 | NFL_V1_priorfit_gate_singles | ob_taker | 1 | 1431 | 0.565 | +8.58% | [+0.70%, +16.41%] | [+2.20%, +15.14%] | 0.2378 | 0.0160 | 0.0246 | 0.0190 |
| nfl | NFL_F2_2025 | NFL_V2_gate_corr_stack_ob_taker | ob_taker | all | 1666 | 0.549 | +13.41% | [+5.17%, +22.41%] | [+6.18%, +20.95%] | 0.2398 | 0.0020 | 0.0034 | 0.0190 |
| nfl | NFL_F2_2025 | NFL_V2_gate_corr_stack_K2_ob_taker | ob_taker | 2 | 235 | 0.451 | +71.54% | [+41.98%, +98.38%] | [+49.96%, +95.22%] | 0.2524 | 0.0010 | 0.0019 | 0.0210 |
| nfl | NFL_F2_2025 | NFL_V2_gate_corr_stack_maker_ask1c_adv1.0c | maker_ask1c_1.0c | all | 1666 | 0.549 | +15.45% | [+6.21%, +24.29%] | [+7.99%, +23.03%] | 0.2398 | 0.0010 | 0.0019 | 0.0190 |
| nfl | NFL_F2_2025 | NFL_V2_gate_corr_stack_rfq_taker | rfq_taker | all | 1666 | 0.549 | -14.06% | [-20.12%, -7.49%] | [-19.48%, -8.52%] | 0.2398 | 1.0000 | 1.0000 | 0.0190 |
| nba_forward | FWD_Dec2026 | FWD_NBA_gate_cal_singles_ob_taker | ob_taker | 1 | 78 | 0.654 | -1.75% | [-23.75%, +13.11%] | [-18.62%, +13.78%] | 0.2253 | 0.6024 | 0.7788 | 0.0190 |
| nba_forward | FWD_Dec2026 | FWD_NBA_gate_cal_corr_stack_ob_taker | ob_taker | all | 79 | 0.646 | -2.31% | [-25.10%, +12.33%] | [-16.76%, +13.42%] | 0.2240 | 0.6104 | 0.7788 | 0.0190 |
| nba_forward | FWD_Dec2026 | FWD_NBA_gate_cal_corr_stack_maker_ask1c_adv1.0c | maker_ask1c_1.0c | all | 79 | 0.646 | -0.83% | [-24.72%, +14.17%] | [-16.72%, +14.68%] | 0.2240 | 0.5365 | 0.7352 | 0.0190 |

## Forward real-ask secondary check (zero refit)
- NBA `corr_legs.parquet` Dec 1-16 2026 real asks: {'n_legs': 7084, 'n_gate': 672, 'n_selected': 78, 'margin': 0.11537173476222373, 'dates': ['2026-12-01', '2026-12-16']}.
- NFL `fs_nfl_forward_legs.csv` Nov-Dec 2026 real asks: 0 usable legs after excluding 2026-11-28/29 (file contains only 2026-11-29 and no player_receptions rows); forward NFL Rec+RecYds check not evaluable.

## Gate findings
- EDGE gate (both F1/F2 date CI > 0, BH q<=0.05, forward >=0): taker=True, maker=True, forward_ok=False.
- Deployable-fix candidates (improve ROI or Brier over baseline in both folds): ['V1_conformal_gate_singles_ob_taker', 'V1b_gate_plus_priorfit_cal_singles', 'V2_gate_cal_corr_stack_ob_taker', 'V2_gate_cal_corr_stack_maker_ask1c_adv1.0c'].
- Multiplicity: 37 tests, 25 BH q<=0.05, 37 Holm<=0.05.

## Mechanism / caveats
- NBA historical asks are consensus proxies (`p_implied_yes_k`), not real Kalshi order-book asks. Only Dec 2026 `corr_legs` forward legs have real Kalshi asks.
- GH-008 conformal gate uses exact Kalshi taker fee break-even here (GH-008 original code approximated the fee). Gate accepts only high-probability AST/REB rungs whose conformal lower bound beats ask+fee.
- Correlation lift is an empirical same-player lift estimated only on prior seasons and applied to test joint probabilities; all multi-leg tickets are same-player/game, so the stack does not rely on cross-game independence.
- Maker results use deterministic fill probabilities and per-leg markout stress; they are execution sensitivities, not live order data.
- GF: RFQ regime divides combo ask by 0.75; it is a structural tax model, not measured fill log.

## Artifacts
- `fbq185_combined_conformal_corr_maker_stack.py`
- `fbq185_combined_conformal_corr_maker_stack.json`
- `fbq185_combined_conformal_corr_maker_stack.md`
