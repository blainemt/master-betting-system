# XRES-035: Blind Internal Prediction-Market Sub-Model Ensemble

**Pillar:** ml_methods_equations  
**Generated:** 2026-12-25T08:07:31Z  **Runtime:** 9.5s  
**Verdict:** `NO_EDGE` (scope: probabilistic skill, not a betting ROI/EDGE claim)

## Data and hygiene
- Uses existing derived scored-leg parquet files only; no database is opened or modified.
- NHL/NFL/NCAAB: `fs_parlay_scored_*`, side=YES only (NO rows are mirrored twins), 2024-25 dev + 2025-26 held-out; 14 sub-models + market fair = 15 sub-models (NCAAB 2025-26: 7 unique + market fair = 8).
- NBA: `fbq002_oos_NBA_YES` 6 sub-models (p_market, p_raw, 4 inverted tail/miss models), 2024-25/2025-26 high-probability subset.
- Strict chronological walk-forward: weights for slate date `d` use only outcomes strictly before `d`.
- Guardrails: ROI is taker-at-ask on real-vig rows only (ask > fair, price_source consensus_main/book_contract); zero-vig `translated_main_fair` / `fair == ask` rows are excluded; no maker fill/ROI claim; no EDGE=True ROI claim.

## Tuning (2024-25 dev season, NHL/NFL/NBA pooled mean-sport Brier)
- Grid size: 84 configs. Equal-weight linear mean-sport Brier: 0.19427
- Selected config: `{"method": "hedge", "space": "linear", "eta": 1.0, "w_min": 0.0, "rebirth": 0.0}`

| rank | method | space | eta/f | W_min | rebirth | mean sport Brier | mean sport log-loss |
|---|---|---|---|---|---|---|---|
| 1 | hedge | linear | 1.0 | 0.0 | 0.0 | 0.19242 | 0.56003 |
| 2 | hedge | logit | 1.0 | 0.0 | 0.0 | 0.19244 | 0.56009 |
| 3 | hedge | linear | 0.5 | 0.0 | 0.0 | 0.19315 | 0.56147 |
| 4 | hedge | logit | 0.5 | 0.0 | 0.0 | 0.19319 | 0.56155 |
| 5 | hedge | linear | 0.25 | 0.0 | 0.0 | 0.19362 | 0.56246 |
| 6 | hedge | logit | 0.25 | 0.0 | 0.0 | 0.19373 | 0.56272 |
| 7 | hedge | linear | 0.25 | 0.0 | 0.01 | 0.19375 | 0.56273 |
| 8 | hedge | linear | 1.0 | 0.05 | 0.01 | 0.19376 | 0.56279 |
| 9 | hedge | linear | 1.0 | 0.05 | 0.0 | 0.19378 | 0.56283 |
| 10 | hedge | logit | 0.25 | 0.0 | 0.01 | 0.19386 | 0.56299 |

Best config per rule family (2024-25 dev):
| family | config | mean sport Brier | mean sport log-loss |
|---|---|---|---|
| hedge_best | `{"method": "hedge", "space": "linear", "eta": 1.0, "w_min": 0.0, "rebirth": 0.0}` | 0.19242 | 0.56003 |
| kelly_best | `{"method": "kelly", "space": "linear", "f": 0.5, "w_min": 0.15, "rebirth": 0.01}` | 0.19444 | 0.56427 |
| hedge_with_floor_or_rebirth | `{"method": "hedge", "space": "linear", "eta": 0.25, "w_min": 0.0, "rebirth": 0.01}` | 0.19375 | 0.56273 |
| kelly_with_floor | `{"method": "kelly", "space": "linear", "f": 0.5, "w_min": 0.15, "rebirth": 0.01}` | 0.19444 | 0.56427 |
| linear_best | `{"method": "hedge", "space": "linear", "eta": 1.0, "w_min": 0.0, "rebirth": 0.0}` | 0.19242 | 0.56003 |
| logit_best | `{"method": "hedge", "space": "logit", "eta": 1.0, "w_min": 0.0, "rebirth": 0.0}` | 0.19244 | 0.56009 |

## OOS probabilistic metrics (2025-26 held-out)

### Pooled across sports
| method | n | Brier | log-loss | ECE | accuracy |
|---|---|---|---|---|---|
| dynamic_blind_market_ensemble | 61730 | 0.16140 | 0.48621 | 0.00833 | 0.7383 |
| equal_weight_linear | 61730 | 0.16190 | 0.48750 | 0.02099 | 0.7383 |
| equal_weight_logit | 61730 | 0.16197 | 0.48742 | 0.01901 | 0.7381 |
| static_logistic_meta_blend | 61730 | 0.16134 | 0.48593 | 0.00818 | 0.7398 |
| best_single_prior_selected | 61730 | 0.16144 | 0.48628 | 0.00885 | 0.7377 |
| best_single_in_sample_oracle | 61730 | 0.16098 | 0.48501 | 0.00792 | 0.7391 |
| market_consensus_reference | 61730 | 0.16312 | 0.49055 | 0.01429 | 0.7284 |

### Per sport, Brier (2025-26 held-out)
| sport | n | dynamic | equal-weight linear | static logistic | best prior single | market |
|---|---|---|---|---|---|---|
| NHL | 3093 | 0.24094 | 0.24292 | 0.24122 | 0.24094 | 0.24094 |
| NFL | 14584 | 0.24139 | 0.24177 | 0.24122 | 0.24139 | 0.24767 |
| NCAAB | 11863 | 0.23039 | 0.23173 | 0.23038 | 0.23064 | 0.23050 |
| NBA | 32190 | 0.09209 | 0.09220 | 0.09203 | 0.09208 | 0.09250 |

### Per sport, log-loss (2025-26 held-out)
| sport | n | dynamic | equal-weight linear | static logistic | best prior single | market |
|---|---|---|---|---|---|---|
| NHL | 3093 | 0.67469 | 0.67881 | 0.67533 | 0.67469 | 0.67469 |
| NFL | 14584 | 0.67545 | 0.67603 | 0.67499 | 0.67545 | 0.68844 |
| NCAAB | 11863 | 0.64863 | 0.65303 | 0.64861 | 0.64903 | 0.64893 |
| NBA | 32190 | 0.32250 | 0.32270 | 0.32214 | 0.32249 | 0.32483 |

### Multi-season OOS (2024-25 last-70% + 2025-26 held-out) pooled Brier / log-loss
| method | n | Brier | log-loss | ECE | accuracy |
|---|---|---|---|---|---|
| dynamic_blind_market_ensemble | 97575 | 0.15354 | 0.46790 | 0.00850 | 0.7580 |
| equal_weight_linear | 97575 | 0.15436 | 0.46973 | 0.01757 | 0.7564 |
| equal_weight_logit | 97575 | 0.15444 | 0.46973 | 0.01548 | 0.7562 |
| static_logistic_meta_blend | 97575 | 0.15398 | 0.46883 | 0.00735 | 0.7584 |
| best_single_prior_selected | 97575 | 0.15361 | 0.46807 | 0.00897 | 0.7576 |
| best_single_in_sample_oracle | 97575 | 0.15323 | 0.46698 | 0.00840 | 0.7585 |
| market_consensus_reference | 97575 | 0.15524 | 0.47222 | 0.01245 | 0.7486 |

## Deltas vs baselines (2025-26 held-out, pooled, ensemble minus baseline; negative is better)
| baseline | ΔBrier | Δlog-loss | ΔECE |
|---|---|---|---|
| equal_weight_linear | -0.000502 | -0.001288 | -0.012657 |
| equal_weight_logit | -0.000570 | -0.001209 | -0.010676 |
| static_logistic_meta_blend | 0.000061 | 0.000274 | 0.000157 |
| best_single_prior_selected | -0.000042 | -0.000067 | -0.000517 |
| best_single_in_sample_oracle | 0.000419 | 0.001201 | 0.000413 |

## Statistical tests (2025-26 held-out, pooled; DM HAC + paired cluster bootstrap)
| baseline | metric | Δ | p_DM | q_Holm | q_BH | p_boot | boot CI |
|---|---|---|---|---|---|---|---|
| equal_weight_linear | brier | -0.000502 | 0.6083 | 1.0000 | 0.7766 | 0.1242 | [-0.001122, 0.000143] |
| equal_weight_logit | brier | -0.000570 | 0.6990 | 1.0000 | 0.7766 | 0.1159 | [-0.001259, 0.000161] |
| static_logistic_meta_blend | brier | 0.000061 | 0.1110 | 1.0000 | 0.4110 | 0.6171 | [-0.000172, 0.000306] |
| best_single_prior_selected | brier | -0.000042 | 0.3412 | 1.0000 | 0.5706 | 0.1093 | [-0.000097, 0.000007] |
| best_single_in_sample_oracle | brier | 0.000419 | 0.1093 | 1.0000 | 0.4110 | 0.0720 | [-0.000009, 0.000896] |
| equal_weight_linear | logloss | -0.001288 | 0.3561 | 1.0000 | 0.5744 | 0.0649 | [-0.002568, 0.000115] |
| equal_weight_logit | logloss | -0.001209 | 0.6409 | 1.0000 | 0.7766 | 0.1164 | [-0.002654, 0.000297] |
| static_logistic_meta_blend | logloss | 0.000274 | 0.0588 | 1.0000 | 0.4110 | 0.3198 | [-0.000228, 0.000863] |
| best_single_prior_selected | logloss | -0.000067 | 0.6934 | 1.0000 | 0.7766 | 0.4191 | [-0.000234, 0.000091] |
| best_single_in_sample_oracle | logloss | 0.001201 | 0.0687 | 1.0000 | 0.4110 | 0.0207 | [0.000244, 0.002248] |

Full multiplicity-adjusted test table (all segments) is in the JSON summary (`statistical_tests.heldout_2526`, `pooled_oos`, `dev_2425`).

## Post-fee ROI (real-vig taker at ask; select p_hat > ask; fee=0.07*ask*(1-ask))
Guardrail: zero-vig translated_main_fair rows excluded; maker claims not made; no EDGE claim. NBA ROI is not reported: `fbq002_oos_NBA_YES` has no ask price, and its key-level join to `fs_parlay_legs` consensus_main is probability-inconsistent (p_market~0.95 vs joined fair~0.40); including it would create a false +73% ROI. NHL/NFL/NCAAB ROI uses book-contract asks with positive vig (ask > fair), not real Kalshi asks.

| segment | sport | method | bets | hit rate | avg ask | ROI % | 95% cluster CI |
|---|---|---|---|---|---|---|---|
| heldout_2526 | NHL | dynamic_blind_market_ensemble | 0 | n/a | n/a | n/a | [n/a, n/a] |
| heldout_2526 | NHL | equal_weight_linear | 740 | 0.4203 | 0.4785 | -15.71 |  |
| heldout_2526 | NHL | static_logistic_meta_blend | 196 | 0.3469 | 0.4280 | -22.87 |  |
| heldout_2526 | NHL | best_single_prior_selected | 0 | n/a | n/a | n/a |  |
| heldout_2526 | NFL | dynamic_blind_market_ensemble | 4573 | 0.5408 | 0.5281 | -0.88 | [-5.47, 4.16] |
| heldout_2526 | NFL | equal_weight_linear | 6522 | 0.5236 | 0.5249 | -3.55 |  |
| heldout_2526 | NFL | static_logistic_meta_blend | 5037 | 0.5315 | 0.5297 | -2.94 |  |
| heldout_2526 | NFL | best_single_prior_selected | 4573 | 0.5408 | 0.5281 | -0.88 |  |
| heldout_2526 | NCAAB | dynamic_blind_market_ensemble | 754 | 0.6525 | 0.6774 | -5.73 | [-10.32, -1.44] |
| heldout_2526 | NCAAB | equal_weight_linear | 5003 | 0.5149 | 0.5340 | -6.82 |  |
| heldout_2526 | NCAAB | static_logistic_meta_blend | 2345 | 0.6085 | 0.6301 | -5.87 |  |
| heldout_2526 | NCAAB | best_single_prior_selected | 0 | n/a | n/a | n/a |  |
| heldout_2526 | NBA | dynamic_blind_market_ensemble | 0 | n/a | n/a | n/a | [n/a, n/a] |
| heldout_2526 | NBA | equal_weight_linear | 0 | n/a | n/a | n/a |  |
| heldout_2526 | NBA | static_logistic_meta_blend | 0 | n/a | n/a | n/a |  |
| heldout_2526 | NBA | best_single_prior_selected | 0 | n/a | n/a | n/a |  |
| heldout_2526 | POOLED | dynamic | 5327 | 0.5566 | 0.5493 | -1.73 | [-6.07, 2.23] |
| pooled_oos | NHL | dynamic_blind_market_ensemble | 45 | 0.4222 | 0.4794 | -15.47 | [-35.62, 14.03] |
| pooled_oos | NHL | equal_weight_linear | 1479 | 0.4388 | 0.4888 | -13.69 |  |
| pooled_oos | NHL | static_logistic_meta_blend | 728 | 0.4217 | 0.4568 | -11.37 |  |
| pooled_oos | NHL | best_single_prior_selected | 0 | n/a | n/a | n/a |  |
| pooled_oos | NFL | dynamic_blind_market_ensemble | 7749 | 0.5407 | 0.5179 | 1.11 | [-2.28, 4.74] |
| pooled_oos | NFL | equal_weight_linear | 10610 | 0.5137 | 0.5165 | -3.88 |  |
| pooled_oos | NFL | static_logistic_meta_blend | 8559 | 0.5249 | 0.5206 | -2.45 |  |
| pooled_oos | NFL | best_single_prior_selected | 7749 | 0.5407 | 0.5179 | 1.11 |  |
| pooled_oos | NCAAB | dynamic_blind_market_ensemble | 754 | 0.6525 | 0.6774 | -5.73 | [-10.32, -1.44] |
| pooled_oos | NCAAB | equal_weight_linear | 5003 | 0.5149 | 0.5340 | -6.82 |  |
| pooled_oos | NCAAB | static_logistic_meta_blend | 2345 | 0.6085 | 0.6301 | -5.87 |  |
| pooled_oos | NCAAB | best_single_prior_selected | 0 | n/a | n/a | n/a |  |
| pooled_oos | NBA | dynamic_blind_market_ensemble | 0 | n/a | n/a | n/a | [n/a, n/a] |
| pooled_oos | NBA | equal_weight_linear | 0 | n/a | n/a | n/a |  |
| pooled_oos | NBA | static_logistic_meta_blend | 0 | n/a | n/a | n/a |  |
| pooled_oos | NBA | best_single_prior_selected | 0 | n/a | n/a | n/a |  |
| pooled_oos | POOLED | dynamic | 8548 | 0.5500 | 0.5317 | 0.26 | [-2.85, 3.41] |

## Poison-leg isolation test (2025-26 held-out, pooled)
- High-conviction baseline definition: equal-weight top-quartile |p_eq-0.5| >= 0.1612. Wealthy agreement requires dynamic weighted disagreement SD <= 0.0500.
| group | n | hit rate | bust rate | Brier | mean disagreement SD |
|---|---|---|---|---|---|
| Dynamic high-conviction + wealthy agreement | 15433 | 0.9294 | 0.0706 | 0.06240 | 0.0012 |
| Equal-weight high-conviction consensus | 15433 | 0.9292 | 0.0708 | 0.12836 | 0.2070 |
| Dynamic ensemble on same high-conviction rows | 15433 | 0.9294 | 0.0706 | 0.06240 | 0.0012 |
| Equal-weight high-conviction high disagreement | 3859 | 0.9746 | 0.0254 | 0.10661 | 0.2309 |
| Dynamic ensemble on same high-disagreement rows | 3859 | 0.9738 | 0.0262 | 0.02515 | 0.0007 |
| Equal-weight high-conviction low disagreement | 3859 | 0.8572 | 0.1428 | 0.15574 | 0.1682 |

- Hit-rate diff (dynamic agreement subset - equal-weight consensus): 0.0002, 95% cluster CI [-0.0009, 0.0014], p_boot=0.7301; supported=False.
- Same high-conviction rows: hit-rate diff (dynamic - equal-weight) 0.0002 (p_boot=0.7301); Brier diff -0.06596 (p_boot=0.0000).
- Same high-disagreement rows: hit-rate diff (dynamic - equal-weight) -0.0008 (p_boot=0.1563).
- Equal-weight low-disagreement vs high-disagreement hit-rate diff: -0.1174, (p_boot=0.0000).

## Sub-model bankruptcy timeline and surviving weights
### NHL — 15 sub-models, 14 hit floor at least once, 1 with final weight > 1e-6, effective N final = 1.00
| sub-model | first bankruptcy date | days at floor | min rel wealth | final weight | weight end 24-25 | weight end 25-26 |
|---|---|---|---|---|---|---|
| prior | 2025-01-24 | 131 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| param | 2025-02-03 | 126 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| logit | 2025-03-12 | 112 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| xgb_tail | 2025-01-26 | 130 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| lgbm_tail | 2024-11-22 | 162 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_xgb_tail | 2025-01-26 | 130 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_lgbm_tail | 2024-11-22 | 162 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| xgb_count | 2025-01-23 | 132 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| lgbm_count | 2025-01-23 | 132 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_xgb_count | 2025-01-26 | 130 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_lgbm_count | 2025-01-26 | 130 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| logit_resid | 2026-01-14 | 24 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| xgb_resid | 2025-01-23 | 132 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| lgbm_resid | 2024-11-16 | 166 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| market_fair | never | 0 | 0.0095 | 1.0000 | 1.0000 | 1.0000 |

### NFL — 15 sub-models, 14 hit floor at least once, 1 with final weight > 1e-6, effective N final = 1.00
| sub-model | first bankruptcy date | days at floor | min rel wealth | final weight | weight end 24-25 | weight end 25-26 |
|---|---|---|---|---|---|---|
| prior | 2024-09-05 | 99 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| param | 2024-09-06 | 98 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| logit | 2024-09-29 | 90 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| xgb_tail | 2024-09-29 | 90 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| lgbm_tail | 2024-09-29 | 90 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_xgb_tail | 2024-09-29 | 90 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_lgbm_tail | 2024-09-19 | 93 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| xgb_count | 2024-09-08 | 97 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| lgbm_count | 2024-09-08 | 97 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_xgb_count | 2024-09-08 | 97 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_lgbm_count | 2024-09-08 | 97 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| logit_resid | never | 0 | 0.0000 | 1.0000 | 1.0000 | 1.0000 |
| xgb_resid | 2024-09-29 | 90 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| lgbm_resid | 2024-09-23 | 91 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| market_fair | 2024-10-06 | 87 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |

### NCAAB — 8 sub-models, 4 hit floor at least once, 4 with final weight > 1e-6, effective N final = 1.01
| sub-model | first bankruptcy date | days at floor | min rel wealth | final weight | weight end 24-25 | weight end 25-26 |
|---|---|---|---|---|---|---|
| prior | 2025-11-03 | 147 | 0.0000 | 0.0000 | n/a | 0.0000 |
| logit | 2025-11-03 | 147 | 0.0000 | 0.0000 | n/a | 0.0000 |
| xgb_tail | 2025-11-07 | 143 | 0.0000 | 0.0000 | n/a | 0.0000 |
| lgbm_tail | 2025-11-07 | 143 | 0.0000 | 0.0000 | n/a | 0.0000 |
| logit_resid | never | 0 | 0.0040 | 0.0049 | n/a | 0.0049 |
| xgb_resid | never | 0 | 0.0000 | 0.9947 | n/a | 0.9947 |
| lgbm_resid | never | 0 | 0.0000 | 0.0000 | n/a | 0.0000 |
| market_fair | never | 0 | 0.0004 | 0.0004 | n/a | 0.0004 |

### NBA — 6 sub-models, 5 hit floor at least once, 2 with final weight > 1e-6, effective N final = 1.70
| sub-model | first bankruptcy date | days at floor | min rel wealth | final weight | weight end 24-25 | weight end 25-26 |
|---|---|---|---|---|---|---|
| market_model | 2024-11-15 | 300 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| raw_component | 2024-10-28 | 317 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_lgb_tail | 2025-03-24 | 152 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| mono_xgb_tail | 2026-01-10 | 37 | 0.0000 | 0.0000 | 0.0103 | 0.0000 |
| unconstrained_lgb | 2025-04-03 | 22 | 0.0000 | 0.2908 | 0.0000 | 0.2908 |
| logistic_offset | never | 0 | 0.0000 | 0.7092 | 0.9897 | 0.7092 |

## Verdict and caveats
- Verdict: `NO_EDGE`.
- Held-out pooled improvement vs equal-weight and static meta-blend: False; sports improving vs both: 1/4; Holm-significant improvement: False.
- Tuned Hedge eta=1, W_min=0 collapses toward a single sub-model: final effective N = {'NHL': 1.0, 'NFL': 1.0, 'NCAAB': 1.011, 'NBA': 1.702}. It beats equal-weight (ΔBrier -0.00050, Δlogloss -0.00129) but is slightly worse than the static logistic meta-blend (ΔBrier +0.00006, Δlogloss +0.00027), so the strict verdict is NO_EDGE.
- This study evaluates probabilistic aggregation skill (Brier/log-loss/ECE) on existing derived scored legs. It is not a live-trading ROI claim; real Kalshi ask/fill modeling is out of scope and maker fills were not simulated.
