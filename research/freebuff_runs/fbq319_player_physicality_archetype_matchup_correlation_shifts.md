# FBQ-319 — Player Physicality & Archetype Matchup Correlations on Individual Props & Same-Game Co-Movement

Generated: 2026-12-23T15:47:06.964794+00:00 | Seed: 3192026 | Bootstrap B=1000

## Verdict
- **NO EDGE**
- EDGE gate: `False` (cells: 0) | DEPLOYABLE FIX gate: `False` (cells: 0)
- Full-family BH+Holm over 248 tests; BH q<=0.05: 0; H2 co-movement tests: 48 (BH q<=0.05: 0); min BH q=0.055373; min Holm p=0.221209

## Data & Split
- Read-only parquet inputs: fs_nba_base.parquet, fs_nhl_dataset.parquet, fs_nhl_contracts_features.parquet, fs_parlay_forward_legs.parquet. SQLite opened: `False`. Prediction dumps written: `False`.
- NBA prop rows: total=73146, complete-feature fold rows=125208 (4 markets x 3 seasons).
- NHL prop rows: total=10051, complete-feature fold rows=19502 (points + shots_on_goal x 3 seasons).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; Nov 28-29 excluded everywhere; zero gid overlap and strict date order asserted.
- All archetypes and opponent allowance profiles use shift(1) rolling prior games only (window=15, min=5); z-scores and decision deciles frozen from train fold.

## Method
- **Archetypes:** NBA prior rolling player reb/ast/pts/3PM/interior rates per 36 and minutes; opponent prior rolling allowed pts/reb/ast/3PM/interior. NHL prior rolling pts60/sog60/hits/toi/pp_share/pos_D; opponent prior rolling allowed points/sog/hits.
- **Features:** signed matchup advantages (player z minus opponent-allowed z), durability, and archetype shares; `mismatch_score` is the market-specific signed advantage. Top/bottom decile cutoffs are train-fold quantiles (10th/90th).
- **H1:** logistic baseline on `logit(fair)` versus L2 logistic full model adding matchup features (C tuned on last 15% train dates). OOS Brier/log-loss paired deltas, calibration residuals, and post-fee ROI using both over/under sides when model probability exceeds ask+fee.
- **H2:** within each game-market, pairwise centered residual product for opposing-team and teammate pairs; lift = mean product in top-decile game mismatch intensity (train q90) minus rest, clustered by date and gid.
- **Inference:** paired date- and gid-clustered 95% percentile bootstrap (B=1000); exact taker fee ceil(0.07*p*(1-p)*100)/100 and maker stress ceil(0.0175*p*(1-p)*100)/100; BH + Holm across the full family of H1, H2 and F3 tests.
- **Gates:** EDGE = positive taker post-fee ROI in both F1 & F2 with selected_n>=50, date- and gid-clustered 95% CI > 0, BH q<=0.05. DEPLOYABLE FIX = OOS paired metric delta < 0 with CI hi < 0 and BH q<=0.05 in both folds, both clusters, both metrics, on the full test universe.

## Fold summaries

### NBA / F1 (train=16596, test=23589, gid_overlap=0, train_max=2024-04-14, test_min=2024-10-22)
- thresholds train q10=-1.5118, q90=1.6746; best C=1.0

| subset | model | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---:|---:|---:|---:|---:|---:|
| all | baseline | 23589 | 0.244758 | 0.682426 | 0.007232 | 0.4718 | 0.4784 |
| all | full | 23589 | 0.245055 | 0.683028 | 0.007783 | 0.4767 | 0.4784 |
| top_decile | baseline | 2496 | 0.246437 | 0.685963 | 0.008028 | 0.4748 | 0.4792 |
| top_decile | full | 2496 | 0.246600 | 0.686302 | 0.011254 | 0.4710 | 0.4792 |
| bottom_decile | baseline | 1688 | 0.237187 | 0.666562 | 0.013615 | 0.4494 | 0.4603 |
| bottom_decile | full | 1688 | 0.237059 | 0.666268 | 0.014635 | 0.4635 | 0.4603 |

Paired delta full - baseline (negative = full better):
| subset | metric | cluster | delta | 95% CI | BH q |
|---|---|---|---:|---|---:|
| all | brier | date | 0.000296 | [0.000025, 0.000547] | 0.3202 |
| all | brier | gid | 0.000296 | [0.000033, 0.000540] | 0.3101 |
| all | log_loss | date | 0.000602 | [0.000046, 0.001113] | 0.3171 |
| all | log_loss | gid | 0.000602 | [0.000059, 0.001102] | 0.3138 |
| top_decile | brier | date | 0.000163 | [-0.000705, 0.000983] | 0.9990 |
| top_decile | brier | gid | 0.000163 | [-0.000605, 0.000910] | 0.9990 |
| top_decile | log_loss | date | 0.000340 | [-0.001400, 0.002013] | 0.9990 |
| top_decile | log_loss | gid | 0.000340 | [-0.001224, 0.001858] | 0.9990 |
| bottom_decile | brier | date | -0.000128 | [-0.001278, 0.001019] | 0.9990 |
| bottom_decile | brier | gid | -0.000128 | [-0.001261, 0.000996] | 0.9990 |
| bottom_decile | log_loss | date | -0.000294 | [-0.002719, 0.002144] | 0.9990 |
| bottom_decile | log_loss | gid | -0.000294 | [-0.002639, 0.002044] | 0.9990 |

Calibration residuals (mean y - prediction; date cluster shown, gid in JSON):
| subset | residual | estimate | 95% CI | BH q |
|---|---|---:|---|---:|
| all | market_residual_y_minus_fair | -0.014195 | [-0.020840, -0.007072] | 0.0554 |
| all | full_residual_y_minus_pfull | 0.001740 | [-0.005002, 0.009012] | 0.9440 |
| top_decile | market_residual_y_minus_fair | -0.016484 | [-0.035713, 0.001544] | 0.4933 |
| top_decile | full_residual_y_minus_pfull | 0.008150 | [-0.011132, 0.026310] | 0.8048 |
| bottom_decile | market_residual_y_minus_fair | -0.011109 | [-0.035200, 0.014536] | 0.8191 |
| bottom_decile | full_residual_y_minus_pfull | -0.003182 | [-0.027401, 0.022881] | 0.9990 |

Taker ROI (date cluster; gid and maker stress in JSON):
| subset | model | n sel | ROI | 95% CI | BH q |
|---|---|---:|---:|---|---:|
| all | baseline | 0 | NA | [NA, NA] | NA |
| all | full | 406 | -16.95% | [-25.76%, -7.54%] | 0.9990 |
| top_decile | baseline | 0 | NA | [NA, NA] | NA |
| top_decile | full | 148 | -14.14% | [-28.65%, 1.09%] | 0.9990 |
| bottom_decile | baseline | 0 | NA | [NA, NA] | NA |
| bottom_decile | full | 18 | 20.20% | [-34.62%, 62.00%] | 0.8048 |

H2 same-game co-movement lift (date cluster; gid in JSON):
| market | relation | pairs high/low | lift | 95% CI | BH q |
|---|---|---|---:|---|---:|
| ast | opp | 1797/18547 | -0.002617 | [-0.011400, 0.004514] | 0.8678 |
| ast | team | 1588/16586 | -0.004361 | [-0.011747, 0.003565] | 0.8048 |
| pts | opp | 3427/18198 | 0.002940 | [-0.003364, 0.009465] | 0.8048 |
| pts | team | 3058/16228 | 0.002226 | [-0.005878, 0.012452] | 0.9555 |
| reb | opp | 1888/19351 | 0.000293 | [-0.006547, 0.006474] | 0.9990 |
| reb | team | 1664/17300 | -0.003141 | [-0.011321, 0.006068] | 0.8291 |
| tpm | opp | 839/17074 | -0.004491 | [-0.016400, 0.007350] | 0.8048 |
| tpm | team | 731/15171 | -0.006188 | [-0.018725, 0.007612] | 0.8048 |

### NBA / F2 (train=40185, test=22419, gid_overlap=0, train_max=2025-04-13, test_min=2025-10-21)
- thresholds train q10=-1.5354, q90=1.6996; best C=0.05

| subset | model | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---:|---:|---:|---:|---:|---:|
| all | baseline | 22419 | 0.245152 | 0.683343 | 0.003280 | 0.4763 | 0.4781 |
| all | full | 22419 | 0.245170 | 0.683379 | 0.004742 | 0.4750 | 0.4781 |
| top_decile | baseline | 3006 | 0.245433 | 0.683944 | 0.006587 | 0.4773 | 0.4810 |
| top_decile | full | 3006 | 0.245283 | 0.683634 | 0.013654 | 0.4720 | 0.4810 |
| bottom_decile | baseline | 1000 | 0.240837 | 0.674629 | 0.025913 | 0.4597 | 0.4490 |
| bottom_decile | full | 1000 | 0.240847 | 0.674620 | 0.020178 | 0.4638 | 0.4490 |

Paired delta full - baseline (negative = full better):
| subset | metric | cluster | delta | 95% CI | BH q |
|---|---|---|---:|---|---:|
| all | brier | date | 0.000019 | [-0.000133, 0.000159] | 0.9990 |
| all | brier | gid | 0.000019 | [-0.000124, 0.000165] | 0.9990 |
| all | log_loss | date | 0.000036 | [-0.000275, 0.000323] | 0.9990 |
| all | log_loss | gid | 0.000036 | [-0.000259, 0.000335] | 0.9990 |
| top_decile | brier | date | -0.000150 | [-0.000632, 0.000364] | 0.9034 |
| top_decile | brier | gid | -0.000150 | [-0.000595, 0.000271] | 0.8668 |
| top_decile | log_loss | date | -0.000310 | [-0.001293, 0.000729] | 0.8980 |
| top_decile | log_loss | gid | -0.000310 | [-0.001224, 0.000550] | 0.8668 |
| bottom_decile | brier | date | 0.000010 | [-0.000640, 0.000660] | 0.9990 |
| bottom_decile | brier | gid | 0.000010 | [-0.000520, 0.000587] | 0.9990 |
| bottom_decile | log_loss | date | -0.000010 | [-0.001365, 0.001318] | 0.9990 |
| bottom_decile | log_loss | gid | -0.000010 | [-0.001123, 0.001192] | 0.9990 |

Calibration residuals (mean y - prediction; date cluster shown, gid in JSON):
| subset | residual | estimate | 95% CI | BH q |
|---|---|---:|---|---:|
| all | market_residual_y_minus_fair | -0.015144 | [-0.023037, -0.007115] | 0.0554 |
| all | full_residual_y_minus_pfull | 0.003127 | [-0.004780, 0.010957] | 0.8048 |
| top_decile | market_residual_y_minus_fair | -0.013226 | [-0.034239, 0.006585] | 0.7831 |
| top_decile | full_residual_y_minus_pfull | 0.009087 | [-0.011889, 0.028884] | 0.8048 |
| bottom_decile | market_residual_y_minus_fair | -0.028708 | [-0.061166, 0.004822] | 0.4933 |
| bottom_decile | full_residual_y_minus_pfull | -0.014795 | [-0.047123, 0.018563] | 0.8048 |

Taker ROI (date cluster; gid and maker stress in JSON):
| subset | model | n sel | ROI | 95% CI | BH q |
|---|---|---:|---:|---|---:|
| all | baseline | 0 | NA | [NA, NA] | NA |
| all | full | 0 | NA | [NA, NA] | NA |
| top_decile | baseline | 0 | NA | [NA, NA] | NA |
| top_decile | full | 0 | NA | [NA, NA] | NA |
| bottom_decile | baseline | 0 | NA | [NA, NA] | NA |
| bottom_decile | full | 0 | NA | [NA, NA] | NA |

H2 same-game co-movement lift (date cluster; gid in JSON):
| market | relation | pairs high/low | lift | 95% CI | BH q |
|---|---|---|---:|---|---:|
| ast | opp | 1908/15522 | 0.004918 | [-0.005329, 0.016541] | 0.8048 |
| ast | team | 1675/13652 | -0.004046 | [-0.013296, 0.006107] | 0.8048 |
| pts | opp | 2163/18904 | -0.003394 | [-0.010700, 0.004432] | 0.8048 |
| pts | team | 1922/16791 | -0.003268 | [-0.011479, 0.005093] | 0.8048 |
| reb | opp | 3452/16830 | 0.000151 | [-0.008490, 0.008384] | 0.9990 |
| reb | team | 3054/14927 | 0.004363 | [-0.004137, 0.013248] | 0.8048 |
| tpm | opp | 1421/14805 | -0.009281 | [-0.021246, 0.002911] | 0.7149 |
| tpm | team | 1229/12978 | 0.007901 | [-0.006439, 0.021828] | 0.8048 |

### NHL / F1 (train=3696, test=2998, gid_overlap=0, train_max=2024-04-18, test_min=2024-10-04)
- thresholds train q10=-1.7638, q90=1.8686; best C=0.05

| subset | model | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---:|---:|---:|---:|---:|---:|
| all | baseline | 2998 | 0.244153 | 0.681271 | 0.020857 | 0.4673 | 0.4767 |
| all | full | 2998 | 0.244829 | 0.682825 | 0.018219 | 0.4663 | 0.4767 |
| top_decile | baseline | 341 | 0.238955 | 0.670500 | 0.053870 | 0.4833 | 0.4487 |
| top_decile | full | 341 | 0.238746 | 0.670412 | 0.044943 | 0.4884 | 0.4487 |
| bottom_decile | baseline | 208 | 0.254149 | 0.702095 | 0.089575 | 0.4298 | 0.5000 |
| bottom_decile | full | 208 | 0.257031 | 0.708238 | 0.100940 | 0.4167 | 0.5000 |

Paired delta full - baseline (negative = full better):
| subset | metric | cluster | delta | 95% CI | BH q |
|---|---|---|---:|---|---:|
| all | brier | date | 0.000676 | [-0.000625, 0.002067] | 0.8048 |
| all | brier | gid | 0.000676 | [-0.000646, 0.002014] | 0.8048 |
| all | log_loss | date | 0.001554 | [-0.001179, 0.004455] | 0.8048 |
| all | log_loss | gid | 0.001554 | [-0.001244, 0.004327] | 0.8048 |
| top_decile | brier | date | -0.000208 | [-0.004009, 0.003732] | 0.9990 |
| top_decile | brier | gid | -0.000208 | [-0.004196, 0.003624] | 0.9990 |
| top_decile | log_loss | date | -0.000088 | [-0.008176, 0.008162] | 0.9990 |
| top_decile | log_loss | gid | -0.000088 | [-0.008400, 0.008003] | 0.9990 |
| bottom_decile | brier | date | 0.002882 | [-0.003856, 0.010244] | 0.8048 |
| bottom_decile | brier | gid | 0.002882 | [-0.004253, 0.009832] | 0.8048 |
| bottom_decile | log_loss | date | 0.006143 | [-0.008020, 0.022556] | 0.8048 |
| bottom_decile | log_loss | gid | 0.006143 | [-0.009496, 0.021413] | 0.8048 |

Calibration residuals (mean y - prediction; date cluster shown, gid in JSON):
| subset | residual | estimate | 95% CI | BH q |
|---|---|---:|---|---:|
| all | market_residual_y_minus_fair | -0.013652 | [-0.038346, 0.010558] | 0.8048 |
| all | full_residual_y_minus_pfull | 0.010331 | [-0.014609, 0.035095] | 0.8048 |
| top_decile | market_residual_y_minus_fair | -0.056890 | [-0.118489, 0.001256] | 0.4222 |
| top_decile | full_residual_y_minus_pfull | -0.039679 | [-0.102854, 0.019163] | 0.7831 |
| bottom_decile | market_residual_y_minus_fair | 0.045698 | [-0.029932, 0.129388] | 0.8048 |
| bottom_decile | full_residual_y_minus_pfull | 0.083311 | [0.006086, 0.171774] | 0.3101 |

Taker ROI (date cluster; gid and maker stress in JSON):
| subset | model | n sel | ROI | 95% CI | BH q |
|---|---|---:|---:|---|---:|
| all | baseline | 0 | NA | [NA, NA] | NA |
| all | full | 643 | -7.45% | [-15.71%, 0.01%] | 0.9990 |
| top_decile | baseline | 0 | NA | [NA, NA] | NA |
| top_decile | full | 52 | 11.95% | [-10.61%, 41.24%] | 0.7138 |
| bottom_decile | baseline | 0 | NA | [NA, NA] | NA |
| bottom_decile | full | 69 | -18.90% | [-42.96%, 6.97%] | 0.9990 |

H2 same-game co-movement lift (date cluster; gid in JSON):
| market | relation | pairs high/low | lift | 95% CI | BH q |
|---|---|---|---:|---|---:|
| points | opp | 141/5648 | 0.037845 | [0.004725, 0.106942] | 0.2023 |
| points | team | 127/5068 | -0.008372 | [-0.043949, 0.068578] | 0.9990 |
| sog | opp | 768/4242 | 0.002980 | [-0.020236, 0.025595] | 0.9990 |
| sog | team | 677/3750 | -0.004749 | [-0.029611, 0.023215] | 0.9990 |

### NHL / F2 (train=6694, test=3057, gid_overlap=0, train_max=2025-04-17, test_min=2025-10-07)
- thresholds train q10=-1.7597, q90=1.8368; best C=0.05

| subset | model | n | Brier | log-loss | ECE10 | mean p | obs rate |
|---|---|---:|---:|---:|---:|---:|---:|
| all | baseline | 3057 | 0.240157 | 0.673019 | 0.025342 | 0.4689 | 0.4531 |
| all | full | 3057 | 0.240471 | 0.673655 | 0.015772 | 0.4626 | 0.4531 |
| top_decile | baseline | 306 | 0.238403 | 0.669498 | 0.056052 | 0.4921 | 0.4379 |
| top_decile | full | 306 | 0.236575 | 0.665648 | 0.056872 | 0.4795 | 0.4379 |
| bottom_decile | baseline | 284 | 0.243754 | 0.680860 | 0.021265 | 0.4310 | 0.4472 |
| bottom_decile | full | 284 | 0.247378 | 0.688647 | 0.037145 | 0.4327 | 0.4472 |

Paired delta full - baseline (negative = full better):
| subset | metric | cluster | delta | 95% CI | BH q |
|---|---|---|---:|---|---:|
| all | brier | date | 0.000314 | [-0.000843, 0.001459] | 0.9551 |
| all | brier | gid | 0.000314 | [-0.000924, 0.001482] | 0.9555 |
| all | log_loss | date | 0.000636 | [-0.001811, 0.003024] | 0.9555 |
| all | log_loss | gid | 0.000636 | [-0.001996, 0.003112] | 0.9571 |
| top_decile | brier | date | -0.001828 | [-0.004742, 0.001191] | 0.8048 |
| top_decile | brier | gid | -0.001828 | [-0.004698, 0.001057] | 0.8048 |
| top_decile | log_loss | date | -0.003850 | [-0.009801, 0.002424] | 0.8048 |
| top_decile | log_loss | gid | -0.003850 | [-0.009805, 0.002254] | 0.8048 |
| bottom_decile | brier | date | 0.003623 | [0.000967, 0.006345] | 0.1938 |
| bottom_decile | brier | gid | 0.003623 | [0.000860, 0.006576] | 0.1762 |
| bottom_decile | log_loss | date | 0.007787 | [0.002053, 0.013601] | 0.1938 |
| bottom_decile | log_loss | gid | 0.007787 | [0.001867, 0.013958] | 0.1762 |

Calibration residuals (mean y - prediction; date cluster shown, gid in JSON):
| subset | residual | estimate | 95% CI | BH q |
|---|---|---:|---|---:|
| all | market_residual_y_minus_fair | -0.035044 | [-0.057417, -0.013417] | 0.1292 |
| all | full_residual_y_minus_pfull | -0.009586 | [-0.031542, 0.011725] | 0.8048 |
| top_decile | market_residual_y_minus_fair | -0.073306 | [-0.134047, -0.012918] | 0.2907 |
| top_decile | full_residual_y_minus_pfull | -0.041594 | [-0.101178, 0.017854] | 0.7149 |
| bottom_decile | market_residual_y_minus_fair | -0.003083 | [-0.068680, 0.063748] | 0.9990 |
| bottom_decile | full_residual_y_minus_pfull | 0.014436 | [-0.050815, 0.080603] | 0.9990 |

Taker ROI (date cluster; gid and maker stress in JSON):
| subset | model | n sel | ROI | 95% CI | BH q |
|---|---|---:|---:|---|---:|
| all | baseline | 0 | NA | [NA, NA] | NA |
| all | full | 379 | 0.43% | [-10.63%, 13.15%] | 0.8678 |
| top_decile | baseline | 0 | NA | [NA, NA] | NA |
| top_decile | full | 62 | 18.12% | [-6.70%, 40.38%] | 0.4933 |
| bottom_decile | baseline | 0 | NA | [NA, NA] | NA |
| bottom_decile | full | 16 | -33.38% | [-73.99%, 0.32%] | 0.9990 |

H2 same-game co-movement lift (date cluster; gid in JSON):
| market | relation | pairs high/low | lift | 95% CI | BH q |
|---|---|---|---:|---|---:|
| points | opp | 805/5540 | 0.013665 | [-0.014071, 0.035863] | 0.8048 |
| points | team | 753/5058 | -0.005317 | [-0.032192, 0.031948] | 0.9990 |
| sog | opp | 551/4625 | -0.005324 | [-0.019848, 0.009613] | 0.8704 |
| sog | team | 510/4168 | 0.007298 | [-0.024283, 0.044661] | 0.9990 |

## F3 zero-refit sanity (NBA Dec-2026 forward real ask)
- Rows evaluated=5105 / forward NBA rows=7160; gids=78; dates 2026-12-01..2026-12-16.
- Note: NBA names mapped to frozen end-2025-26 archetypes; opponent parsed from gid codes; F2-trained baseline/full applied zero-refit; stale ~9-month archetype snapshot.
| model | n | Brier | log-loss | mean p | obs rate |
|---|---:|---:|---:|---:|---:|
| baseline | 5105 | 0.139784 | 0.451964 | 0.8529 | 0.8241 |
| full | 5105 | 0.139926 | 0.452533 | 0.8531 | 0.8241 |

| type | metric | cluster | estimate | 95% CI | BH q |
|---|---|---|---:|---|---:|
| delta | brier | date | 0.000143 | [0.000048, 0.000250] | 0.1938 |
| delta | brier | gid | 0.000143 | [-0.000014, 0.000298] | 0.4933 |
| delta | log_loss | date | 0.000569 | [0.000060, 0.001155] | 0.2964 |
| delta | log_loss | gid | 0.000569 | [-0.000053, 0.001195] | 0.4933 |
| ROI taker | n_sel=3804 | date | -2.69% | [-4.30%, -0.79%] | 0.9990 |
| ROI taker | n_sel=3804 | gid | -2.69% | [-4.18%, -1.10%] | 0.9990 |
| ROI maker_stress | n_sel=4167 | date | -2.49% | [-3.99%, -0.63%] | 0.9990 |
| ROI maker_stress | n_sel=4167 | gid | -2.49% | [-3.88%, -1.06%] | 0.9990 |

## Gates detail
- EDGE cells: []
- DEPLOYABLE FIX cells: []

## Why it missed / Next hypothesis
- **Why it missed:** Coarse box-score archetype mismatch is already mostly absorbed by the no-vig market fair; adding it to a logistic residual model does not deliver consistent OOS Brier/log-loss gains, and the ask overround plus taker fee requires a multi-point edge that these matchups do not supply. Extreme top/bottom mismatch deciles show no stable positive post-fee ROI in both folds, and H2 same-game co-movement lifts do not survive full-family BH correction.
- **Next hypothesis:** Test exogenous, lineup-confirmed physicality shocks (e.g., opposing starting center ruled out, rim-protection replacement) and player-tracking/shot-chart defensive matchup metrics instead of box-score allowances; and price same-game correlation directly in joint ticket/parlay distributions rather than single-leg residual shifts.

## Artifacts
- `fbq319_player_physicality_archetype_matchup_correlation_shifts.py`, `fbq319_player_physicality_archetype_matchup_correlation_shifts.json`, `fbq319_player_physicality_archetype_matchup_correlation_shifts.md`; no raw prediction dumps retained; no SQLite opened; no live APIs/bets/secrets; no git push.
