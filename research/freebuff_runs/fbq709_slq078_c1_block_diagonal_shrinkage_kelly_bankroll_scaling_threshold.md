# FBQ-709 — SLQ-078 Child #1: 1-Parameter Block-Diagonal Same-Game Shrinkage Kelly Across $25–$10,000 Bankroll Regimes

**Research only.** No live wiring, no orders, no API calls, no SQLite writes, no secrets, no git push. All artifacts inside `research/freebuff_runs/`.

## 1. Headline verdict
- **Verdict: NO EDGE** | EDGE=False | DEPLOYABLE_FIX=False | promotion_met=False | bankroll_threshold_W*=None | F3 coverage gate=True | zero gid overlap=True.
- P4 beats P1 with BH+Holm q<=0.05 (positive discrete cells) = **0**; promotion hits = none.
- **Mechanism tested:** replace noisy 4-component full-matrix trailing-14-day covariance (P3) with 1-parameter block-diagonal same-game correlation (P4: `rho_same_game` LOO empirical-Bayes/Ledoit-Wolf shrunk, `rho_cross_game=0`) and test whether it beats max-1-leg/game quarter-Kelly singles (P1) across W0 in {$25,$100,$500,$2,500,$10,000} with exact Kalshi ceil fees and $1 stake quantization.
- **Strongest counterargument tested head-on:** Any P4 gain is just selection concentration or quantization noise rather than the 1-parameter correlation model; at delta_p=0 fee drag bleeds all policies; P4 vs P4_rho0 isolates whether rho_same_game adds anything.
- **Verdict logic:** DEPLOYABLE FIX requires P4>P1 paired OOS E[log W]/slate with BH q<=0.05 AND Holm p<=0.05 AND 95% CI > 0 AND non-degraded CVaR95, at W0 >= $500 and calibrated delta_p, with F3 gate pass; otherwise fail-closed. Edge hits = none.

## 2. Data, splits, and CoS-064 guardrails
- **F1** 2024-25: 61036 legs / 174 ET dates ({'NCAAB': 33900, 'NFL': 27136}); train 2023-24 has **0** usable real-vig p_model rows (translated_main_fair banned), so causal windows ramp strictly on prior test dates.
- **F2** 2025-26: 62600 legs / 169 ET dates ({'NCAAB': 33432, 'NFL': 29168}); history includes F1 2024-25 test rows (zero gid overlap).
- **F3** Dec-2026 real Kalshi asks: 25794 legs / 20 ET dates (2026-12-03..2026-12-25), {'NBA': 13519, 'NCAAB': 10192, 'NHL': 2083}, settled join + spread<=0.05 + Out/DNP excluded + Nov28-29 excluded; **F3 gate (>=15 dates, >=23k legs) = True**.
- **ET joins:** F3 slate_date = America/New_York of `game_start_utc`; PBP/box trailing joins use `game_id` and ET-converted dates; no raw UTC `[:10]` slicing.
- **Guardrail 1:** `translated_main_fair` used = 0 (excluded 631421 rows in historical read); F1/F2 use real-vig `book_game_contract` / `book_contract`; F3 uses real Kalshi asks; exact taker fee `ceil(7*p*(1-p))/100`. Historical book prices have no bid series, so spread<=0.05 applies to F3; noted.
- **Guardrail 2:** F3 full multi-date coverage pass; leg_panel_dec crosscheck = {'path': 'research/freebuff_runs/fbq704_work/leg_panel_dec.parquet', 'error': "FileNotFoundError: [Errno 2] No such file or directory: '/workspace/master-betting/research/freebuff_runs/fbq704_work/leg_panel_dec.parquet'", 'note': 'leg_panel_dec.parquet unavailable at run time (concurrent parent-study cleanup); F3 panel built directly from full quote_time_log + results.jsonl.'}.
- **Guardrail 3:** No maker ROI/EDGE claim. Maker adverse-selection check is diagnostic only using `fbq404_work/shadow_sim.parquet` + `maker_fill_simulator.py` (n_rows=9989, dates=10, maker_claim_allowed=False).
- **No-overwrite guard:** verified target md/json/preds not git-tracked; no SQLite opened (read-only derived parquet/jsonl/csv).

## 3. Dual baseline (B1 market close F1/F2; Kalshi mid/ask F3)
| Fold | n_legs | Brier model | Brier market | ΔBrier (game CI95) | ΔBrier (ET-date CI95) | ΔLogLoss (game CI95) | hit−p_model | calibrated Δp |
|---|---:|---:|---:|---|---|---|---:|---:|
| F1 | 61036 | 0.250724 | 0.232623 | 0.018101 ([0.015622, 0.020574]) | 0.018101 ([0.015466, 0.020751]) | 0.045804 ([0.039223, 0.052689]) | -0.0 | 0.0 |
| F2 | 62600 | 0.254735 | 0.23655 | 0.018185 ([0.01573, 0.020676]) | 0.018185 ([0.015257, 0.02118]) | 0.045851 ([0.039402, 0.052892]) | 0.0 | 0.0 |
| F3 | 25794 | 0.136252 | 0.128068 | 0.008185 ([0.00636, 0.010206]) | 0.008185 ([0.00583, 0.010785]) | 0.028795 ([0.022655, 0.035213]) | 0.002004 | 0.0 |

## 4. Causal correlation structure
| Fold | Raw same | Raw opp | Raw ws | Raw xs | P3 shrunk same | P4 rho_lw mean | P4 rho_raw mean | LW shrink weight | Pairs same |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 0.039407 | -0.065724 | -0.015091 | 0.0 | 0.037883 | 0.060581 | 0.071083 | 0.751505 | 1017278 |
| F2 | 0.050017 | -0.073984 | -0.015229 | -0.0 | 0.048028 | 0.091122 | 0.097473 | 0.887533 | 1145878 |
| F3 | 0.025361 | 0.536672 | -0.014506 | -0.002569 | 0.018786 | 0.020967 | 0.023601 | 0.824785 | 965189 |

## 5. Bankroll scaling threshold table (P4 vs P1 at calibrated delta_p, discrete $1 quantization)
| W0 | Fold | ΔlogW/slate | CI95 | ΔCVaR95 | ΔROI | BH q | Holm p | P4 cvar95 | P1 cvar95 | cvar non-degraded | BH+Holm sig+ | promotion |
|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|---|
| 25 | F1 | -0.000122 | [-0.010681, 0.010617] | -0.043378 | 0.051589 | 1.0 | 1.0 | -0.247715 | -0.204337 | False | False | False |
| 25 | F2 | 0.003377 | [-0.014523, 0.021446] | -0.02725 | 0.025406 | 1.0 | 1.0 | -0.245979 | -0.218729 | False | False | False |
| 25 | F3 | 0.000942 | [-0.061081, 0.07515] | -0.035155 | 0.04064 | 1.0 | 1.0 | -0.270003 | -0.234848 | False | False | False |
| 100 | F1 | 0.000455 | [-0.014979, 0.015016] | 0.00174 | 0.028326 | 1.0 | 1.0 | -0.270243 | -0.271983 | True | False | False |
| 100 | F2 | -0.001396 | [-0.018663, 0.015354] | 0.008758 | -0.193824 | 1.0 | 1.0 | -0.258471 | -0.267229 | True | False | False |
| 100 | F3 | -0.015324 | [-0.083609, 0.052672] | -0.009333 | -0.047435 | 1.0 | 1.0 | -0.282421 | -0.273088 | False | False | False |
| 500 | F1 | -0.000105 | [-0.017035, 0.015507] | -0.00081 | 0.008207 | 1.0 | 1.0 | -0.283374 | -0.282564 | False | False | False |
| 500 | F2 | -0.003865 | [-0.026481, 0.017116] | 0.001685 | -0.202177 | 1.0 | 1.0 | -0.281856 | -0.283541 | True | False | False |
| 500 | F3 | -0.018361 | [-0.087356, 0.051757] | -0.00152 | -0.050364 | 1.0 | 1.0 | -0.287049 | -0.285529 | False | False | False |
| 2500 | F1 | -0.004582 | [-0.023356, 0.013602] | 9.6e-05 | 0.002938 | 1.0 | 1.0 | -0.286835 | -0.286932 | True | False | False |
| 2500 | F2 | -0.005567 | [-0.03041, 0.017437] | 0.000277 | -0.175544 | 1.0 | 1.0 | -0.286378 | -0.286656 | True | False | False |
| 2500 | F3 | -0.020477 | [-0.094693, 0.052906] | -0.000341 | -0.056741 | 1.0 | 1.0 | -0.28749 | -0.287148 | False | False | False |
| 10000 | F1 | -0.00693 | [-0.026829, 0.013364] | 1.7e-05 | 0.002196 | 0.973547 | 1.0 | -0.287468 | -0.287485 | True | False | False |
| 10000 | F2 | -0.007118 | [-0.032352, 0.016201] | -6.4e-05 | -0.177899 | 1.0 | 1.0 | -0.287438 | -0.287374 | False | False | False |
| 10000 | F3 | -0.020787 | [-0.096022, 0.053501] | -0.000136 | -0.057713 | 1.0 | 1.0 | -0.287676 | -0.28754 | False | False | False |

## 6. Main grid highlights (calibrated delta, W0=$500 / $2,500 / $10,000, discrete)
| Fold | W0 | Policy | E[logW]/slate | CI95 | ROI | CVaR95 | BH q logW | Holm p logW |
|---|---:|---|---:|---|---:|---:|---:|---:|
| F1 | 500 | P1_max1_quarter_kelly | -0.027806 | [-0.044291, -0.012804] | -0.243989 | -0.282564 | 0.007674 | 1.0 |
| F1 | 500 | P2_unconstrained_kelly | -0.02805 | [-0.041566, -0.014449] | -0.237282 | -0.230886 | 0.007674 | 1.0 |
| F1 | 500 | P3_full_matrix_slq078 | -0.028161 | [-0.052109, -0.007186] | -0.235283 | -0.283894 | 0.007674 | 1.0 |
| F1 | 500 | P4_block_diag_shrinkage | -0.027911 | [-0.051741, -0.007132] | -0.235782 | -0.283374 | 0.013798 | 1.0 |
| F1 | 2500 | P1_max1_quarter_kelly | -0.032728 | [-0.049558, -0.016437] | -0.238759 | -0.286932 | 0.007674 | 1.0 |
| F1 | 2500 | P2_unconstrained_kelly | -0.031336 | [-0.047124, -0.014492] | -0.225985 | -0.278247 | 0.007674 | 1.0 |
| F1 | 2500 | P3_full_matrix_slq078 | -0.037152 | [-0.063635, -0.013676] | -0.234396 | -0.286829 | 0.013798 | 1.0 |
| F1 | 2500 | P4_block_diag_shrinkage | -0.03731 | [-0.063385, -0.012175] | -0.235821 | -0.286835 | 0.013798 | 1.0 |
| F1 | 10000 | P1_max1_quarter_kelly | -0.038474 | [-0.056252, -0.02047] | -0.237973 | -0.287485 | 0.007674 | 1.0 |
| F1 | 10000 | P2_unconstrained_kelly | -0.038237 | [-0.055571, -0.019563] | -0.226521 | -0.285001 | 0.007674 | 1.0 |
| F1 | 10000 | P3_full_matrix_slq078 | -0.044993 | [-0.071467, -0.019369] | -0.235029 | -0.287494 | 0.007674 | 1.0 |
| F1 | 10000 | P4_block_diag_shrinkage | -0.045403 | [-0.072323, -0.018796] | -0.235777 | -0.287468 | 0.013798 | 1.0 |
| F2 | 500 | P1_max1_quarter_kelly | -0.01784 | [-0.038098, 0.001887] | -0.081887 | -0.283541 | 0.344314 | 1.0 |
| F2 | 500 | P2_unconstrained_kelly | -0.017521 | [-0.034603, -0.000867] | -0.079682 | -0.273681 | 0.287121 | 1.0 |
| F2 | 500 | P3_full_matrix_slq078 | -0.021304 | [-0.051028, 0.006587] | -0.279935 | -0.281408 | 0.46246 | 1.0 |
| F2 | 500 | P4_block_diag_shrinkage | -0.021705 | [-0.051062, 0.005331] | -0.284064 | -0.281856 | 0.431914 | 1.0 |
| F2 | 2500 | P1_max1_quarter_kelly | -0.019026 | [-0.040212, 0.001692] | -0.083577 | -0.286656 | 0.329559 | 1.0 |
| F2 | 2500 | P2_unconstrained_kelly | -0.018018 | [-0.036041, -0.000828] | -0.077313 | -0.285124 | 0.289953 | 1.0 |
| F2 | 2500 | P3_full_matrix_slq078 | -0.024991 | [-0.057996, 0.005647] | -0.261467 | -0.286432 | 0.409438 | 1.0 |
| F2 | 2500 | P4_block_diag_shrinkage | -0.024593 | [-0.057241, 0.006286] | -0.259121 | -0.286378 | 0.419675 | 1.0 |
| F2 | 10000 | P1_max1_quarter_kelly | -0.01899 | [-0.040571, 0.001977] | -0.082851 | -0.287374 | 0.344314 | 1.0 |
| F2 | 10000 | P2_unconstrained_kelly | -0.018196 | [-0.036398, -0.000768] | -0.078062 | -0.286976 | 0.287121 | 1.0 |
| F2 | 10000 | P3_full_matrix_slq078 | -0.026323 | [-0.060252, 0.005414] | -0.269837 | -0.287478 | 0.392485 | 1.0 |
| F2 | 10000 | P4_block_diag_shrinkage | -0.026108 | [-0.059701, 0.005541] | -0.260751 | -0.287438 | 0.396461 | 1.0 |
| F3 | 500 | P1_max1_quarter_kelly | -0.025024 | [-0.126019, 0.082411] | -0.120646 | -0.285529 | 1.0 | 1.0 |
| F3 | 500 | P2_unconstrained_kelly | -0.042478 | [-0.130523, 0.052324] | -0.153114 | -0.284944 | 0.92499 | 1.0 |
| F3 | 500 | P3_full_matrix_slq078 | -0.045877 | [-0.161062, 0.082301] | -0.177847 | -0.287049 | 0.971794 | 1.0 |
| F3 | 500 | P4_block_diag_shrinkage | -0.043385 | [-0.158596, 0.084538] | -0.17101 | -0.287049 | 0.971794 | 1.0 |
| F3 | 2500 | P1_max1_quarter_kelly | -0.024922 | [-0.128012, 0.085537] | -0.1189 | -0.287148 | 1.0 | 1.0 |
| F3 | 2500 | P2_unconstrained_kelly | -0.044132 | [-0.132974, 0.049614] | -0.155639 | -0.287147 | 0.915636 | 1.0 |
| F3 | 2500 | P3_full_matrix_slq078 | -0.045514 | [-0.162394, 0.086197] | -0.176135 | -0.28749 | 0.971794 | 1.0 |
| F3 | 2500 | P4_block_diag_shrinkage | -0.045399 | [-0.161794, 0.084961] | -0.175641 | -0.28749 | 0.971794 | 1.0 |
| F3 | 10000 | P1_max1_quarter_kelly | -0.024859 | [-0.128372, 0.085737] | -0.118274 | -0.28754 | 1.0 | 1.0 |
| F3 | 10000 | P2_unconstrained_kelly | -0.044626 | [-0.133643, 0.049112] | -0.156504 | -0.287626 | 0.91252 | 1.0 |
| F3 | 10000 | P3_full_matrix_slq078 | -0.045761 | [-0.162784, 0.086122] | -0.176632 | -0.287645 | 0.971794 | 1.0 |
| F3 | 10000 | P4_block_diag_shrinkage | -0.045646 | [-0.162088, 0.084721] | -0.175988 | -0.287676 | 0.971794 | 1.0 |

## 7. Creative candidate variables (local PBP/box, strictly causal walk-forward)
- Definitions: **blowout**: trailing prior-10-game team mean |margin| averaged over both teams (data/cbb/games.parquet ET start_utc; data/raw/nfl_games.csv); **usage**: trailing prior-10-game top-2 player share of team points (cbb player_box) / top-2 target share (fs_nfl_dataset); **pacevol**: trailing prior-10-game team total-points standard deviation averaged over both teams
- Coverage by fold: `{"F1": {"blowout": 1.0, "usage": 0.999902, "pacevol": 1.0}, "F2": {"blowout": 1.0, "usage": 1.0, "pacevol": 1.0}, "F3": {"blowout": 0.395131, "usage": 0.395131, "pacevol": 0.395131}}`
| Fold | Variable | n_pairs | OOS slope/std | CI95 | p | BH q | Holm p |
|---|---|---:|---:|---|---:|---:|---:|
| F1 | blowout | 1017278 | -0.002966 | [-0.017873, 0.013438] | 0.757 | 1.0 | 1.0 |
| F1 | usage | 1017272 | 0.004248 | [-0.006608, 0.016324] | 0.485 | 0.972849 | 1.0 |
| F1 | pacevol | 1017278 | 0.004747 | [-0.003442, 0.014841] | 0.264 | 0.763495 | 1.0 |
| F2 | blowout | 1145878 | 0.012641 | [0.005572, 0.020812] | 0.0005 | 0.007674 | 1.0 |
| F2 | usage | 1145878 | -0.000472 | [-0.014018, 0.015783] | 0.932 | 1.0 | 1.0 |
| F2 | pacevol | 1145878 | 0.000513 | [-0.00763, 0.011454] | 0.868 | 1.0 | 1.0 |
| F3 | blowout | 96188 | 0.03246 | [0.002395, 0.056977] | 0.032 | 0.270942 | 1.0 |
| F3 | usage | 96188 | 0.007298 | [-0.009881, 0.029162] | 0.43 | 0.965027 | 1.0 |
| F3 | pacevol | 96188 | -0.008788 | [-0.044606, 0.015352] | 0.553 | 1.0 | 1.0 |

## 8. Multiplicity, bleed, quantization, and counterargument
- **Multiplicity (global BH+Holm):** n_tests=4098 (finite=4098), BH<=0.05=336, Holm<=0.05=0. Scope: ALL main/diagnostic/creative cells (log_w, roi), ALL paired contrasts (diff_log_w, diff_roi, diff_cvar95), dual-baseline leg tests, and creative meta OE tests across folds, bankrolls, edge regimes, policies, sizings. Bootstrap: paired ET-date 5-day circular block bootstrap B=2000, 95% CIs; game- and ET-date-clustered bootstrap B=2000.
- **Quantization penalty (discrete minus continuous E[logW]):** {"W0=25": {"mean_discrete_minus_continuous_log_w": 0.009889, "median": 0.008684, "n": 48}, "W0=100": {"mean_discrete_minus_continuous_log_w": 0.007889, "median": 0.008118, "n": 48}, "W0=500": {"mean_discrete_minus_continuous_log_w": 0.004132, "median": 0.003335, "n": 48}, "W0=2500": {"mean_discrete_minus_continuous_log_w": 0.003969, "median": 0.000633, "n": 48}, "W0=10000": {"mean_discrete_minus_continuous_log_w": 0.00284, "median": 0.000137, "n": 48}}
- **Bleed at delta_p=0, W0=$500 (selected):** {"F1|W0=500|dp=0.00|P1_max1_quarter_kelly|discrete_1usd": {"log_w": -0.027806, "ci": [-0.044291, -0.012804], "roi": -0.243989, "fee_drag": 0.043277}, "F1|W0=500|dp=0.00|P1_max1_quarter_kelly|continuous_diag": {"log_w": -0.035856, "ci": [-0.054744, -0.016592], "roi": -0.237525, "fee_drag": 0.043338}, "F1|W0=500|dp=0.00|P2_unconstrained_kelly|discrete_1usd": {"log_w": -0.02805, "ci": [-0.041566, -0.014449], "roi": -0.237282, "fee_drag": 0.040591}, "F1|W0=500|dp=0.00|P2_unconstrained_kelly|continuous_diag": {"log_w": -0.036738, "ci": [-0.05552, -0.017332], "roi": -0.226621, "fee_drag": 0.041346}, "F1|W0=500|dp=0.00|P3_full_matrix_slq078|discrete_1usd": {"log_w": -0.028161, "ci": [-0.052109, -0.007186], "roi": -0.235283, "fee_drag": 0.07082}, "F1|W0=500|dp=0.00|P3_full_matrix_slq078|continuous_diag": {"log_w": -0.036453, "ci": [-0.0627, -0.012793], "roi": -0.236181, "fee_drag": 0.069618}, "F1|W0=500|dp=0.00|P4_block_diag_shrinkage|discrete_1usd": {"log_w": -0.027911, "ci": [-0.051741, -0.007132], "roi": -0.235782, "fee_drag": 0.07094}, "F1|W0=500|dp=0.00|P4_block_diag_shrinkage|continuous_diag": {"log_w": -0.036618, "ci": [-0.062728, -0.012793], "roi": -0.237071, "fee_drag": 0.069714}, "F2|W0=500|dp=0.00|P1_max1_quarter_kelly|discrete_1usd": {"log_w": -0.01784, "ci": [-0.038098, 0.001887], "roi": -0.081887, "fee_drag": 0.03864}, "F2|W0=500|dp=0.00|P1_max1_quarter_kelly|continuous_diag": {"log_w": -0.019049, "ci": [-0.040753, 0.001944], "roi": -0.082909, "fee_drag": 0.038593}, "F2|W0=500|dp=0.00|P2_unconstrained_kelly|discrete_1usd": {"log_w": -0.017521, "ci": [-0.034603, -0.000867], "roi": -0.079682, "fee_drag": 0.038016}, "F2|W0=500|dp=0.00|P2_unconstrained_kelly|continuous_diag": {"log_w": -0.018234, "ci": [-0.036452, -0.000714], "roi": -0.077933, "fee_drag": 0.037871}, "F2|W0=500|dp=0.00|P3_full_matrix_slq078|discrete_1usd": {"log_w": -0.021304, "ci": [-0.051028, 0.006587], "roi": -0.279935, "fee_drag": 0.043677}, "F2|W0=500|dp=0.00|P3_full_matrix_slq078|continuous_diag": {"log_w": -0.027021, "ci": [-0.061295, 0.005222], "roi": -0.271798, "fee_drag": 0.043766}, "F2|W0=500|dp=0.00|P4_block_diag_shrinkage|discrete_1usd": {"log_w": -0.021705, "ci": [-0.051062, 0.005331], "roi": -0.284064, "fee_drag": 0.043609}, "F2|W0=500|dp=0.00|P4_block_diag_shrinkage|continuous_diag": {"log_w": -0.026641, "ci": [-0.060509, 0.005245], "roi": -0.261632, "fee_drag": 0.043771}, "F3|W0=500|dp=0.00|P1_max1_quarter_kelly|discrete_1usd": {"log_w": -0.025024, "ci": [-0.126019, 0.082411], "roi": -0.120646, "fee_drag": 0.051825}, "F3|W0=500|dp=0.00|P1_max1_quarter_kelly|continuous_diag": {"log_w": -0.024924, "ci": [-0.128547, 0.085825], "roi": -0.118465, "fee_drag": 0.051705}, "F3|W0=500|dp=0.00|P2_unconstrained_kelly|discrete_1usd": {"log_w": -0.042478, "ci": [-0.130523, 0.052324], "roi": -0.153114, "fee_drag": 0.047859}, "F3|W0=500|dp=0.00|P2_unconstrained_kelly|continuous_diag": {"log_w": -0.044723, "ci": [-0.133804, 0.049092], "roi": -0.156687, "fee_drag": 0.047693}, "F3|W0=500|dp=0.00|P3_full_matrix_slq078|discrete_1usd": {"log_w": -0.045877, "ci": [-0.161062, 0.082301], "roi": -0.177847, "fee_drag": 0.075932}, "F3|W0=500|dp=0.00|P3_full_matrix_slq078|continuous_diag": {"log_w": -0.045813, "ci": [-0.162906, 0.086068], "roi": -0.176708, "fee_drag": 0.075994}, "F3|W0=500|dp=0.00|P4_block_diag_shrinkage|discrete_1usd": {"log_w": -0.043385, "ci": [-0.158596, 0.084538], "roi": -0.17101, "fee_drag": 0.075943}, "F3|W0=500|dp=0.00|P4_block_diag_shrinkage|continuous_diag": {"log_w": -0.045777, "ci": [-0.162239, 0.084622], "roi": -0.176248, "fee_drag": 0.076024}}
- **P4 vs P4_rho0 (does 1-param corr add anything?):** see JSON `counterargument_test.p4_vs_rho0_paired`; n_pairs_compared=60.

## 9. Files and reproduction
- Script: `research/freebuff_runs/fbq709_slq078_c1_block_diagonal_shrinkage_kelly_bankroll_scaling_threshold.py`
- JSON: `research/freebuff_runs/fbq709_slq078_c1_block_diagonal_shrinkage_kelly_bankroll_scaling_threshold.json`
- Per-row OOS preds CSV: `research/freebuff_runs/fbq709_slq078_c1_block_diagonal_shrinkage_kelly_bankroll_scaling_threshold_preds.csv` (149430 rows; required deliverable, no variant dumps kept)
- MASTER_FINDINGS appended with 5-line verified summary.
