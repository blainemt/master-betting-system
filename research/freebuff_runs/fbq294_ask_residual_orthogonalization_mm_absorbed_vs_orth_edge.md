# FBQ-294 — Ask-Residual Orthogonalization: MM-Absorbed vs Orthogonal Edge

Generated: 2026-12-23T04:50:25. Study: FBQ-294. **Verdict: NO EDGE**.

## 1. Hypothesis and design

FBQ-283 measured `corr(p_hat - p_book, p_ask - p_book) = +0.5057` on the F3 Dec-2026 real-ask panel with OLS slope `0.5668` on `max(0, e_book)`: whenever our stack sees positive edge over the book proxy, Kalshi's real ask has already absorbed roughly 57% of it. Hypothesis: split `e_book = p_hat - p_book` into the component predictable from the observed ask markup `m_ask = p_ask - p_book` and a strictly orthogonal residual `e_orth = e_book - beta*m_ask`, and/or train an ask-anchored residual model with `init_score = logit(ask)` plus an explicit `m_ask` feature, to filter out public signal already priced by market makers and recover positive real-ask ROI.

- **Model A (baseline)**: trade iff `p_hat > ask + fee_taker(ask)`; flat stake f = 0.02.
- **Model B (linear orthogonalization)**: `e_orth = e_book - beta*m_ask`, trade iff `e_orth > tau + fee(ask)`. `beta` is fitted on the train fold only (chronological OOF inside the train panel for in-train evaluation; full-train OLS applied OOS); `tau` is picked on an inner chronological validation block from the grid `[-0.03, -0.02, -0.01, -0.005, 0.0, 0.005, 0.01, 0.02, 0.03, 0.05]`. `(beta=1, tau=0)` nests Model A exactly.
- **Model C (direct ask-anchored residual)**: LightGBM and L2 offset-logistic with `init_score = logit(ask)`, features `logit(ask)`, `m_ask_logit = logit(ask)-logit(book)`, `m_ask_raw`, `logit(p_hat)` and the FBQ-220 BASE+FCOLS block, trained on strictly proper BCE; trade iff `p_hat_C > ask + fee + tau`. Variant and `tau` chosen on inner validation only (variant by inner-val log-loss, a proper scoring rule).
- **Model D (two-stage toxicity veto)**: Model C plus abstention when `m_ask` exceeds a train markup quantile (unconditional q75/q85 and positive-markup q75/q85 — see §3 for why the unconditional quantiles are degenerate).
- **Ask-gap-injected stress**: K=5 FBQ-215 edge-independent gap draws per F1/F2 test row (`ask_sim = book + gap_draw`).
- Exact taker fee `ceil(0.07*p*(1-p)*100)/100`, maker fee `ceil(0.0175*p*(1-p)*100)/100`; B=1000 date- and gid-clustered percentile bootstrap; BH + Holm across the **full** logged family (190 tests).

## 2. Data and fixed split

Read-only derived parquets via the frozen FBQ-220 builder; the frozen FBQ-283 stage-1 stack cache supplies `p_hat` and its row alignment is proven by exact Brier fingerprint match (F1_oof_brier=0.1064, F1_te_brier=0.1026, F2_oof_brier=0.1042, F2_te_brier=0.1005, F3_brier=0.1086). Nov 28-29 excluded; zero gid overlap and strict chronology asserted in-script. Book proxy: historical `fair`; F3 `p_prior = f_p_model` (raw forward `fair == ask` on 100% of rows).

| Fold | Train | Test | n_train | n_test | Inner split | Test by sport |
|---|---|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | 99641 | 112327 | inner_fit = first 146/183 train dates; inner_val = last 37 train dates (80/20 chronological) | NBA=110641, NFL=1610, NHL=76 |
| F2 | 2023-24,2024-25 | 2025-26 | 211968 | 107661 | inner_fit = all train seasons except the last; inner_val = last train season | NBA=105992, NFL=1598, NHL=71 |

F3 (zero-refit): 5055 rows (NBA=4567, NHL=488); stage-1 Brier 0.1086, Model-C Brier 0.1081. F3 reuses the F2 selection (strictly prior): beta/tau/variant/quantile all fit on historical rows only.

## 3. Absorbed vs orthogonal decomposition (diagnostic)

`e_book = p_hat - p_book`, `m_ask = p_ask - p_book`, `beta = OLS slope of e_book on m_ask`. `share_abs` = mean|beta*m_ask| / mean|e_book| — the fraction of perceived edge the observed markup accounts for.

| Panel | n | beta | corr(e_book,m_ask) | corr(e_orth,m_ask) | share_abs | OLS gap~max(0,e_book) | frac m_ask==0 | Flat post-fee ROI |
|---|---|---|---|---|---|---|---|---|
| F1_test | 112327 | 0.7937 | 0.1529 | -0.0000 | 0.0326 | 0.0705 | 0.9739 | -2.00% |
| F2_test | 107661 | 1.0129 | 0.1616 | 0.0000 | 0.0340 | 0.0547 | 0.9763 | -1.69% |
| F3_test | 5055 | 0.8649 | 0.5057 | -0.0000 | 0.3176 | 0.5668 | 0.0214 | -2.74% |

Train-fold beta details (chronological OOF, strictly prior dates): F1 beta_final=0.8538 beta_oof(mean±sd)=0.5918±0.2546 corr=0.1687 markup_zero_frac=0.9665; F2 beta_final=0.4943 beta_oof(mean±sd)=0.4109±0.2300 corr=0.0991 markup_zero_frac=0.9704; F3 beta_final=0.8642 beta_oof(mean±sd)=0.7384±0.1791 corr=NA markup_zero_frac=NA.

Veto quantiles: unconditional train markup q75/q85 = 0.0000 / 0.0000 on F1's inner-fit block (96.2% of rows have `m_ask == 0`, price_source `translated_main_fair`), so the unconditional cells degenerate to `abstain if m_ask > 0`. The positive-markup train quantiles (q75/q85 = 0.0556 / 0.0597 over the 2822 nonzero rows) are therefore also evaluated as a disclosed adaptation; both cell families enter the multiplicity family.

Key F3 deciles by apparent edge `p_hat - p_ask` (flat post-fee ROI):

| Decile | n | Hit rate | Mean p_hat | Mean p_ask | Mean m_ask | Mean e_book | Flat ROI |
|---|---|---|---|---|---|---|---|
| 0 | 506 | 0.9012 | 0.8393 | 0.9062 | +0.008345 | -0.058615 | -1.60% |
| 1 | 505 | 0.8990 | 0.8586 | 0.9062 | +0.005113 | -0.042544 | -1.83% |
| 2 | 506 | 0.8992 | 0.8798 | 0.9159 | +0.007135 | -0.029024 | -2.84% |
| 3 | 505 | 0.8752 | 0.8704 | 0.8997 | +0.006180 | -0.023162 | -3.88% |
| 4 | 505 | 0.8673 | 0.8790 | 0.9028 | +0.004339 | -0.019450 | -5.14% |
| 5 | 506 | 0.8617 | 0.8713 | 0.8889 | +0.005192 | -0.012418 | -4.37% |
| 6 | 505 | 0.8574 | 0.8633 | 0.8734 | +0.004440 | -0.005659 | -3.30% |
| 7 | 506 | 0.8617 | 0.8561 | 0.8591 | +0.002973 | -0.000095 | -1.02% |
| 8 | 505 | 0.8752 | 0.8713 | 0.8643 | +0.002091 | +0.009111 | -0.10% |
| 9 | 506 | 0.8439 | 0.8922 | 0.8602 | +0.002895 | +0.034841 | -3.36% |

## 4. Train-only selection (inner chronological validation)

| Fold | Inner rule | beta (B) | tau (B) | C variant | tau (C) | D selected | D q | Selected candidate |
|---|---|---|---|---|---|---|---|---|
| F1 | inner_fit = first 146/183 train dates; inner_val = last 37 train dates (80/20 chronological) | 0.8538 | 0.02 | logit | 0.0 | D_q75 | +0.000000 | B_ortho |
| F2 | inner_fit = all train seasons except the last; inner_val = last train season | 0.4943 | 0.01 | logit | 0.0 | D_q75 | +0.000000 | B_ortho |
| F3 | (no fit; F2 selection reused, strictly prior) | 0.8642 | 0.01 | logit | 0.0 | D_q75 | +0.000000 | B_ortho |

Inner-val mean daily log-wealth by candidate (selection input):

- F1: A_baseline=-0.000759, B_ortho=+0.017205, C_lgbm=+0.002419, C_logit=+0.000000, D_posq75=+0.000000, D_posq85=+0.000000, D_q75=+0.000000
- F2: A_baseline=+0.067476, B_ortho=+0.065444, C_lgbm=-0.021357, C_logit=+0.000000, D_posq75=+0.000000, D_posq85=+0.000000, D_q75=+0.000000

## 5. OOS F1/F2 results

### F1 test

| Policy | n_bets | Bet frac | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI | Brier | Log-loss |
|---|---|---|---|---|---|---|---|---|
| A_baseline | 27194 | 0.2421 | +0.065792 | 6.0086 | 2.46% | 3.12% | 0.1026 | 0.3442 |
| B_ortho | 13232 | 0.1178 | +0.068742 | 7.9885 | 5.07% | 5.93% | 0.1026 | 0.3442 |
| C_lgbm | 25503 | 0.2270 | -0.020930 | -1.5328 | -0.43% | 0.72% | 0.1060 | 0.3611 |
| C_logit | 0 | 0.0000 | +0.000000 | 0.0000 | NA | NA | 0.1034 | 0.3491 |
| selected (B_ortho) | 13232 | 0.1178 | +0.068742 | 7.9885 | 5.07% | 5.93% | 0.1026 | 0.3442 |
| D_q75 | 0 | 0.0000 | +0.000000 | 0.0000 | NA | NA | 0.1034 | 0.3491 |
| D_posq75 | 0 | 0.0000 | +0.000000 | 0.0000 | NA | NA | 0.1034 | 0.3491 |
| D_posq85 | 0 | 0.0000 | +0.000000 | 0.0000 | NA | NA | 0.1034 | 0.3491 |

### F2 test

| Policy | n_bets | Bet frac | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI | Brier | Log-loss |
|---|---|---|---|---|---|---|---|---|
| A_baseline | 27983 | 0.2599 | +0.076647 | 7.3772 | 2.69% | 3.28% | 0.1005 | 0.3389 |
| B_ortho | 20292 | 0.1885 | +0.075539 | 8.5901 | 3.61% | 4.30% | 0.1005 | 0.3389 |
| C_lgbm | 23509 | 0.2184 | -0.010143 | -0.7628 | -0.05% | 1.12% | 0.1035 | 0.3544 |
| C_logit | 0 | 0.0000 | +0.000000 | 0.0000 | NA | NA | 0.1013 | 0.3440 |
| selected (B_ortho) | 20292 | 0.1885 | +0.075539 | 8.5901 | 3.61% | 4.30% | 0.1005 | 0.3389 |
| D_q75 | 0 | 0.0000 | +0.000000 | 0.0000 | NA | NA | 0.1013 | 0.3440 |
| D_posq75 | 0 | 0.0000 | +0.000000 | 0.0000 | NA | NA | 0.1013 | 0.3440 |
| D_posq85 | 0 | 0.0000 | +0.000000 | 0.0000 | NA | NA | 0.1013 | 0.3440 |

## 6. Ask-gap-injected F1/F2 stress (secondary)

### F1_stress (K=5 draws)

| Policy | n_bets | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI | Date 95% CI | Gid 95% CI |
|---|---|---|---|---|---|---|---|
| A_baseline | 32318 | +0.188288 | 16.3812 | 5.66% | 6.40% | [+0.052792, +0.060324] BHq 0.0040 | [+0.053288, +0.059785] BHq 0.0040 |
| B_ortho | 17237 | +0.169531 | 17.1715 | 9.49% | 10.61% | [+0.088963, +0.100714] BHq 0.0040 | [+0.089624, +0.100045] BHq 0.0040 |
| C_lgbm | 19832 | +0.104480 | 8.6125 | 5.33% | 6.73% | [+0.045380, +0.060415] BHq 0.0040 | [+0.046334, +0.059647] BHq 0.0040 |
| C_logit | 0 | +0.000000 | 0.0000 | NA | NA | NA | NA |
| selected | 17237 | +0.169531 | 17.1715 | 9.49% | 10.61% | [+0.088963, +0.100714] BHq 0.0040 | [+0.089624, +0.100045] BHq 0.0040 |

### F2_stress (K=5 draws)

| Policy | n_bets | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI | Date 95% CI | Gid 95% CI |
|---|---|---|---|---|---|---|---|
| A_baseline | 32952 | +0.196073 | 18.5409 | 5.67% | 6.36% | [+0.053449, +0.060552] BHq 0.0040 | [+0.053482, +0.060264] BHq 0.0040 |
| B_ortho | 19866 | +0.161949 | 16.7709 | 7.75% | 8.66% | [+0.072258, +0.083477] BHq 0.0040 | [+0.072436, +0.082612] BHq 0.0040 |
| C_lgbm | 18376 | +0.113842 | 9.8573 | 6.11% | 7.54% | [+0.053717, +0.069119] BHq 0.0040 | [+0.054306, +0.068519] BHq 0.0040 |
| C_logit | 0 | +0.000000 | 0.0000 | NA | NA | NA | NA |
| selected | 19866 | +0.161949 | 16.7709 | 7.75% | 8.66% | [+0.072258, +0.083477] BHq 0.0040 | [+0.072436, +0.082612] BHq 0.0040 |

## 7. F3 zero-refit Dec-2026 real-ask check (secondary)

F3 rows 5055 (NBA=4567, NHL=488). All F3 fitting uses historical rows only; selection is the F2 selection (strictly prior).

| Policy | n_bets | Mean daily LW | Total LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI | Brier |
|---|---|---|---|---|---|---|---|
| A_baseline | 571 | -0.012854 | -0.269940 | -3.9742 | -2.20% | -2.03% | 0.1086 |
| B_ortho | 370 | -0.013231 | -0.277857 | -4.9663 | -3.58% | -3.41% | 0.1086 |
| C_lgbm | 53 | +0.002590 | +0.054400 | 2.8133 | 5.31% | 5.68% | 0.1105 |
| C_logit | 0 | +0.000000 | +0.000000 | 0.0000 | NA | NA | 0.1081 |
| selected (B_ortho) | 370 | -0.013231 | -0.277857 | -4.9663 | -3.58% | -3.41% | 0.1086 |
| D_q75 | 0 | +0.000000 | +0.000000 | 0.0000 | NA | NA | 0.1081 |
| D_posq75 | 0 | +0.000000 | +0.000000 | 0.0000 | NA | NA | 0.1081 |
| D_posq85 | 0 | +0.000000 | +0.000000 | 0.0000 | NA | NA | 0.1081 |

## 8. Inference and multiplicity

- Full-family tests logged: 190 (roi/lw>0 date+gid for every policy x F1/F2/F3; paired roi/lw/logloss vs Model A date+gid for every non-baseline policy x F1/F2/F3; stress roi>0 date+gid for every stress policy x F1/F2). Min p=0.0010, min BH q=0.0040, min Holm q=0.1898; BH q<=0.05: 54; Holm q<=0.05: 0.
- F1 selected (source=B_ortho): ROI 5.07% dateCI [+0.043335, +0.058076] BHq 0.0040; gidCI [+0.043001, +0.057742] BHq 0.0040; LW +0.068742 dateCI [+0.056944, +0.080119] BHq 0.0040; pass_all=True.
- F2 selected (source=B_ortho): ROI 3.61% dateCI [+0.030995, +0.041020] BHq 0.0040; gidCI [+0.030687, +0.041258] BHq 0.0040; LW +0.075539 dateCI [+0.063062, +0.087025] BHq 0.0040; pass_all=True.
- F3 selected (source=B_ortho): ROI -3.58% dateCI [-0.064524, -0.007499] BHq 1.0000; gidCI [-0.056777, -0.012243] BHq 1.0000; LW -0.013231 dateCI [-0.024473, -0.002516] BHq 1.0000; pass_all=False.
- Improvement vs Model A (date-clustered): F1 roi +261.11 bps CI [+0.022123, +0.030120] BHq 0.0040 pass=True; logloss +0.000000 CI [+0.000000, +0.000000] BHq 1.0000 pass=False; F2 roi +91.81 bps CI [+0.007055, +0.011132] BHq 0.0040 pass=True; logloss +0.000000 CI [+0.000000, +0.000000] BHq 1.0000 pass=False.
- F3 selected ROI -3.58%, date CI [-0.064524, -0.007499] (CI>0: False); F3 improvement vs A -138.26 bps CI [-0.022075, -0.002318] BHq 1.0000 pass=False.

## 9. Pass/Fail gate

- **EDGE**: positive post-fee ROI in F1 and F2 with date- and gid-clustered 95% CI > 0 and BH q <= 0.05 (F1/F2-only flag: True) AND positive F3 real-ask ROI with date CI > 0 → False.
- **DEPLOYABLE FIX**: statistically significant paired OOS improvement over Model A in both folds (BH q <= 0.05) without ROI degradation, plus F3 ROI >= 0 or significant F3 improvement → False (roi_imp=True, logloss_imp=False, no_degrade=True, f3_improve=False).
- **NO EDGE**: F3 selected ROI -3.58%, Model A F3 ROI -2.20%, Model B F3 ROI -3.58%, Model C F3 ROI 5.31%.
- **Verdict: NO EDGE**.

## 10. Mechanism and caveats

- Historical `m_ask = ask - fair` is structurally zero on 96.7-97.4% of rows (price_source `translated_main_fair` makes ask equal fair), so the train-fold absorption slope beta is estimated from the ~3% of rows with a real markup, and the unconditional veto quantiles collapse to 0. On F3 the book proxy is the prior model `f_p_model`, so `m_ask` is nonzero on every row and both `e_book` and `m_ask` share the `-p_book` term — part of the quoted 0.5057 correlation is mechanical coupling, not pure adverse selection. The F1/F2 and F3 markups are therefore not the same statistical object; this is the same book-proxy asymmetry FBQ-283 flagged and it limits causal reading of beta.
- Model C is asked to extrapolate a markup feature that is ~0 in training but materially positive on F3; `logit(p_hat)` enters as a feature while `init_score = logit(ask)` anchors the head, so it can only deviate from the ask through learned residuals. Forward rows carry only `f_p_model` among the f_* block, so F3 Model-C predictions rest on ask/book/line/side/sport/market terms.
- F3 is a secondary zero-refit sanity check on 5055 legs; primary evidence is the full-season F1/F2 walk-forward. Stage-1 OOF predictions for the F1 inner validation block are the frozen FBQ-220/283 date-blocked OOF (within-season, disclosed). Maker ROI is a fee sensitivity only (no fill/adverse-selection model). No SQLite was opened; no bets, APIs, secrets, or git push.

## 11. Artifacts

- Script: `fbq294_ask_residual_orthogonalization_mm_absorbed_vs_orth_edge.py`; metrics: `...json`; this report: `...md`. No raw row-level prediction dumps retained, no SQLite, no bets/APIs/secrets, no git commit/push by this worker.
