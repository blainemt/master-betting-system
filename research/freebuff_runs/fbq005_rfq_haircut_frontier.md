# FBQ-005: RFQ haircut prediction and ticket-splitting vs single-parlay EV frontier

Read-only research on `data/real_kalshi_combos.jsonl` and existing derived files in `research/freebuff_runs/`. No database, recorder, live process, model, API, or credential was opened or modified. All scripts and outputs are in `research/freebuff_runs/`. Generated 2026-12-16.

## Bottom line (counterarguments first, then verdict)

**Counterarguments and what could overturn this result**
- **Small, unbalanced OOS sample.** Only 130 fit-eligible fills through Dec 8 (Nov 28-29 excluded) and 51 OOS fills on only 5 dates (Dec 9, 10, 11, 12, 16). Game-clustered and date-clustered 95% CIs for OOS R2 remain wide and include negative values. Date-clustered CIs have only 5 clusters and are especially unstable.
- **Pre-rule fit vs post-rule test.** All fit-eligible fills are pre-rule; all Dec 9-16 OOS fills are post-rule (0.85 requote rule from Dec 9 01:10 PT). The post-rule fills improved, so the models have negative log bias on test (they predict worse haircuts than realized). This also means the simulation haircut buckets trained on pre-rule fills may overstate the single-vs-staged gap relative to Dec 9-16: in test, >=1000x median fill/fair rose from 0.200 (train) to 0.276, while <25x median fell slightly from 0.959 to 0.921.
- **Model ranking is not stable.** Ridge OLS failed OOS (R2 -0.160, MAE log 0.686). Spline GAM was positive (R2 0.536) and LightGBM was positive (R2 0.448), but when legacy Oct/Nov fills were excluded from training, only Spline stayed positive (R2 0.355; LightGBM -0.746, Ridge -0.613). The Nov 28-29 holdout is worse than a constant for all models (Spline R2 -0.357, LightGBM -0.877, Ridge -2.907).
- **Simulation is a conditional counterfactual, not live evidence.** It uses bucket-median pre-fee haircuts, assumes independent stages, additive per-leg edge, stationary bucket pass rates, and exact Kalshi fee formula without cent rounding. No split-ticket RFQ quotes were observed. Rolling across slates adds execution/opportunity risk not in the model.
- **Realized ROI is almost uninformative about edge.** 145 of 210 fills have settled outcomes and only **1 won**. The ticket-level sample is almost all losses; stake-weighted realized ROI is -99.0% ($1.89 paid on $192.45 staked). The fee-adjusted ROI formula is reported for discipline, but it mainly reflects the near-zero hit rate of long combos, not execution quality.
- **Residual confounding and missingness.** 172/210 fills lack quote-round count, 43 lack time-to-first-tip, 6 lack leg metadata (4 Nov 28-29, 2 train), and 14 lack leg side info. Leg metadata for legacy Oct/Nov fills uses heterogeneous `legs_file` schemas. One 10-leg Nov 27 fill has an extreme fill/fair of 7.09 (posted 219.7x, fill all-in 1557.5x); it is kept in modeling/evaluation and winsorized at 1.20 for gate conditional means.

**Verdict and confidence**
- **Haircut is predictable from ticket shape, with moderate confidence.** The clearest, consistent signal is posted target multiple: higher `log(posted_mult)` sharply lowers fill/fair. The best OOS model is **Spline GAM**: R2 **0.536** (game-cluster 95% CI [-0.377, 0.727]; date-cluster [-9.594, 0.752]), MAE(log) **0.434** (game CI [0.334, 0.546]; date CI [0.319, 0.582]), calibration slope 0.896, mean log bias -0.243 (predicts worse fills than realized post-rule). LightGBM: R2 0.448, MAE(log) 0.485. Ridge: R2 -0.160, MAE(log) 0.686. **Confidence: LOW-MODERATE** for OOS prediction.
- **Staged small tickets beat single long combos in simulated EV for 100x-1000x effective targets across 0-3pp per-leg edge, with LOW confidence (conditional simulation).** The exact target-multiple crossover is non-monotone: for 2-stage, single is better below **23.41x**, staged is better **23.41x-547.93x**, single is better again **547.93x-622.07x** (2nd-stage posted crosses 25x into the 25-100x haircut bucket while single is still in 300-1000x), and staged is better above **622.07x** (the upper root shifts to **593.88x** at +3pp edge). For 3-stage, single is better below **23.41x** and staged is better above **23.41x** through 1000x. There is **no leg-edge crossover** in 0-20pp where single overtakes staged in EV; staged-minus-single EV grows with edge (staged uses more total legs in these bucket shapes). Per-stage log-growth also favors staged in 0-3pp (first crossover at ~17-20pp edge, outside plausible range).
- **Hard fill/fair gates are only useful at low edge / negative expected value.** In simulation, gate EV beats ungated EV at 0pp edge but the crossover is only **0.39-0.59pp** for staged 2/3 (except 1000x 2-stage at 2.09-2.51pp) and **2.11-2.74pp** for single (100-500x targets); above those edges the gate reduces EV by rejecting profitable fills. Single 1000x is **infeasible** under any train-derived gate (zero train >=1000x fills passed 0.80/0.85/0.90), while staged 3x<25x passes 21-38% and remains feasible.

## 1. Data extraction and chronological split

- Extracted **210 unique real fills** from `data/real_kalshi_combos.jsonl` with valid posted/ask product and filled multiple. Match against existing `rfq_fills.csv`: 165 order_ids matched, median absolute fill/fair difference **2.17e-6** (max 0.00285).
- Cohorts: **train_pre_dec09 = 130** fills (dates Oct 21-Nov 22 legacy + Nov 25-27, Nov 30, Dec 1-4, Dec 8; Nov 28-29 excluded), **test_dec09_16 = 51** fills (Dec 9, 10, 11, 12, 16), **nov2829_holdout = 29** fills (Nov 28: 14, Nov 29: 15), labeled separately and **never used in fitting, tuning, imputation, or bucket estimation**.
- Legs source: inline JSONL legs 135, `legs_file` 69, none 6.
- Missingness in feature inputs: `quote_rounds` 172/210 missing, `time_to_first_tip_min` 43/210, `side_yes_share` 14/210, shape fields (`n_games`, `max_legs_per_game`, `n_sports`, sport shares) 6/210. Train medians are used for imputation, with missingness indicator flags included as model features.
- Definitions: `posted_mult = posted_mult` if present else `1/prod_ask`. All-in multiple = contracts / all-in stake (reconciles with `filled_allin_mult`, `multiplier`, and fee-inclusive fill). `fill_fair = allin_mult / posted_mult`; `fill_fair_prefee = (1/fill_price) / posted_mult`. Fee identity verified on train: `fill_fair = fill_fair_prefee / (1 + 0.07*(1-a))`, `a=(1/P)/fill_fair_prefee`, median error 1.7e-5.

## 2. Model method

- Target: `log(fill_fair)`. Strict chronological split: fit/tune through Dec 8 (excluding Nov 28-29), score Dec 9-16 OOS; Nov 28-29 scored separately only. Hyperparameters chosen by leave-one-date-out CV within the train set only.
- Features: `n_legs`, `log(posted_mult)`, `n_games`, `max_legs_per_game`, `n_sports`, sport shares (`share_nhl`, `share_ncaab`, `share_nfl` relative to NBA reference to avoid exact collinearity; other-sport share is also in the reference), `side_yes_share`, `log(1+time_to_first_tip_min)` (clipped 0-4320), `log(1+quote_rounds)`, plus missingness flags (`quote_missing`, `ttt_missing`, `side_missing`, `shape_missing`).
- Models: (1) **Ridge OLS** standardized; (2) **Spline GAM** (quantile spline basis degree 2 on continuous features + ridge penalty); (3) **LightGBM** (regularized shallow trees). Tuned parameters: Ridge alpha=10.0; Spline n_knots=3, alpha=0.1; LightGBM n_estimators=250, num_leaves=3, min_child_samples=5, learning_rate=0.03, reg_lambda=1.0.
- CIs: 95% percentile bootstrap (2,000 resamples) clustered by slate date and by primary game key (the game with the most legs in the ticket; fallback fill key). Calibration: OLS slope of actual log fill/fair on predicted; binned predicted-quartile calibration is in `fbq005_calibration.csv`.
- Multiplicity: Benjamini-Hochberg and Holm adjusted p-values over the 15 feature tests (date-clustered OLS) and over 8 rule/median tests, reported in `fbq005_feature_multiplicity.csv` and `fbq005_rule_multiplicity.csv`.

## 3. OOS model results

### 3.1 Dec 9-16 OOS (51 fills, 5 dates)
| model | R2 | R2 game-cluster 95% CI | R2 date-cluster 95% CI | MAE log | MAE log game CI | MAE log date CI | bias log | cal slope | Spearman | MAE fill/fair |
|---|---:|---|---|---:|---|---|---:|---:|---:|---:|
| ridge_ols | -0.160 | [-3.976, 0.414] | [-23.880, 0.313] | 0.686 | [0.533, 0.864] | [0.536, 0.885] | -0.475 | 0.573 | 0.637 | 0.298 |
| spline_gam | 0.536 | [-0.377, 0.727] | [-9.594, 0.752] | 0.434 | [0.334, 0.546] | [0.319, 0.582] | -0.243 | 0.896 | 0.675 | 0.222 |
| lightgbm | 0.448 | [-1.334, 0.718] | [-4.984, 0.637] | 0.485 | [0.388, 0.595] | [0.329, 0.563] | -0.380 | 0.808 | 0.777 | 0.226 |
| posted_only_ols | 0.270 | [-1.360, 0.590] | [-25.042, 0.673] | 0.563 | [0.446, 0.718] | [0.362, 0.874] | -0.174 | 0.684 | 0.598 | 0.318 |
| constant_train_median | -0.007 | [-0.193, -0.000] | [-7.133, -0.001] | 0.503 | [0.347, 0.669] | [0.446, 0.540] | 0.064 | n/a | n/a | 0.246 |

Spline test calibration: mean predicted fill/fair 0.516 vs true mean 0.665 (ratio 0.775); median predicted 0.480 vs true median 0.700. The model is directionally useful (Spearman 0.675) but conservative on level: it predicts worse haircuts than Dec 9-16 realized (bias -0.243 log).

**Calibration bins, Spline GAM, test Dec 9-16**
| predicted quartile | n | mean pred fill/fair | median pred | mean true fill/fair | median true | mean log bias |
|---|---:|---:|---:|---:|---:|---:|
| (0.0183, 0.331] | 13 | 0.221 | 0.262 | 0.371 | 0.365 | -0.323 |
| (0.331, 0.48] | 13 | 0.400 | 0.386 | 0.637 | 0.644 | -0.350 |
| (0.48, 0.66] | 12 | 0.573 | 0.573 | 0.790 | 0.796 | -0.295 |
| (0.66, 1.308] | 13 | 0.874 | 0.780 | 0.873 | 0.909 | -0.007 |

### 3.2 Nov 28-29 holdout (29 fills, 2 dates; never fitted)
| model | R2 | R2 game CI | MAE log | MAE log game CI | bias log | cal slope | Spearman |
|---|---:|---|---:|---|---:|---:|---:|
| ridge_ols | -2.907 | [-7.639, -1.028] | 0.661 | [0.485, 0.847] | -0.412 | -0.002 | -0.193 |
| spline_gam | -0.357 | [-1.667, 0.192] | 0.394 | [0.316, 0.487] | -0.091 | 0.321 | 0.155 |
| lightgbm | -0.877 | [-3.068, 0.019] | 0.457 | [0.342, 0.568] | -0.039 | 0.184 | 0.305 |
| posted_only_ols | -1.679 | [-5.010, -0.352] | 0.532 | [0.368, 0.697] | -0.426 | 0.346 | 0.308 |
| constant_train_median | -0.638 | [-2.066, -0.130] | 0.408 | [0.290, 0.550] | 0.314 | 0.796 | n/a |

Nov 28-29 was a batch of high-multiple early alt parlays (median posted 1632x, median fill/fair 0.441). All models fail to beat a constant there; this cohort is a stress test, not evidence of a deployable predictor.

### 3.3 Train LODO CV and sensitivity
| fit | Ridge R2 | Spline R2 | LightGBM R2 | notes |
|---|---:|---:|---:|---|
| full train (n=130, LODO dates) | 0.560 | 0.672 | 0.616 | CV within train only |
| exclude legacy < Nov 25 & in-game (n=90), fixed params | -0.613 | 0.355 | -0.746 | test OOS R2 |
| winsorized target Ridge (1-99%) | 0.086 | n/a | n/a | test OOS R2 (MAE 0.616) |

Paired OOS absolute-log-error differences (positive = first model worse): Spline minus LightGBM = -0.057 (game-cluster 95% CI [-0.165, 0.053]; date-cluster [-0.139, 0.142]), so Spline vs LightGBM difference is not significant. Ridge minus Spline = +0.249 (game CI [0.117, 0.394]; date CI [0.170, 0.309]), a significant Ridge degradation in this sample.

## 4. What drives the RFQ haircut, and which knobs buy payout cheaply

### 4.1 Train linear inference (standardized coefficients; date-clustered and game-clustered SE)
| feature | Ridge std coef | OLS coef (std) | date p | date BH | date Holm | game p | game BH |
|---|---:|---:|---:|---:|---:|---:|---:|
| log_posted | -0.561 | -0.557 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| n_games | 0.401 | 0.717 | 0.000 | 0.001 | 0.001 | 0.000 | 0.002 |
| n_legs | -0.496 | -0.800 | 0.003 | 0.013 | 0.034 | 0.000 | 0.002 |
| log_quotes | -0.145 | -0.195 | 0.014 | 0.053 | 0.171 | 0.008 | 0.029 |
| shape_missing | 0.074 | 0.107 | 0.020 | 0.061 | 0.223 | 0.270 | 0.506 |
| share_nfl | -0.074 | -0.087 | 0.119 | 0.285 | 1.000 | 0.146 | 0.365 |
| n_sports | -0.059 | -0.118 | 0.133 | 0.285 | 1.000 | 0.217 | 0.465 |
| side_yes_share | 0.146 | 0.184 | 0.178 | 0.333 | 1.000 | 0.090 | 0.270 |
| log_ttt | 0.056 | 0.066 | 0.357 | 0.595 | 1.000 | 0.336 | 0.560 |
| ttt_missing | -0.005 | -0.051 | 0.493 | 0.739 | 1.000 | 0.624 | 0.872 |
| share_ncaab | 0.033 | -0.038 | 0.619 | 0.845 | 1.000 | 0.671 | 0.872 |
| side_missing | -0.040 | -0.031 | 0.730 | 0.865 | 1.000 | 0.731 | 0.872 |
| share_nhl | -0.081 | -0.025 | 0.800 | 0.865 | 1.000 | 0.770 | 0.872 |
| quote_missing | 0.018 | 0.016 | 0.808 | 0.865 | 1.000 | 0.814 | 0.872 |
| max_legs_per_game | -0.125 | -0.008 | 0.933 | 0.933 | 1.000 | 0.940 | 0.940 |

With BH/Holm over 15 features, `log_posted`, `n_games`, and `n_legs` survive correction under both date- and game-clustered p-values. `log_quotes` has p=0.014 date / 0.0077 game (BH game 0.029, but BH date 0.054 and Holm date 0.171) and only 16 train fills have a logged quote count; treat quote effect as unproven. The coefficient signs on `n_legs` (-0.800 std) and `n_games` (+0.717 std) offset because they are strongly collinear: at fixed posted multiple, a ticket spread across more games and fewer legs per game has better fills, which is the concentration effect.

### 4.2 Ticket-shape knobs: partial effects and payout trade-off
| feature | natural step | LightGBM PD dlog(fill/fair) p10-p90 | LightGBM avg unit dlog(fill/fair) | Ridge dlog per unit | payout regression dlogP per step | haircut change per unit log payout | combined effective dlogP per step |
|---|---:|---:|---:|---:|---:|---:|---:|
| n_legs | 1.00 | -0.1168 (-11.0%) | -0.0021 | -0.0293 | +0.1324 | -0.016 | +0.1303 |
| log_posted | 1.00 | -1.1128 (-67.1%) | -0.3091 | -0.2384 | +1.0000 | -0.309 | +0.6909 |
| n_games | 1.00 | -0.0760 (-7.3%) | -0.0032 | +0.0445 | -0.0653 | 0.050 | -0.0685 |
| max_legs_per_game | 1.00 | -0.2801 (-24.4%) | -0.0309 | -0.0410 | -0.2124 | 0.145 | -0.2433 |
| n_sports | 1.00 | -0.0504 (-4.9%) | -0.0164 | -0.0765 | +0.0230 | -0.712 | +0.0066 |
| share_nhl | 0.10 | -0.3152 (-27.0%) | -0.0226 | -0.2642 | -0.0310 | 0.729 | -0.0537 |
| share_ncaab | 0.10 | +0.0445 (+4.6%) | +0.0071 | +0.1164 | -0.0706 | -0.101 | -0.0635 |
| share_nfl | 0.10 | +0.0429 (+4.4%) | +0.0274 | -0.4170 | -0.2826 | -0.097 | -0.2552 |
| side_yes_share | 0.10 | +0.2716 (+31.2%) | +0.0389 | +0.4720 | -0.0322 | -1.208 | +0.0067 |
| log_ttt | 1.00 | +0.1524 (+16.5%) | +0.0552 | +0.0485 | -0.1860 | -0.297 | -0.1309 |
| log_quotes | 1.00 | +0.0000 (+0.0%) | +0.0000 | -1.0596 | +0.8489 | 0.000 | +0.8489 |

Reading:
- **Target payout dominates.** One e-fold increase in posted multiple (`+1` log posted) lowers predicted log fill/fair by about **-0.309** (LightGBM PD), i.e. about 27% lower fill/fair per 2.72x target increase. This is the largest and most consistent effect (multiplied by BH/Holm).
- **Best knob per unit target payout: add legs while keeping them spread across games.** Each extra leg adds about **+0.132 log posted** (~14.1% payout) and has near-zero average direct haircut cost at fixed target (LightGBM unit PD -0.002 log; p10-p90 PD -0.117 across 10->50 legs), giving the best ratio (~-0.016 log haircut per 1 log payout) and largest combined effective payout (+0.130 log per leg). However this average hides strong curvature: concentration matters below.
- **Worst knobs per unit payout: stacking same-game legs, adding sports, and NHL share.** Extra `max_legs_per_game` lowers fill/fair by **-0.031 log per leg** and in the payout regression is associated with lower posted multiple (combined -0.243); extra `n_sports` costs **-0.016 log** per sport and adds almost no effective payout after haircut (combined +0.007); a +10pp shift into NHL share costs **-0.023 log** (~-2.3%) fill/fair. In train, `max_legs_per_game >=3` vs `<3` median fill/fair difference is **-0.304** (date CI [-0.486, -0.198]); `n_sports>=3` vs `<3` is **-0.293** (date CI [-0.558, -0.170]).
- **Higher YES share and more time to first tip show small positive associations** (side YES +0.039 log per +10pp; log_ttt +0.055 log per log-minute); these are lower confidence and do not survive BH/Holm.
- **Quote-round count** has a negative linear coefficient (-0.195 std, p=0.014 date) but almost zero LightGBM partial effect and only 16 train observations; do not treat more quotes as proven harmful or helpful yet.
- **Collinearity warning.** `n_legs`, `n_games`, and `log_posted` are all correlated; OLS/PD effects are conditional, not causal. The robust descriptive statement is the monotone bucket pattern: <25x fills are much better than >=1000x in both train and test.

## 5. Empirical haircut buckets (train only used for simulation) and test check

| cohort | posted bucket | n | med posted | med legs | implied leg ask (geo) | med fill/fair (all-in) | med pre-fee fill/fair | pass .80 | pass .85 | pass .90 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| train_pre_dec09 | <25 | 22 | 4.960 | 16.500 | 0.875 | 0.959 | 0.999 | 0.682 | 0.636 | 0.591 |
| train_pre_dec09 | 25-100 | 24 | 69.299 | 33.000 | 0.831 | 0.626 | 0.669 | 0.375 | 0.333 | 0.167 |
| train_pre_dec09 | 100-300 | 37 | 156.240 | 24.000 | 0.747 | 0.652 | 0.697 | 0.297 | 0.243 | 0.135 |
| train_pre_dec09 | 300-1000 | 21 | 472.212 | 30.000 | 0.752 | 0.622 | 0.666 | 0.095 | 0.048 | 0.048 |
| train_pre_dec09 | >=1000 | 26 | 2519.361 | 40.500 | 0.796 | 0.200 | 0.214 | 0.000 | 0.000 | 0.000 |
| test_dec09_16 | <25 | 12 | 12.137 | 20.000 | 0.895 | 0.921 | 0.975 | 0.833 | 0.667 | 0.583 |
| test_dec09_16 | 25-100 | 5 | 42.274 | 35.000 | 0.903 | 0.628 | 0.670 | 0.200 | 0.200 | 0.200 |
| test_dec09_16 | 100-300 | 8 | 173.600 | 50.500 | 0.901 | 0.743 | 0.795 | 0.500 | 0.375 | 0.375 |
| test_dec09_16 | 300-1000 | 16 | 555.629 | 58.500 | 0.884 | 0.604 | 0.646 | 0.125 | 0.062 | 0.062 |
| test_dec09_16 | >=1000 | 10 | 1855.616 | 52.500 | 0.862 | 0.276 | 0.295 | 0.300 | 0.300 | 0.200 |
| nov2829_holdout | <25 | 1 | 6.330 | 21.000 | 0.916 | 0.779 | 0.823 | 0.000 | 0.000 | 0.000 |
| nov2829_holdout | 25-100 | 1 | 26.190 | 16.000 | 0.815 | 0.813 | 0.868 | 1.000 | 0.000 | 0.000 |
| nov2829_holdout | 100-300 | 4 | 165.160 | 32.500 | 0.853 | 0.394 | 0.421 | 0.000 | 0.000 | 0.000 |
| nov2829_holdout | 300-1000 | 6 | 757.985 | 42.000 | 0.816 | 0.534 | 0.572 | 0.167 | 0.167 | 0.167 |
| nov2829_holdout | >=1000 | 17 | 2073.870 | 35.000 | 0.791 | 0.436 | 0.466 | 0.000 | 0.000 | 0.000 |

Key bucket facts used by the simulation: train <25x median pre-fee fill/fair ~0.999 (all-in ~0.959 after fees); 25-100x 0.669 (0.626); 100-300x 0.697 (0.652); 300-1000x 0.666 (0.622); >=1000x 0.214 (0.200). Test Dec 9-16 is better for large tickets (>=1000x median 0.276 vs 0.200 train; 300-1000x 0.604 vs 0.622) and slightly worse for <25x (0.921 vs 0.959). Train >=1000x has **0 passes** at gates 0.80/0.85/0.90; test has 0.20-0.30 pass at 0.80/0.85.

## 6. Simulation: single big ticket vs staged rolling tickets vs hard gates

Formulas:
- Given posted multiple `P` and pre-fee haircut `h_pre`, fill price `a=(1/P)/h_pre`; Kalshi fee per contract `0.07*a*(1-a)`; effective all-in multiple `P*h_eff` with `h_eff=h_pre/(1+0.07*(1-a))`. Target `M` is the effective all-in payout multiple after haircut and fees. We solve `P` by bucket fixed point (haircut bucket is chosen by `P`).
- Per-leg ask implied from empirical bucket: `p_leg = exp(mean(-log(P)/n_legs))`; leg count `n = log(P)/(-log(p_leg))`. Per-leg true probability = `min(0.999, p_leg + edge_pp/100)`; ticket true hit probability `q = (p_leg_true)^n`. Net EV per $1 initial stake = `M*q - 1` (same total M for single vs staged, so ranking depends on `q`, i.e. on whether product of stage haircuts beats single-ticket haircut).
- Log-growth: stake a fixed fraction `f=1%` of bankroll, roll full ticket proceeds into the next stage; terminal wealth is `1-f+f*M` on full win, `1-f` on any loss, and `1-f+f*m_1*...*m_{s-1}` if a later-stage gate rejects. Expected log-growth is exact over the stage path tree (eq. to `q log(1+f(M-1)) + (1-q)log(1-f)` when ungated). Per-stage log-growth divides by k stages (time proxy). Positive EV at +3pp is small in dollar-per-$1 terms (0.3-4.0%), because 100x-1000x events are rare; log-growth with 1% bankroll stake is the risk-aware comparator.
- Gates: empirical pass probability and conditional mean fee-inclusive haircut per bucket (winsorized at 1.20 for one 7.09 outlier); gate rejects without placing; with a gate we solve `P` so the accepted conditional fill still reaches the stage target. A gate that never passes in train is labeled infeasible rather than given a fake zero-filled optimism.

### 6.1 Ungated net EV and per-stage log-growth (train empirical haircuts)
| target | architecture | EV 0pp | EV +1pp | EV +2pp | EV +3pp | log/stage 0pp | log/stage +2pp | total legs 0pp | bucket path 0pp |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| 100x | single | -0.0035 | -0.0018 | +0.0003 | +0.0029 | -0.0055 | -0.0029 | 17.3 | ['100-300'] |
| 100x | staged_2 | -0.0012 | +0.0032 | +0.0096 | +0.0191 | -0.0019 | +0.0018 | 35.4 | ['<25', '<25'] |
| 100x | staged_3 | -0.0015 | +0.0027 | +0.0090 | +0.0182 | -0.0014 | +0.0011 | 35.7 | ['<25', '<25', '<25'] |
| 250x | single | -0.0038 | -0.0018 | +0.0008 | +0.0042 | -0.0069 | -0.0046 | 21.0 | ['300-1000'] |
| 250x | staged_2 | -0.0012 | +0.0042 | +0.0128 | +0.0265 | -0.0028 | +0.0007 | 42.2 | ['<25', '<25'] |
| 250x | staged_3 | -0.0016 | +0.0036 | +0.0120 | +0.0253 | -0.0019 | +0.0003 | 42.6 | ['<25', '<25', '<25'] |
| 500x | single | -0.0038 | -0.0015 | +0.0015 | +0.0056 | -0.0078 | -0.0059 | 23.4 | ['300-1000'] |
| 500x | staged_2 | -0.0012 | +0.0050 | +0.0156 | +0.0334 | -0.0034 | -0.0004 | 47.4 | ['<25', '<25'] |
| 500x | staged_3 | -0.0017 | +0.0044 | +0.0146 | +0.0318 | -0.0023 | -0.0004 | 47.8 | ['<25', '<25', '<25'] |
| 1000x | single | -0.0080 | -0.0068 | -0.0049 | -0.0020 | -0.0096 | -0.0088 | 37.3 | ['>=1000'] |
| 1000x | staged_2 | -0.0061 | -0.0035 | +0.0007 | +0.0076 | -0.0046 | -0.0037 | 42.3 | ['25-100', '25-100'] |
| 1000x | staged_3 | -0.0017 | +0.0052 | +0.0175 | +0.0396 | -0.0027 | -0.0011 | 53.0 | ['<25', '<25', '<25'] |

### 6.2 Bootstrap 95% CIs for ungated EV (game-clustered and date-clustered, 600 resamples)
| target | arch | edge | EV | game-cluster 95% CI | date-cluster 95% CI |
|---|---|---:|---:|---|---|
| 100x | single | +0pp | -0.0035 | [-0.004264538279860952, -0.0019665296752052544] | [-0.0041797202054667994, -0.0015032130385025377] |
| 100x | single | +2pp | +0.0003 | [-0.0009042230608237889, 0.00241827726135525] | [-0.0011042093657096796, 0.0033131143113447714] |
| 100x | staged_2 | +0pp | -0.0012 | [-0.003813001270357219, -0.0006089034863654419] | [-0.003420197896619295, -0.000998781535216606] |
| 100x | staged_2 | +2pp | +0.0096 | [0.0033835136298584647, 0.015794344803874347] | [0.0036750836224653306, 0.013750586953813952] |
| 100x | staged_3 | +0pp | -0.0015 | [-0.00502616365269537, -0.00069865167286709] | [-0.004545050942214912, -0.0012718256778722129] |
| 100x | staged_3 | +2pp | +0.0090 | [0.001223592556603337, 0.015039766651247906] | [0.0020301732832276377, 0.01308181999408972] |
| 250x | single | +0pp | -0.0038 | [-0.005654925051683343, -0.002923199642083438] | [-0.005799889406444714, -0.0015063334714264798] |
| 250x | single | +2pp | +0.0008 | [-0.002010075005506107, 0.00298897504956121] | [-0.002212887805969832, 0.0033868000783433545] |
| 250x | staged_2 | +0pp | -0.0012 | [-0.003841167206567908, -0.0006516558777238668] | [-0.0034501520457220795, -0.0010397590311412577] |
| 250x | staged_2 | +2pp | +0.0128 | [0.0051645741340817005, 0.021621713252271225] | [0.005333673356488761, 0.018676507277986865] |
| 250x | staged_3 | +0pp | -0.0016 | [-0.0050794536113434345, -0.0007983068475958532] | [-0.004603495568918925, -0.0013653398075637179] |
| 250x | staged_3 | +2pp | +0.0120 | [0.0028474989354808026, 0.02054246141916177] | [0.0034954494259786476, 0.017668524056833095] |
| 500x | single | +0pp | -0.0038 | [-0.008270362162108632, -0.002924363162586152] | [-0.00884412855233244, -0.002924065426815892] |
| 500x | single | +2pp | +0.0015 | [-0.005822241630371039, 0.0038013738888919113] | [-0.006992721013704078, 0.0036857110411230775] |
| 500x | staged_2 | +0pp | -0.0012 | [-0.008291652317572415, -0.000673018988896934] | [-0.008291652317535581, -0.0010602352507700866] |
| 500x | staged_2 | +2pp | +0.0156 | [-0.00468627393222604, 0.02691507932134559] | [-0.0030801815837103617, 0.023105788419823473] |
| 500x | staged_3 | +0pp | -0.0017 | [-0.005109711494102553, -0.0008548907611272138] | [-0.004636680243387037, -0.0014184368722168026] |
| 500x | staged_3 | +2pp | +0.0146 | [0.004145635988650237, 0.025549502760554045] | [0.004680876730519162, 0.021850401173929845] |
| 1000x | single | +0pp | -0.0080 | [-0.008903644252359122, -0.005244450955080526] | [-0.009591977641958405, -0.005244450955080526] |
| 1000x | single | +2pp | -0.0049 | [-0.007014709898777905, -0.0002589119743729052] | [-0.008562292273204994, -0.0004797575620649309] |
| 1000x | staged_2 | +0pp | -0.0061 | [-0.008326911663494974, -0.0022879334572593057] | [-0.00888875857164173, -0.0022744024712674227] |
| 1000x | staged_2 | +2pp | +0.0007 | [-0.00479605359820974, 0.009681470058434762] | [-0.005716294817837042, 0.010348359855353182] |
| 1000x | staged_3 | +0pp | -0.0017 | [-0.005133462880865469, -0.0008993071769187733] | [-0.0046627290855765224, -0.0014601162308615582] |
| 1000x | staged_3 | +2pp | +0.0175 | [0.005483008287213475, 0.0314273154617293] | [0.005991714798556375, 0.02660256620034781] |

At 0pp edge, all ungated strategies have negative EV and the CIs are entirely negative (except gate cases); at +2pp, staged 2/3-stage CIs mostly exclude zero for 100-500x and staged_3 at 1000x, while single 100-500x CIs cross zero. This is conditional on the simulation assumptions, not a live result.

### 6.3 Hard fill/fair gates (simulated EV; selected targets/edges)
| target | arch | gate | EV 0pp | pass prob 0pp | EV +2pp | pass prob +2pp | feasible? |
|---|---|---:|---:|---:|---:|---:|---|
| 100x | single | 0.80 | -0.0001 | 0.297 | +0.0014 | 0.297 | yes |
| 100x | single | 0.85 | -0.0000 | 0.243 | +0.0013 | 0.243 | yes |
| 100x | single | 0.90 | +0.0000 | 0.167 | +0.0014 | 0.167 | yes |
| 100x | staged_2 | 0.80 | -0.0006 | 0.529 | +0.0061 | 0.529 | yes |
| 100x | staged_2 | 0.85 | -0.0003 | 0.405 | +0.0054 | 0.405 | yes |
| 100x | staged_2 | 0.90 | -0.0002 | 0.349 | +0.0049 | 0.349 | yes |
| 100x | staged_3 | 0.80 | -0.0007 | 0.385 | +0.0050 | 0.385 | yes |
| 100x | staged_3 | 0.85 | -0.0003 | 0.258 | +0.0043 | 0.258 | yes |
| 100x | staged_3 | 0.90 | -0.0002 | 0.206 | +0.0038 | 0.206 | yes |
| 250x | single | 0.80 | -0.0001 | 0.297 | +0.0018 | 0.297 | yes |
| 250x | single | 0.85 | -0.0000 | 0.243 | +0.0016 | 0.243 | yes |
| 250x | single | 0.90 | +0.0001 | 0.135 | +0.0011 | 0.135 | yes |
| 250x | staged_2 | 0.80 | -0.0005 | 0.465 | +0.0075 | 0.465 | yes |
| 250x | staged_2 | 0.85 | -0.0003 | 0.405 | +0.0070 | 0.405 | yes |
| 250x | staged_2 | 0.90 | -0.0002 | 0.349 | +0.0064 | 0.349 | yes |
| 250x | staged_3 | 0.80 | -0.0007 | 0.385 | +0.0065 | 0.385 | yes |
| 250x | staged_3 | 0.85 | -0.0003 | 0.258 | +0.0055 | 0.258 | yes |
| 250x | staged_3 | 0.90 | -0.0002 | 0.206 | +0.0049 | 0.206 | yes |
| 500x | single | 0.80 | -0.0001 | 0.095 | +0.0006 | 0.095 | yes |
| 500x | single | 0.85 | -0.0000 | 0.048 | +0.0003 | 0.048 | yes |
| 500x | single | 0.90 | -0.0000 | 0.048 | +0.0003 | 0.048 | yes |
| 500x | staged_2 | 0.80 | -0.0005 | 0.465 | +0.0091 | 0.465 | yes |
| 500x | staged_2 | 0.85 | -0.0003 | 0.405 | +0.0084 | 0.405 | yes |
| 500x | staged_2 | 0.90 | -0.0002 | 0.349 | +0.0077 | 0.349 | yes |
| 500x | staged_3 | 0.80 | -0.0008 | 0.385 | +0.0078 | 0.385 | yes |
| 500x | staged_3 | 0.85 | -0.0004 | 0.258 | +0.0065 | 0.258 | yes |
| 500x | staged_3 | 0.90 | -0.0002 | 0.206 | +0.0058 | 0.206 | yes |
| 1000x | single | 0.80 | infeasible | 0 | infeasible | 0 | no train passes |
| 1000x | single | 0.85 | infeasible | 0 | infeasible | 0 | no train passes |
| 1000x | single | 0.90 | infeasible | 0 | infeasible | 0 | no train passes |
| 1000x | staged_2 | 0.80 | -0.0004 | 0.141 | +0.0027 | 0.141 | yes |
| 1000x | staged_2 | 0.85 | -0.0003 | 0.111 | +0.0023 | 0.111 | yes |
| 1000x | staged_2 | 0.90 | -0.0000 | 0.028 | +0.0012 | 0.028 | yes |
| 1000x | staged_3 | 0.80 | -0.0008 | 0.385 | +0.0093 | 0.385 | yes |
| 1000x | staged_3 | 0.85 | -0.0004 | 0.258 | +0.0077 | 0.258 | yes |
| 1000x | staged_3 | 0.90 | -0.0002 | 0.206 | +0.0069 | 0.206 | yes |

Gates convert negative-EV single long tickets into near-zero/slightly-positive-EV accepted-only bets at 0pp, but at +2pp they lose to ungated because the pass probability (and higher posted multiple required to hit target conditional on passing) costs more than the haircut saved. Gate .85 vs .90 is mostly a trade-off between pass rate and conditional fill quality; .90 is often near-identical or worse in EV at positive edge.

### 6.4 Real-fill hard-gate impact and realized fee-adjusted ROI
Real-fill gates (all 210 fills, train/test/holdout):
| cohort | gate | n accepted | share accepted | median fill/fair accepted | stake blocked $ | EV give-up avoided $ | leg-fair expected ROI accepted |
|---|---:|---:|---:|---:|---:|---:|---:|
| all | 0.80 | 59/210 | 0.281 | 0.946 | 217.84 | 111.91 | 0.060 |
| all | 0.85 | 49/210 | 0.233 | 0.966 | 242.09 | 115.85 | 0.107 |
| all | 0.90 | 38/210 | 0.181 | 0.983 | 259.95 | 117.99 | 0.172 |
| train_pre_dec09 | 0.80 | 37/130 | 0.285 | 0.965 | 128.86 | 66.05 | 0.134 |
| train_pre_dec09 | 0.85 | 32/130 | 0.246 | 0.976 | 142.86 | 68.26 | 0.180 |
| train_pre_dec09 | 0.90 | 23/130 | 0.177 | 0.984 | 157.70 | 70.09 | 0.300 |
| test_dec09_16 | 0.80 | 20/51 | 0.392 | 0.936 | 61.98 | 30.55 | -0.057 |
| test_dec09_16 | 0.85 | 16/51 | 0.314 | 0.962 | 71.53 | 32.15 | -0.031 |
| test_dec09_16 | 0.90 | 14/51 | 0.275 | 0.975 | 74.55 | 32.46 | -0.021 |
| nov2829_holdout | 0.80 | 2/29 | 0.069 | 0.880 | 27.00 | 15.31 | -0.120 |
| nov2829_holdout | 0.85 | 1/29 | 0.034 | 0.946 | 27.70 | 15.44 | -0.054 |
| nov2829_holdout | 0.90 | 1/29 | 0.034 | 0.946 | 27.70 | 15.44 | -0.054 |

Fee-adjusted realized ROI (`y - a - 0.07*a*(1-a)` per contract; y=1 if won else 0; a=pre-fee fill price per contract):
| cohort | settled | wins | mean ROI/contract | date CI | game CI | stake-weighted $ ROI | median fill/fair |
|---|---:|---:|---:|---|---|---:|---:|
| all | 145 | 1 | -0.0344 | [-0.05799782420195302, -0.02011355637711667] | [-0.05812050355336013, -0.01603417816814951] | -0.9902 | 0.582 |
| train_pre_dec09 | 90 | 1 | -0.0399 | [-0.07054342055921642, -0.02085006196499707] | [-0.07380735654581527, -0.013668990646289495] | -0.9811 | 0.588 |
| test_dec09_16 | 26 | 0 | -0.0403 | [-0.49646913, -0.0033513495] | [-0.09052108896179799, -0.007397347374531227] | -1.0000 | 0.708 |
| nov2829_holdout | 29 | 0 | -0.0121 | [-0.022738435835714287, -0.0021966551599999994] | [-0.02949471615736608, -0.0024124981121212146] | -1.0000 | 0.441 |
| test_dec09_16_audited | 26 | 0 | -0.0403 | [-0.49646913, -0.0033513495] | [-0.08612098755804347, -0.008149610538785696] | -1.0000 | 0.708 |

The realized sample has 1 win / 145 settled; per-contract mean ROI is less negative than the stake-weighted dollar ROI because losing tickets at huge multiples have tiny price per contract. These outcome numbers do not test execution edge and should not be read as a profitability claim.

## 7. Exact crossover points

### 7.1 Staged vs single target-multiple crossover (ungated; roots shown at 0pp edge, same for 0-2pp; at +3pp 2-stage upper root is 593.88x)
- **2-stage vs single:** crossing targets at **23.41x, 547.93x, 622.07x** (0pp edge). Staged better at 100x=True, 250x=True, 500x=True, 1000x=True. Interpretation: single wins below 23.41x (stages fall in the same <25x bucket and pay only one fee/haircut), staged wins 23.41-547.93x, single wins 547.93-622.07x when the last 2-stage ticket enters the poor 25-100x bucket while single is still in 300-1000x, then staged wins above 622.07x once single enters >=1000x; at +3pp edge the upper root is 593.88x.
- **3-stage vs single:** crossing targets at **23.41x** (0pp edge). Staged better at 100x=True, 250x=True, 500x=True, 1000x=True. Interpretation: single wins only below 23.41x when both are in <25x; above that staged wins through 1000x because each stage stays in <25x while single moves into worse buckets.

### 7.2 Staged vs single leg-edge crossover and per-stage log-growth crossover
- **EV edge crossover:** none on [0, 20pp] for any target/architecture; staged EV minus single EV is positive at 0pp and grows to 3pp (staged uses more total legs in these bucket shapes, so per-leg edge compounds more):
| target | arch | EV diff 0pp | EV diff +3pp | EV crossover in 0-20pp |
|---|---:|---:|---:|---|
| 100x | staged_2 | +0.0023 | +0.0162 | none |
| 100x | staged_3 | +0.0020 | +0.0154 | none |
| 250x | staged_2 | +0.0026 | +0.0224 | none |
| 250x | staged_3 | +0.0022 | +0.0211 | none |
| 500x | staged_2 | +0.0025 | +0.0279 | none |
| 500x | staged_3 | +0.0021 | +0.0262 | none |
| 1000x | staged_2 | +0.0019 | +0.0096 | none |
| 1000x | staged_3 | +0.0063 | +0.0417 | none |

- **Per-stage log-growth crossover:** none in 0-3pp; first crossover roots are at 17-20pp edge (outside plausible edge range):
  - 100x staged_2: none in 0-20pp; per-stage diff at 0pp=+0.0036, at +3pp=+0.0062
  - 100x staged_3: 19.08pp; per-stage diff at 0pp=+0.0041, at +3pp=+0.0043
  - 250x staged_2: none in 0-20pp; per-stage diff at 0pp=+0.0041, at +3pp=+0.0071
  - 250x staged_3: 19.62pp; per-stage diff at 0pp=+0.0050, at +3pp=+0.0055
  - 500x staged_2: none in 0-20pp; per-stage diff at 0pp=+0.0044, at +3pp=+0.0072
  - 500x staged_3: none in 0-20pp; per-stage diff at 0pp=+0.0055, at +3pp=+0.0061
  - 1000x staged_2: 18.46pp; per-stage diff at 0pp=+0.0050, at +3pp=+0.0052
  - 1000x staged_3: 17.39pp; per-stage diff at 0pp=+0.0069, at +3pp=+0.0088

### 7.3 Gate vs ungated EV crossover in per-leg edge
| target | arch | gate | crossover edge (pp) | gate EV - ungated EV at 0pp | at +3pp |
|---|---|---:|---|---:|---:|
| 100x | single | 0.80 | 2.74 | +0.0034 | -0.0005 |
| 100x | single | 0.85 | 2.58 | +0.0035 | -0.0008 |
| 100x | single | 0.90 | 2.70 | +0.0035 | -0.0005 |
| 100x | staged_2 | 0.80 | 0.41 | +0.0006 | -0.0073 |
| 100x | staged_2 | 0.85 | 0.49 | +0.0009 | -0.0090 |
| 100x | staged_2 | 0.90 | 0.49 | +0.0010 | -0.0100 |
| 100x | staged_3 | 0.80 | 0.51 | +0.0008 | -0.0086 |
| 100x | staged_3 | 0.85 | 0.59 | +0.0012 | -0.0103 |
| 100x | staged_3 | 0.90 | 0.59 | +0.0013 | -0.0112 |
| 250x | single | 0.80 | 2.52 | +0.0037 | -0.0010 |
| 250x | single | 0.85 | 2.37 | +0.0038 | -0.0015 |
| 250x | single | 0.90 | 2.11 | +0.0039 | -0.0024 |
| 250x | staged_2 | 0.80 | 0.39 | +0.0007 | -0.0116 |
| 250x | staged_2 | 0.85 | 0.42 | +0.0009 | -0.0128 |
| 250x | staged_2 | 0.90 | 0.42 | +0.0010 | -0.0141 |
| 250x | staged_3 | 0.80 | 0.45 | +0.0009 | -0.0122 |
| 250x | staged_3 | 0.85 | 0.52 | +0.0013 | -0.0147 |
| 250x | staged_3 | 0.90 | 0.52 | +0.0014 | -0.0159 |
| 500x | single | 0.80 | 1.68 | +0.0037 | -0.0045 |
| 500x | single | 0.85 | 1.62 | +0.0038 | -0.0049 |
| 500x | single | 0.90 | 1.62 | +0.0038 | -0.0049 |
| 500x | staged_2 | 0.80 | 0.36 | +0.0008 | -0.0148 |
| 500x | staged_2 | 0.85 | 0.38 | +0.0009 | -0.0164 |
| 500x | staged_2 | 0.90 | 0.38 | +0.0010 | -0.0180 |
| 500x | staged_3 | 0.80 | 0.41 | +0.0009 | -0.0155 |
| 500x | staged_3 | 0.85 | 0.47 | +0.0013 | -0.0188 |
| 500x | staged_3 | 0.90 | 0.47 | +0.0014 | -0.0203 |
| 1000x | single | 0.80 | none / infeasible | n/a | n/a |
| 1000x | single | 0.85 | none / infeasible | n/a | n/a |
| 1000x | single | 0.90 | none / infeasible | n/a | n/a |
| 1000x | staged_2 | 0.80 | 2.51 | +0.0057 | -0.0024 |
| 1000x | staged_2 | 0.85 | 2.41 | +0.0058 | -0.0031 |
| 1000x | staged_2 | 0.90 | 2.09 | +0.0061 | -0.0055 |
| 1000x | staged_3 | 0.80 | 0.38 | +0.0009 | -0.0196 |
| 1000x | staged_3 | 0.85 | 0.43 | +0.0013 | -0.0237 |
| 1000x | staged_3 | 0.90 | 0.43 | +0.0015 | -0.0257 |

Interpretation: gate wins when EV is negative (low edge) because it blocks bad fills; gate loses when EV is positive (high edge) because pass probability multiplies positive EV away. At +3pp all gate crossovers are already passed (gate loses EV). The exact 0pp EV gain from gating is small (typically +0.0003 to +0.0014 per $1 per attempt for staged; up to +0.0038 for 100-250x single).

### 7.4 EV break-even per-leg edge (selected)
| target | arch | gate | break-even edge (pp) | EV at 0pp | EV at +3pp |
|---|---|---:|---:|---:|---:|
| 100x | single | none | 1.88 | -0.0035 | +0.0029 |
| 100x | staged_2 | none | 0.31 | -0.0012 | +0.0191 |
| 100x | staged_3 | none | 0.41 | -0.0015 | +0.0182 |
| 250x | single | none | 1.72 | -0.0038 | +0.0042 |
| 250x | staged_2 | none | 0.27 | -0.0012 | +0.0265 |
| 250x | staged_3 | none | 0.36 | -0.0016 | +0.0253 |
| 500x | single | none | 1.54 | -0.0038 | +0.0056 |
| 500x | staged_2 | none | 0.24 | -0.0012 | +0.0334 |
| 500x | staged_3 | none | 0.33 | -0.0017 | +0.0318 |
| 1000x | single | none | 3.51 | -0.0080 | -0.0020 |
| 1000x | staged_2 | none | 1.86 | -0.0061 | +0.0076 |
| 1000x | staged_3 | none | 0.31 | -0.0017 | +0.0396 |
| 100x | single | 0.85 | 0.01 | -0.0000 | +0.0021 |
| 100x | staged_2 | 0.85 | 0.15 | -0.0003 | +0.0100 |
| 100x | staged_3 | 0.85 | 0.17 | -0.0003 | +0.0079 |
| 500x | single | 0.85 | 0.09 | -0.0000 | +0.0006 |
| 500x | staged_2 | 0.85 | 0.12 | -0.0003 | +0.0170 |
| 500x | staged_3 | 0.85 | 0.16 | -0.0004 | +0.0131 |
| 1000x | single | 0.85 | none / infeasible | n/a | n/a |
| 1000x | staged_2 | 0.85 | 0.29 | -0.0003 | +0.0045 |
| 1000x | staged_3 | 0.85 | 0.15 | -0.0004 | +0.0159 |

## 8. Multiplicity correction

Feature family (15 tests, BH/Holm): `log_posted`, `n_games`, `n_legs` survive both date- and game-clustered correction. `log_quotes` survives game BH (0.029) but not date BH (0.054) or either Holm; all other features do not survive. Full table in `fbq005_feature_multiplicity.csv` and Section 4.1.

Rule/median family (8 tests, clustered bootstrap; date-clustered p, BH and Holm):
| test | median diff | date 95% CI | raw p_date | BH | Holm | game 95% CI |
|---|---:|---|---:|---:|---:|---|
| train_small_vs_big_<25_vs_>=1000 | +0.3913 | [0.22222635880546057, 0.5188905008391312] | 0.000 | 0.000 | 0.000 | [0.22540631187995142, 0.4710367635409625] |
| train_max_game>=3_vs_<3 | -0.3041 | [-0.48584165515569006, -0.1980044851249797] | 0.000 | 0.000 | 0.000 | [-0.4581396289113788, -0.18229200319284242] |
| train_n_sports>=3_vs_<3 | -0.2929 | [-0.5582093916640495, -0.1700175065326215] | 0.000 | 0.000 | 0.000 | [-0.4970550693265762, -0.16466375162491617] |
| test_small_vs_big_<25_vs_>=1000 | +0.3022 | [0.011372579145144002, 0.4235670410710036] | 0.004 | 0.004 | 0.004 | [0.18330587395315556, 0.427826985846227] |
| test_max_game>=3_vs_<3 | -0.2896 | [-0.4142332081828737, -0.026191691949948193] | 0.000 | 0.000 | 0.000 | [-0.4086442791018222, -0.11602116039112786] |
| test_n_sports>=3_vs_<3 | -0.2860 | [-0.6717426794022099, -0.15877829970879664] | 0.000 | 0.000 | 0.000 | [-0.6347920717501291, -0.09266365621486228] |
| holdout_max_game>=3_vs_<3 | -0.1768 | [-0.2130704905389047, -0.05932760728021086] | 0.000 | 0.000 | 0.000 | [-0.33309848175728307, 0.003282221666395466] |
| holdout_n_sports>=3_vs_<3 | +0.1148 | [0.11481271863062925, 0.13836020719140407] | 0.000 | 0.000 | 0.000 | [-0.06425819981551628, 0.2891720513381958] |

The small-vs-big and concentration gradient replicate in train and test; the holdout Nov 28-29 has only 2 dates and its cluster bootstrap p-values are coarse/not meaningful. Rule tests are descriptive of fill/fair, not independent causal tests; BH/Holm are reported so readers do not over-read single raw p-values.

## 9. Limitations and interpretation rules

- **Use as an execution pricing rule, not an edge claim.** The models predict the haircut conditional on a fill. They do not prove any leg has positive edge or that a ticket will fill; the simulation only maps leg-edge scenarios to EV under stated haircut/fee assumptions.
- **Do not deploy the gate blindly.** A hard gate >=0.85 blocked ~60-82% of fills and avoided large gross give-up vs posted, but in the simulation it only beats ungated EV when per-leg edge is below ~0.4pp (staged 3x<25x / 2-stage 100-500x) or ~2.1-2.7pp (single and 1000x 2-stage). If actual leg edge is >=1-3pp, splitting is the better lever and gating is a loss of profitable volume. Single 1000x tickets had zero train passes at any gate; staged 3x<25x remains feasible.
- **Ticket splitting is constrained by real-world operation.** Rolling staged tickets takes 2-3 slates, requires bankroll/win concentration, exposes to slate correlation, and cannot guarantee re-quote availability; the model assumes independent stages and stationary bucket pass rates. The 2-stage window 547.93-622.07x is a real non-monotone trap where single is better than 2-stage because both stage tickets land in the poor 25-100x bucket; prefer 3-stage or single in that window.
- **Regime shift.** The 0.85 requote rule changed fills after Dec 8; train-only bucket parameters are conservative for post-rule big tickets and may overstate staged advantage. Re-estimate bucket haircuts and gate pass rates on post-rule forward data before sizing.
- **Outliers and definitions.** One fill has fill/fair 7.09; fee rounding is ignored; `fill_fair` uses the audit/quote product-of-side-asks fair definition, not a closing-book fair (rarely available). The `won` outcome field is sparse and almost all zero; realized ROI cannot validate execution edge.

## 10. Files

- `fbq005_build_data.py` -> `fbq005_fills.csv` (210 extracted fills with features and cohort labels).
- `fbq005_model.py` -> `fbq005_predictions.csv`, `fbq005_model_results.json`, `fbq005_calibration.csv`, `fbq005_feature_effects.csv`, `fbq005_feature_multiplicity.csv`, `fbq005_model_sensitivity.json`.
- `fbq005_sim.py` -> `fbq005_sim_results.json`, `fbq005_simulations.csv`, `fbq005_sim_bootstrap.csv`, `fbq005_breakeven.csv`, `fbq005_bucket_stats.csv`, `fbq005_realized_roi.csv`, `fbq005_gate_real_fills.csv`, `fbq005_rule_multiplicity.csv`.
- `fbq005_report.py` -> `fbq005_rfq_haircut_frontier.md`, `fbq005_rfq_haircut_frontier.json`.

## 5-line summary

1. Verdict: RFQ haircut is predictable mainly from posted multiple, game spread and same-game concentration; Spline GAM is the only model with positive OOS R2 in both main and legacy-excluded sensitivity (LOW-MODERATE confidence); staged small tickets beat single long combos in simulated net EV for 100x-1000x targets across 0-3pp leg edge, with exact target windows 23.41-547.93x staged, 547.93-622.07x single for 2-stage, and >622.07x staged, LOW confidence because it is a conditional counterfactual.
2. Key OOS metric (Dec 9-16, 51 fills): Spline GAM R2 0.536 (game-cluster 95% CI [-0.377, 0.727]; date-cluster [-9.594, 0.752]), MAE(log) 0.434 (game CI [0.334, 0.546]) vs Ridge R2 -0.160 and LightGBM R2 0.448; Nov 28-29 holdout R2 -0.357 fails.
3. What worked: log(posted_mult), n_games and n_legs are the only features surviving BH/Holm in both date- and game-clustered tests; more games improves fills (OLS +0.717 std), higher posted multiple hurts (-0.557 std); bucket medians show <25x 0.959 vs >=1000x 0.200 all-in in train; adding legs buys ~13.2% log payout per leg with near-zero direct PD haircut, and gates improve EV only below ~0.4pp (staged) or ~2.1-2.7pp (single) edge.
4. What failed: Ridge OLS OOS R2 -0.160 (MAE 0.686); LightGBM flips to negative when legacy Oct/Nov in-game fills are removed (R2 -0.746); all models fail Nov 28-29 holdout; quote-round count has only 16 train observations and no robust effect; realized outcomes have 1 win/145 settled and -99.0% stake-weighted ROI; hard gates lose EV once per-leg edge exceeds ~0.4-2.7pp; single 1000x gate is infeasible on train.
5. Next extrapolation hook: forward-test post-rule bucket haircuts, gate pass rates and split-ticket fills (especially Dec 9-16 >25x vs <25x drift) and test 2-stage vs 3-stage in the 547.93-622.07x trap window and staged rolling execution risk with real orders or paper quotes before sizing.

