# FBQ-283 — Adversarial Edge-Conditioned Ask-Gap Simulation & Direct Differentiable Kelly Log-Wealth Head

Generated: 2026-12-23T03:30:43. Study: FBQ-283. **Verdict: NO EDGE**.

## 1. Hypothesis and design

FBQ-266 (edge-independent empirical ask-gap injection, `ask_sim=book_fair+gap_draw`) and FBQ-267 (epistemic-ball minimax Kelly) both collapsed on zero-refit Dec-2026 real Kalshi asks (FBQ-266 gap_lgbm F3 ROI -1.51%, total log-growth -1.779132; FBQ-267 robust k=0.25 F3 ROI -1.50%). Hypothesis: the real ask-gap is adversarially correlated with apparent model edge, so training under edge-proportional gap stress `gap_sim = g0 + gamma*max(0, p_hat-book_fair)`, gamma in {0,0.25,0.50,0.75,1.0}, plus a mirage cap `veto if p_hat-p_ask > e_max`, e_max in {0.04,0.06,0.08,0.12,inf}, fixes the collapse without losing F1/F2 log-growth.

- Stage-1 frozen FBQ-220/250 stack (nested K=3 date-blocked OOF, Brier simplex weights; F2 weights for F3), identical to FBQ-266/267. Stage-1 predictions cached in `fbq283_work/stage1_cache.npz`.
- Stage-2 differentiable fee-adjusted Kelly heads maximize `sum log(1+f*r_net)-0.01*sum f^2`, `f in [0,0.25]`, `cost=ask+exact taker fee`, `r_net=(hit-cost)/cost`. Heads per gamma: monotonic LightGBM custom grad/hess (+edge, -ask_gap, -sigma_ens; 150 rounds), L-BFGS logistic parametric head, PyTorch MLP head (FBQ-250 code; clean+2 adversarial draws, deterministic subsample <=300000 rows). Training rows per gamma: clean + K=3 adversarial draws sharing the same base FBQ-215 gap draws across gammas (FBQ-266 used K=5; K=3 here for compute parity across the gamma grid).
- (gamma, e_max) selected **per fold strictly on train folds**: argmax train mean daily log-wealth under gamma_eval=0.75 stress (K=3 shared draws, LGBM head). The same rule on the all-historical panel selects the F3 combo; the F2-selected combo applied to F3 heads is reported as a sensitivity. F3 real asks are never used for fitting or selection (diagnostic slope/deciles are reported only).
- Evaluation: F1/F2 clean (actual book asks) and adversarial stress gamma_eval=0.75 (K=3 draws averaged per row); F3 zero-refit real Kalshi asks (Dec-2026 panel, NBA/NHL). Exact taker fee `ceil(0.07*p*(1-p)*100)/100`; maker-fee ROI (`ceil(0.0175*...)`) reported as sensitivity on clean/F3. Date- and gid-clustered bootstrap B=1000; BH+Holm across all logged tests (headline single + paired + full gamma x e_max clean grid ROI tests).

## 2. Data and fixed split

Read-only derived parquets via the frozen FBQ-220 builder (NBA/NHL/NFL 80-99% prior slice; forward NBA/NHL real asks). Nov 28-29 excluded; zero gid overlap and strict chronology asserted in-script. Book-fair proxy: historical `fair`; F3 `p_prior=f_p_model` (raw forward `fair==ask` on 99.1% of rows, so no independent book quote exists — same convention as FBQ-266/267).

| Fold | Train | Test | n_train | n_test | Test by sport |
|---|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | 99641 | 112327 | NBA=110641, NFL=1610, NHL=76 |
| F2 | 2023-24,2024-25 | 2025-26 | 211968 | 107661 | NBA=105992, NFL=1598, NHL=71 |

Stage-1 calibration: F1 test Brier 0.1026 ECE 0.0050; F2 test Brier 0.1005 ECE 0.0009; F3 Brier 0.1086 ECE 0.0151 (n=5055).

## 3. Forensic diagnostic (no F3 refitting)

Definitions: `e_book=p_hat-p_book`, `gap=p_ask-p_book`, `e_ask=p_hat-p_ask`. OLS slopes are of gap on e_book (and on max(0,e_book)).

| Panel | n | Pearson corr(e_book,gap) | Spearman | OLS slope gap~e_book | OLS slope gap~max(0,e_book) | Mean e_book | Mean gap | Flat ROI (all rows) |
|---|---|---|---|---|---|---|---|---|
| F1_test | 112327 | 0.1529 | 0.1043 | 0.0294 | 0.0705 | -0.003201 | +0.001037 | -2.00% |
| F2_test | 107661 | 0.1616 | 0.1074 | 0.0258 | 0.0547 | -0.001125 | +0.000856 | -1.69% |
| F3_fwd | 5055 | 0.5057 | 0.2135 | 0.2957 | 0.5668 | -0.014700 | +0.004871 | -2.74% |
| F3_NBA | 4567 | 0.4160 | 0.1516 | 0.2243 | 0.4831 | -0.011292 | +0.005768 | -2.83% |
| F3_NHL | 488 | 0.8706 | 0.7928 | 0.8837 | 2.9976 | -0.046588 | -0.003524 | -1.95% |

Interpretation must respect the book proxy difference (hist `fair` vs F3 prior-model proxy): the F3 slope/correlation measures how the real ask sits relative to the prior model when the stacked model disagrees with that prior, not a pure stale-quote effect. Full decile tables are in the JSON (`diagnostic`). Key F3 deciles by apparent edge `p_hat-p_ask`:

| Decile (p_hat-p_ask) | n | Hit rate | Mean p_hat | Mean p_ask | Mean gap (ask-book) | Mean e_book | Flat post-fee ROI |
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

F3 bets-only (p_hat>cost, n=571): hit rate 0.8581 vs mean p_hat (all rows) 0.8681; flat ROI -2.20%. See JSON for deciles by e_book and per-sport splits.

## 4. Train-fold selection (gamma, e_max)

| Scope | gamma | e_max | Train stressed mean daily log-wealth of selected cell |
|---|---|---|---|
| F1 | 0.0 | inf | +0.662232 |
| F2 | 0.75 | inf | +0.704579 |
| F3all | 0.25 | inf | +0.656756 |

Caveat: selection evaluates Stage-2 heads on their own training rows (Stage-1 OOF predictions, adversarially re-priced asks), mirroring FBQ-267's train-OOF tuning of k; it is train-only but in-sample at Stage-2 level. Full 25-cell selection tables are in the JSON. Note e_max=inf was selected in all three scopes: on train folds the mirage veto never helped stressed log-wealth (clean-grid caps also degrade F1/F2 ROI monotonically as e_max tightens; see JSON `grid_clean`).

## 5. OOS F1/F2 results (selected adversarial head vs baselines)

### F1_clean

| Policy | n_bets | Mean f | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI |
|---|---|---|---|---|---|---|
| adv_lgbm_sel | 112327 | 0.0230 | +0.255592 | 6.5759 | 2.36% | 2.79% |
| adv_lgbm_g0_inf | 112327 | 0.0230 | +0.255592 | 6.5759 | 2.36% | 2.79% |
| lbfgs_sel | 112327 | 0.0129 | +0.006869 | 0.2814 | 0.38% | 0.91% |
| torch_sel | 112327 | 0.0160 | +0.097405 | 3.4675 | 1.31% | 1.78% |
| analytic_kelly | 27194 | 0.0089 | +0.243311 | 9.9132 | 4.93% | 5.50% |
| flat_threshold | 27194 | 0.0048 | +0.065792 | 6.0086 | 2.46% | 3.12% |

### F1_stress075

| Policy | n_bets | Mean f | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI |
|---|---|---|---|---|---|---|
| adv_lgbm_sel | 112327 | 0.0328 | +0.666098 | 11.6698 | 5.24% | NA |
| adv_lgbm_g0_inf | 112327 | 0.0328 | +0.666098 | 11.6698 | 5.24% | NA |
| lbfgs_sel | 112327 | 0.0184 | +0.455004 | 9.2146 | 6.90% | NA |
| torch_sel | 112327 | 0.0252 | +0.516815 | 9.9545 | 5.55% | NA |
| analytic_kelly | 26921 | 0.0109 | +0.381015 | 16.9251 | 6.42% | NA |
| flat_threshold | 26921 | 0.0048 | +0.116082 | 12.8630 | 4.24% | NA |

### F2_clean

| Policy | n_bets | Mean f | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI |
|---|---|---|---|---|---|---|
| adv_lgbm_sel | 107661 | 0.0344 | +0.511843 | 8.2404 | 3.41% | 3.85% |
| adv_lgbm_g0_inf | 107661 | 0.0346 | +0.506424 | 8.1135 | 3.38% | 3.82% |
| lbfgs_sel | 107661 | 0.0164 | +0.073260 | 2.3940 | 1.24% | 1.82% |
| torch_sel | 107661 | 0.0226 | +0.146565 | 3.4275 | 1.79% | 2.38% |
| analytic_kelly | 27983 | 0.0113 | +0.286738 | 11.4066 | 4.73% | 5.23% |
| flat_threshold | 27983 | 0.0052 | +0.076647 | 7.3772 | 2.69% | 3.28% |

### F2_stress075

| Policy | n_bets | Mean f | Mean daily LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI |
|---|---|---|---|---|---|---|
| adv_lgbm_sel | 107661 | 0.0366 | +0.739985 | 13.1978 | 5.19% | NA |
| adv_lgbm_g0_inf | 107661 | 0.0372 | +0.742733 | 13.1669 | 5.17% | NA |
| lbfgs_sel | 107661 | 0.0195 | +0.458436 | 8.6859 | 6.86% | NA |
| torch_sel | 107661 | 0.0255 | +0.492387 | 8.8180 | 5.56% | NA |
| analytic_kelly | 27000 | 0.0123 | +0.371945 | 18.4600 | 5.76% | NA |
| flat_threshold | 27000 | 0.0050 | +0.121228 | 14.9525 | 4.33% | NA |

## 6. F3 zero-refit Dec-2026 real-ask check (secondary)

F3 rows 5055 (NBA=4567, NHL=488). Selected (all-hist train): gamma=0.25, e_max=inf. F2-selected combo on F3 heads: gamma=0.75, e_max=inf, ROI -1.52%.

| Policy | n_bets | Mean f | Mean daily LW | Total LW | Sharpe (ann.) | Fee-adj ROI | Maker ROI |
|---|---|---|---|---|---|---|---|
| adv_lgbm_sel | 5055 | 0.0156 | -0.090246 | -1.895170 | -4.2922 | -1.50% | -1.37% |
| adv_lgbm_f2selcombo | 5055 | 0.0154 | -0.087662 | -1.840902 | -4.4365 | -1.52% | -1.40% |
| adv_lgbm_g0_inf | 5055 | 0.0151 | -0.087434 | -1.836106 | -4.2737 | -1.54% | -1.43% |
| lbfgs_sel | 5055 | 0.0136 | -0.074014 | -1.554290 | -6.1868 | -2.08% | -1.93% |
| torch_sel | 5055 | 0.0142 | -0.072528 | -1.523097 | -5.0804 | -1.80% | -1.66% |
| analytic_kelly | 571 | 0.0039 | -0.023581 | -0.495194 | -3.4077 | -2.12% | -2.00% |
| flat_threshold | 571 | 0.0023 | -0.012854 | -0.269940 | -3.9742 | -2.20% | -2.03% |

Full clean gamma x e_max grid on F3 (diagnostic only, never used for selection): ROI range -2.08% to -1.50%; 0/25 cells with positive point ROI. Best cell: g0.25_e0.08 (-1.50%). No grid cell has a date-clustered 95% CI above zero. See JSON `grid_clean.F3` and date-clustered ROI tests in `multiplicity.tests` (prefix `grid_`).

## 7. Inference and multiplicity

- Tests logged: 269 (headline ROI/LW>0 date+gid, paired LW/Sharpe vs baselines, F3 paired ROI improvement, and 75 clean-grid ROI date tests). Min p=0.0010, min BH q=0.0017, min Holm q=0.2687; BH q<=0.05: 165; Holm q<=0.05: 0.
- Selected-head clean tests: F1 ROI est 2.36% dateCI [+0.020196, +0.026881] BHq 0.0017 pass=True; LW est +0.255592 BHq 0.0017 pass=True; F2 ROI est 3.41% dateCI [+0.030442, +0.037605] BHq 0.0017 pass=True; LW est +0.511843 BHq 0.0017 pass=True
- F3 selected ROI -1.50%, date CI [-0.033862, +0.006123] (CI>0: False). Improvement vs gamma=0 head: +4.8 bps, paired date CI [-0.001772, +0.002211] (pass>=150bps & CI>0: False).
- Gap-stressed Sharpe (selected vs gamma=0): F1 sel 11.6698 vs g0 11.6698 (not degraded: True); F2 sel 13.1978 vs g0 13.1669 (not degraded: True).

## 8. Pass/Fail gate

- **EDGE**: selected head positive OOS ROI & log-growth in F1 and F2 (BH q<=0.05, date CI>0, incl. stressed LW) AND positive F3 ROI with date CI>0 -> False.
- **DEPLOYABLE FIX**: F3 ROI >= 0% OR improvement >= +150 bps vs gamma=0 with paired date CI>0, without degrading F1/F2 stressed Sharpe vs gamma=0 -> False.
- **NO EDGE**: F3 ROI remains negative across train-selected settings (selected -1.50%; F2-combo -1.52%; gamma=0 -1.54%; full grid -2.08%..-1.50%, 0/25 positive).
- **Verdict: NO EDGE**.

## 9. Mechanism and caveats

- The adversarial term widens simulated asks exactly where the model disagrees with the book, teaching all three differentiable heads to shrink stakes on mirage edges; the e_max veto additionally zeroes the largest apparent edges. Empirically here neither mechanism transfers: F1/F2 clean ROI varies by only ~0.1pp across gamma at e_max=inf and caps hurt monotonically, while on F3 every gamma x e_max cell is negative (best -1.50%, essentially the FBQ-266/267 collapse level). The diagnostic slope (F3 slope on max(0,e_book) 0.57 vs ~0.05-0.07 historically) is therefore not a sufficient explanation — or not exploitable by stake-sizing alone: F3 flat ROI is negative in *every* apparent-edge decile (best decile -0.10%), top-decile hits (84.4%) trail p_hat (89.2%) by ~5pp yet vetoing large edges still worsens weighted ROI because the remaining book is uniformly negative after fees.
- Proxy asymmetry is first-order for the diagnostic: F3 book = prior-model probability (mean e_book -1.5pp; NHL -4.7pp with corr 0.87 on only 488 rows and zero edge>cost bets), reflecting Stage-1/forward feature shift (forward legs lack most `f_*` features) at least as much as stale quotes. The historical slopes (~0.06) use true book `fair`. Do not read the F3 slope as a structural Kalshi parameter.
- F3 is a secondary zero-refit sanity check on 5,055 legs (21 dates); primary evidence is the full-season F1/F2 walk-forward. Stage-2 selection is train-only but Stage-2-in-sample (see Section 4). K_AUG=3 (vs FBQ-266's 5) and the torch subsample are compute adaptations disclosed here; gamma=0 LGBM here is therefore an FBQ-266-style comparator, not an exact replication (its F3 ROI -1.54% vs FBQ-266's -1.51% is close). Maker ROI is a fee sensitivity only (no fill/adverse-selection model). No SQLite was opened.

## 10. Artifacts

- Script: `fbq283_adversarial_edge_conditioned_ask_gap_differentiable_kelly.py`; metrics: `fbq283_adversarial_edge_conditioned_ask_gap_differentiable_kelly.json`; this report: `fbq283_adversarial_edge_conditioned_ask_gap_differentiable_kelly.md`. Cache: `fbq283_work/stage1_cache.npz`, `fbq283_work/diagnostic_partial.json`. No raw prediction dumps retained, no bets/APIs/secrets, no git commit/push by this worker. (Report rendered from the completed JSON payload by `fbq283_work/render_report.py` after a formatting-only crash in the training script's MD step; training/selection/evaluation numbers in the JSON are unaffected.)
