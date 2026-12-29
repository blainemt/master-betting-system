# FBQ-710 — SLQ-077 Child #1: K-3 Staggered-Wave Bellman DP Partial-Hedge & Cash-Out Frontier

**Verdict: EDGE** | EDGE=True | DEPLOYABLE_FIX=False | confidence=coverage gate=True; WS3 n=5979, WS3_dates=10; BH-sig passing_r=[5.0, 10.0, 25.0]; see limitations.

EDGE=True denotes a CONDITIONAL exit/hedge log-wealth improvement vs H0/H_K1 under exact fees on verified staggered-wave F3 states; it is NOT a betting-ROI edge and NOT universal dominance.

## 1. Data, coverage and guardrails
- F3 real two-sided quote_time_log + settled results.jsonl: quote_files=523, rows=3,032,158, unique_legs=68,645, quote_ET_dates=25 (2026-12-03..2026-12-27); results rows=31,540, settled_ET_dates=24; Dec valid settled ticker-sides=61,904 / legs=30,952 over 20 ET dates (full F3 coverage gate=True).
- ET slate_date from game_start_utc -> America/New_York only (no raw UTC [:10] slicing); Nov 28-29, Out/DNP, void/scalar excluded; translated_main_fair used=0; exact Kalshi ceil taker fee ceil(7*p*(1-p))/100; spread <= 0.05; zero maker-priced ROI/EDGE claims (maker_fill_simulator/shadow_sim has <15 ET dates; not invoked).
- F3 K-3 panel: n=52,239 across 17 ET dates (2026-12-03..2026-12-23); structures={'WS21_A_then_BC': 16896, 'WS21_AB_then_C': 15090, 'SIM': 14274, 'WS3': 5979}; structure dates={'WS3': 10, 'WS21_A_then_BC': 15, 'WS21_AB_then_C': 14, 'SIM': 17}; K_counts={'4': 17471, '5': 17384, '7': 17384}; spread_bands={'le2c': 28195, '3to5c': 24044}; joint_win=0.054691 vs implied=0.058044; realized yA/yB/yC=0.398917/0.376539/0.371236 vs pA/pB/pC=0.397259/0.377698/0.378862; median quote age A/B/C=20.65/20.65/20.65 min.
- F1/F2 historical dual-baseline: 2023-24 has zero real-vig p_model rows; F1 test=2024-25, F2 test=2025-26 (expanding seasons, no gid overlap); usable NCAAB book_game_contract rows=33,666; translated_main_fair excluded=631,421; fair==ask rate=0.0.

## 2. Exact fee, hedge and Bellman DP definitions
- A ticket pays $1 per unit only if all 3 remaining legs A,B,C win. A NO hedge on leg j at real no_ask q_j costs k_j=q_j+ceil(7*q_j*(1-q_j))/100 per contract if the leg wins, and pays b_j=1-k_j if the leg loses. Wealth is w0=1/r (r = payout/wealth concentration).
- H0_HOLD: hold to expiry. H1_RFQ_CASHOUT(h): cash out at T0 at g=pA*pB*pC*(1-h) with exact CoS-093A floor_to_centicent fee. H3_SIM: simultaneous optimal NO hedge on A,B,C at T0 (8-state log-wealth Newton). H_K1_ONLY: wait until A and B both win, then K-1 Kelly hedge on C at t2. H_K2_AFTER_A: wait for A to win, then exact 2-stage Bellman DP on B,C at t1/t2. H3_DP: 3-stage backward-induction Bellman DP (stage 3 K-1 Kelly on C, stage 2 hedge on B, stage 1 hedge on A); zero lookahead: each stage forecasts continuation with decision-time quotes and realizes t1/t2 hedges with new quotes.
- Wave structures: WS3 (set_A<start_B and set_B<start_C), WS21_A_then_BC (A resolves first; B,C overlap), WS21_AB_then_C (A,B overlap; C late), SIM (all overlap). Promotion gate evaluates WS3.

## 3. Main WS3 staggered-wave frontier (ALL spread band)
| r | H0 dlog | H3_DP dlog | H_K1 dlog | H_K2_afterA dlog | H3_SIM dlog | H1 h=6% dlog | DP-H0 delta [95% date CI] q_bh | DP-K1 delta [95% date CI] q_bh |
|---:|---:|---:|---:|---:|---:|---:|---|---|
| 0.5 | 0.02584 | 0.02640 | 0.02729 | 0.02686 | 0.02570 | 0.02567 | +0.00056 [-0.00189,+0.00402] q=0.7335 | -0.00089 [-0.00321,+0.00152] q=0.6431 |
| 1.0 | 0.04417 | 0.04840 | 0.04869 | 0.04866 | 0.04543 | 0.04880 | +0.00423 [-0.00102,+0.01161] q=0.1715 | -0.00029 [-0.00583,+0.00523] q=0.9820 |
| 2.0 | 0.07001 | 0.08768 | 0.08246 | 0.08580 | 0.07506 | 0.08982 | +0.01767 [+0.00878,+0.02995] q=0.0011 | +0.00522 [-0.00462,+0.01501] q=0.3548 |
| 5.0 | 0.11418 | 0.17019 | 0.15046 | 0.16106 | 0.12904 | 0.18849 | +0.05601 [+0.04045,+0.07146] q=0.0011 | +0.01972 [+0.00868,+0.03395] q=0.0011 |
| 10.0 | 0.15280 | 0.25488 | 0.22053 | 0.24082 | 0.17904 | 0.31212 | +0.10207 [+0.07648,+0.12540] q=0.0011 | +0.03435 [+0.01984,+0.05595] q=0.0011 |
| 25.0 | 0.20762 | 0.39081 | 0.33507 | 0.37046 | 0.25277 | 0.56259 | +0.18319 [+0.14638,+0.21758] q=0.0011 | +0.05574 [+0.04026,+0.08118] q=0.0011 |

## 4. Wave-structure comparison (r=5, ALL band, paired date-cluster CIs)
| structure | n | dates | policy | dlog mean | dlog 95% date CI | excess EV vs H0 | CVaR95 dd |
|---|---:|---:|---|---:|---|---:|---:|
| WS3 | 5979 | 10 | H0_HOLD | 0.11418 | [+0.07895,+0.14443] | +0.00000 | -0.0000 |
| WS3 | 5979 | 10 | H3_DP | 0.17019 | [+0.13294,+0.20411] | -0.00597 | 0.0187 |
| WS3 | 5979 | 10 | H_K1_ONLY | 0.15046 | [+0.11274,+0.19056] | -0.00192 | -0.0000 |
| WS3 | 5979 | 10 | H_K2_AFTER_A | 0.16106 | [+0.12482,+0.19766] | -0.00596 | -0.0000 |
| WS3 | 5979 | 10 | H3_SIM | 0.12904 | [+0.09444,+0.15724] | -0.00375 | 0.1382 |
| WS3 | 5979 | 10 | H1_RFQ_CASHOUT_h0.06 | 0.18849 | [+0.15660,+0.21599] | -0.00921 | -0.0010 |
| WS21_A_then_BC | 16896 | 15 | H0_HOLD | 0.09958 | [+0.08557,+0.11767] | +0.00000 | -0.0000 |
| WS21_A_then_BC | 16896 | 15 | H21_AFTER_A_SIM | 0.12941 | [+0.11193,+0.15034] | +0.00012 | 0.0789 |
| WS21_A_then_BC | 16896 | 15 | H3_SIM | 0.11823 | [+0.10195,+0.13782] | -0.00198 | 0.1126 |
| WS21_A_then_BC | 16896 | 15 | H1_RFQ_CASHOUT_h0.06 | 0.17870 | [+0.16118,+0.19489] | -0.00391 | -0.0012 |
| WS21_AB_then_C | 15090 | 14 | H0_HOLD | 0.10188 | [+0.08366,+0.11824] | +0.00000 | -0.0000 |
| WS21_AB_then_C | 15090 | 14 | H_K1_ONLY | 0.13483 | [+0.11259,+0.15276] | -0.00047 | -0.0000 |
| WS21_AB_then_C | 15090 | 14 | H3_SIM | 0.12532 | [+0.10648,+0.14179] | -0.00077 | 0.0978 |
| WS21_AB_then_C | 15090 | 14 | H1_RFQ_CASHOUT_h0.06 | 0.18531 | [+0.16840,+0.20336] | -0.00162 | -0.0012 |
| SIM | 14274 | 17 | H0_HOLD | 0.08523 | [+0.07714,+0.09627] | +0.00000 | -0.0000 |
| SIM | 14274 | 17 | H3_SIM | 0.10310 | [+0.09141,+0.11554] | -0.00085 | 0.1125 |
| SIM | 14274 | 17 | H1_RFQ_CASHOUT_h0.06 | 0.16549 | [+0.15148,+0.18172] | -0.00032 | -0.0013 |

## 5. Cash-out haircut frontier (WS3, ALL band, r=5)
| h_exit | H1 dlog | H3_DP - H1 delta [95% date CI] | q_bh |
|---:|---:|---|---:|
| 0.00 | 0.19770 | (contrast not pre-registered at this h) | - |
| 0.06 | 0.18849 | -0.01830 [-0.03492,-0.00446] | 0.0157 |
| 0.10 | 0.18223 | (contrast not pre-registered at this h) | - |
| 0.15 | 0.17427 | -0.00408 [-0.02090,+0.01040] | 0.6285 |
| 0.25 | 0.15786 | (contrast not pre-registered at this h) | - |

## 6. Dual baseline: F1/F2 historical vs F3 Kalshi mid/ask
- **F1 test=2024-25** (train=['2023-24']): legs n=16,950, dates=149, Brier model/market=0.236965/0.225701 skill=-0.049905, post-fee ROI model select(p_model>p_market)={'n': 14962, 'hit_rate': 0.55133, 'roi_post_fee': -0.066207, 'roi_pre_fee': -0.034663}, all-bet={'n': 16950, 'hit_rate': 0.573097, 'roi_post_fee': -0.061673, 'roi_pre_fee': -0.031586}; 3-leg tickets n=6592, Brier skill=-0.046087 CI=[0.004662, 0.00932].
- **F2 test=2025-26** (train=['2023-24', '2024-25']): legs n=16,716, dates=145, Brier model/market=0.241559/0.226847 skill=-0.064855, post-fee ROI model select(p_model>p_market)={'n': 15035, 'hit_rate': 0.544729, 'roi_post_fee': -0.083709, 'roi_pre_fee': -0.053017}, all-bet={'n': 16716, 'hit_rate': 0.563951, 'roi_post_fee': -0.077721, 'roi_pre_fee': -0.048168}; 3-leg tickets n=6536, Brier skill=-0.070422 CI=[0.007752, 0.012866].
- **F3 Kalshi baseline** complete-model rows=29229/52239 over 17 ET dates: ticket model vs Kalshi mid: n=29229 Brier skill=-0.04663 Brier diff CI=[0.001072, 0.002808]; vs Kalshi ask Brier skill=-0.045534; leg ROI model select vs Kalshi real ask={'n': 45242, 'hit_rate': 0.369325, 'roi_post_fee': -0.058791, 'roi_pre_fee': -0.023826}; all-bet={'n': 87687, 'hit_rate': 0.381847, 'roi_post_fee': -0.048964, 'roi_pre_fee': -0.01401}.

## 7. Creative variable expansion (strict chronological expanding OOS, r=5)
| variable | direction | n OOS | dates | DP-K1 delta | 95% date CI | p_date | BH q |
|---|---|---:|---:|---:|---|---:|---:|
| wave_gap_min | high | 5307 | 7 | +0.02177 | [+0.00963,+0.03958] | 0.0005 | 0.0010833333333333333 |
| hedge_friction | low | 3408 | 7 | +0.01324 | [+0.00362,+0.03036] | 0.0005 | 0.0010833333333333333 |
| box_prior14d_total | high | 1275 | 1 | +0.00070 | [+0.00000,+0.00070] | 0.7340 | 0.7896827586206896 |

## 8. Thresholds, multiplicity, counterargument
- Closed-form r* table (selected p=0.35/0.50, s=2c/5c): DP>H0={'0.35': {'0.01': 0.1227, '0.02': 0.1476, '0.03': 0.1748, '0.05': 0.2306}, '0.5': {'0.01': 0.1085, '0.02': 0.1305, '0.03': 0.1546, '0.05': 0.2008}}; DP>K1={'0.35': {'0.01': 0.3714, '0.02': 0.4606, '0.03': 0.5539, '0.05': 0.7533}, '0.5': {'0.01': 0.2271, '0.02': 0.2773, '0.03': 0.3284, '0.05': 0.4398}}.
- Empirical WS3 ALL crossings (date CI>0 & BH q<=0.05): {'H3_DP_MINUS_H0|WS3|ALL': [2.0, 5.0, 10.0, 25.0], 'H3_DP_MINUS_H0|WS3|le2c': [2.0, 5.0, 10.0, 25.0], 'H3_DP_MINUS_H0|WS3|3to5c': [2.0, 5.0, 10.0, 25.0], 'H3_DP_MINUS_K1|WS3|ALL': [5.0, 10.0, 25.0], 'H3_DP_MINUS_K1|WS3|le2c': [5.0, 10.0, 25.0], 'H3_DP_MINUS_K1|WS3|3to5c': [5.0, 10.0, 25.0]}.
- Multiplicity: tests=312, BH<=0.05=194, Holm<=0.05=0, cells=594, too_short_cells=180.
- Counterargument: r=2.0 H3_DP_MINUS_H1_006=-0.00214 CI[-0.00822,+0.00224] q=0.415; r=2.0 H3_DP_MINUS_K2_AFTER_A=+0.00187 CI[-0.00305,+0.00818] q=0.521; r=2.0 H3_DP_MINUS_H3_SIM=+0.01262 CI[+0.00454,+0.02244] q=0.001; r=2.0 H3_DP_MINUS_K1=+0.00522 CI[-0.00462,+0.01501] q=0.355; r=5.0 H3_DP_MINUS_H1_006=-0.01830 CI[-0.03492,-0.00446] q=0.016; r=5.0 H3_DP_MINUS_K2_AFTER_A=+0.00913 CI[-0.00040,+0.02207] q=0.097; r=5.0 H3_DP_MINUS_H3_SIM=+0.04114 CI[+0.02494,+0.05782] q=0.001; r=5.0 H3_DP_MINUS_K1=+0.01972 CI[+0.00868,+0.03395] q=0.001; r=10.0 H3_DP_MINUS_H1_006=-0.05724 CI[-0.08351,-0.03519] q=0.001; r=10.0 H3_DP_MINUS_K2_AFTER_A=+0.01406 CI[-0.00194,+0.03608] q=0.139; r=10.0 H3_DP_MINUS_H3_SIM=+0.07584 CI[+0.05142,+0.10071] q=0.001; r=10.0 H3_DP_MINUS_K1=+0.03435 CI[+0.01984,+0.05595] q=0.001; H1_h6_MINUS_H0=+0.07431 CI[+0.05336,+0.10355] q=0.001
- Verdict detail: H3_DP beats both H0_HOLD and H_K1_ONLY on paired E[log W] with 95% ET-date-clustered CI > 0 and BH q<=0.05 at r in [5.0, 10.0, 25.0] on WS3 ALL (conditional exit/hedge log-wealth edge under exact fees; NOT betting-ROI edge, NOT universal policy dominance).

## 9. Limitations and artifacts
- Limitations: WS3 staggered-wave subset has 10 ET dates (too_short<14 flag on WS3 cells) and is a seeded sample, not full enumeration; early K-3 legs are drawn from already-settled winners before T_anchor (can span prior ET dates) and K in {4,5,7}; H1 RFQ haircut is a stress grid, not live observed RFQ quotes; WS21/SIM sequential policies are restricted to what is executable pregame; F1/F2 real-vig usable p_model rows exist only for NCAAB book_game_contract in 2024-25/2025-26 (2023-24 zero); no maker-priced claims.
- Artifacts: script `research/freebuff_runs/fbq710_slq077_c1_k_minus_3_staggered_wave_bellman_dp_partial_hedge_frontier.py`, report `research/freebuff_runs/fbq710_slq077_c1_k_minus_3_staggered_wave_bellman_dp_partial_hedge_frontier.md`, metrics `research/freebuff_runs/fbq710_slq077_c1_k_minus_3_staggered_wave_bellman_dp_partial_hedge_frontier.json`, OOS preds `research/freebuff_runs/fbq710_slq077_c1_k_minus_3_staggered_wave_bellman_dp_partial_hedge_frontier_preds.csv`.
- Runtime: 72.41 s; no SQLite writes, no live orders/API calls, no credential reads, no git commit/push.
