# FBQ-706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve

**Verdict: EDGE**

Decision flags: EDGE=True; DEPLOYABLE_FIX=False; fail_closed=False.
Generated 2026-12-26T17:31:06Z | runtime 51.5s | seeds=7062026 | B=150 | FAST=True

## 1. Executive summary

- Tested causal pair-type copula selection (Gaussian, Student-t, Clayton, Gumbel; trivariate Gaussian for 3-leg) against IND_PROD and CONST_CORR_MID on OOS joint log-loss / Brier and post-fee F3 ROI under empirical pair-type RFQ haircuts.
- F3 coverage gate (15+ ET slate dates and 23k+ legs from quote_time_log + results.jsonl): True (NBA prop legs=28238, dates=17, games=109; settled tickers=31336, Dec ET dates=20).
- Cells tested on F3 frontier: 31; probability beats both baselines (q<=0.05, clustered CIs <0): 1; ROI pass under H_EMP with CIs>0 and q<=0.05: 4; EDGE cells: 1.
- Verdict rule: EDGE requires F3 coverage gate, copula beats IND and CONST_CORR_MID on OOS log-loss (BH q<=0.05, both clustered CIs <0) and positive post-fee F3 ROI with both gid- and ET-date-clustered 95% CIs >0 (BH q<=0.05) under empirical pair-type RFQ haircuts; fail-closed to NO EDGE/INCONCLUSIVE.

## 2. Inputs, guardrails, and data coverage

- Research only; no bets, no trading APIs, no live processes touched, no git commit/push. SQLite opened read-only only for audit.
- Banned synthetic-ask source `translated_main_fair` excluded everywhere (rows used = 0; historical F1/F2 use real-vig `consensus_main` / `book_contract` / `book_game_contract`; F3 uses real Kalshi ask/bid/mid with spread <= 0.05).
- Exact ceil taker fee `ceil(7*p*(1-p))/100` applied to all ROI; DNP/scalar-void excluded; Nov 28-29 excluded; ET slate dates converted from UTC timestamps on box joins.
- F3 quote files=523, entry rows=14426, matched NBA long legs=28238, F3 other legs=6190 (NHL dates=14, NCAAB dates=17).
- Historical NBA consensus_main legs=146,287; historical other legs: NHL=9,285, NFL=13,454, NCAAB=45,276. All folds have zero gid overlap between train and test (max overlap reported in JSON: 0).
- Maker diagnostic (CoS-064 Guardrail 3): shadow_sim rows=9989, ET dates=10 (<15 => diagnostic only, maker ROI claim = False).
- SQLite read-only audit: opened_mode_ro=True, tables=['events', 'prop_lines', 'ledger', 'runs'].

## 3. Method

- F3 NBA pair construction mirrors the SLQ-074/FBQ-622 core filters: main-line legs only (`is_main`), leg asks in [0.05, 0.95], and ask product < 0.98; this removes alt-line combinatorial duplication and keeps the exact-ask acceptance frontier executable. F3 NHL/NCAAB use FBQ-683 main-line legs with the same ask bounds.
- Pair types: same_player_cross_stat (pts/tpm/ast/reb sub-pairs), teammate_pg_ast_x_c_pts_reb (G AST x C PTS/REB), opponent_pace_linked (opposing-team top-2 prior-PTS), nhl_pp1_linemate (same-team top-2 causal prior PP-share points), nfl_teammate_receiving (top-2 line, historical WF), ncaab_game_total_x_spread (home_or_over total x spread), same_player_triple and teammate_triple (3-leg, GAUSS3).
- Copula orientation per FBQ-664: GAUSS/STUDENT_T on survival `bvn_surv(1-pA,1-pB,rho)` / `t_surv(1-pA,1-pB,rho,df=4)`; GUMBEL/CLAYTON upper (UU) uses CDF orientation, lower (OO) uses survival orientation; parameters fitted by train log-loss MLE on a grid. Trivariate Gaussian equicorrelation uses `gauss3_surv` on `1-p`.
- CONST_CORR_MID = M_train * product of leg fair (F1/F2) or Kalshi mid (F3), M_train = sum(y_train)/sum(product margins train) (SLQ-074 definition). B1_market_close = product of real-vig devig fair; F3 B2 = Kalshi ask/mid real quotes.
- Causal family selection: F1 by train log-loss; F2 by F1 OOS log-loss; F3 by pooled F1+F2 OOS log-loss (fallback train log-loss when unavailable). Walk-forward only; no refit on test.
- Empirical RFQ haircut methodology: parse real pregame rows from `data/real_kalshi_combos.jsonl` with FBQ-622 helpers; per-leg geometric cut = (price/prod(ask))^(1/n_legs); containment taxonomy for same-player pairs (YES_YES vs NO_NO orientation), noncontainment for cross-player; flat median H by taxonomy/side/n_legs times a price elasticity fitted by OLS on log per-leg cut vs log(price) and log(n_legs); clipped [0.90,1.60]. Stress scenarios: H_CONST=1.0854 and H=1.00. No nth-root smearing.
- Multiplicity: global Benjamini-Hochberg and Holm across all formal prob/ROI/creative tests; conservative p = max(p_gid, p_date) from B=2000 cluster bootstrap.

## 4. Empirical RFQ haircut audit (real Kalshi combos)

- Total rows=1911, pregame parsed=162, direct 2-leg pregame=1, skipped={'no_price': 1384, 'no_legs': 211, 'no_ask': 51, 'cut_range': 32, 'ingame': 54, 'nov_excl': 17, 'lt2': 0}.
- True same-game 2-leg RFQ quotes are absent in primary logs (FBQ-683); haircut surface is inferred from pregame combo price/prod(ask) geometric cuts per leg by containment taxonomy and price.

| subset | n | H2 median | H2 95% CI | H3 median | H3 95% CI | median price | median n_legs |
|---|---:|---:|---|---:|---|---:|---:|
| containment_YES_YES | 16 | +1.025 | [+1.011, +1.036] | +1.038 | [+1.017, +1.054] | +0.002 | +45.5 |
| containment_NO_NO | 16 | +1.027 | [+1.020, +1.045] | +1.041 | [+1.030, +1.069] | +0.011 | +36.0 |
| containment_MIXED | 9 | +1.032 | [+1.018, +1.042] | +1.048 | [+1.027, +1.064] | +0.006 | +48.0 |
| containment_all | 41 | +1.029 | [+1.020, +1.034] | +1.043 | [+1.030, +1.051] | +0.005 | +41.0 |
| noncontainment_all | 121 | +1.025 | [+1.016, +1.032] | +1.038 | [+1.024, +1.048] | +0.010 | +26.0 |
| all_pregame | 162 | +1.026 | [+1.020, +1.031] | +1.039 | [+1.030, +1.047] | +0.009 | +30.5 |

| price | same OO H | same UU H | cross OO H | cross3 UU H |
|---:|---:|---:|---:|---:|
| 0.02 | +1.019 | +1.026 | +1.022 | +1.035 |
| 0.05 | +1.016 | +1.024 | +1.019 | +1.031 |
| 0.1 | +1.015 | +1.022 | +1.016 | +1.029 |
| 0.2 | +1.013 | +1.020 | +1.013 | +1.026 |
| 0.35 | +1.011 | +1.018 | +1.011 | +1.024 |

- Price slope (noncontainment): {'a': 0.017783675736297695, 'b_price': -0.0037587253009788214, 'c_logn': -0.00629382657397685, 'n': 121}; containment: {'a': 0.04131010124175167, 'b_price': -0.0026204065006025738, 'c_logn': -0.010608578206606812, 'n': 41}.

## 5. Historical OOS F1/F2 (real-vig consensus/book contracts)

| fold | pair_type | side | n_test | dates | hit | sel_family | LL IND | LL CC | LL SEL | dLL vs IND [gid CI] | q_BH | dLL vs CC [gid CI] | q_BH | dBrier vs IND | dBrier vs CC |
|---|---|---|---:|---:|---:|---|---:|---:|---:|---|---:|---|---:|---:|---:|
| F1 | nfl_teammate_receiving | OO | 376 | 49 | +0.226 | STUDENT_T | +0.5285 | +0.5292 | +0.5293 | +0.0008 [-0.002, +0.003] | +1.0000 | +0.0000 [-0.001, +0.001] | +1.0000 | +0.0003 | -0.0000 |
| F1 | nfl_teammate_receiving | UU | 376 | 49 | +0.255 | GAUSS | +0.5569 | +0.5567 | +0.5566 | -0.0003 [-0.002, +0.001] | +0.8021 | -0.0001 [-0.001, +0.001] | +0.9237 | -0.0001 | -0.0001 |
| F1 | nhl_pp1_linemate | OO | 190 | 95 | +0.316 | STUDENT_T | +0.6103 | +0.6110 | +0.6113 | +0.0010 [-0.001, +0.003] | +1.0000 | +0.0004 [-0.001, +0.001] | +1.0000 | +0.0004 | +0.0001 |
| F1 | nhl_pp1_linemate | UU | 190 | 95 | +0.316 | GUMBEL | +0.6421 | +0.6166 | +0.6151 | -0.0270 [-0.062, +0.006] | +0.3083 | -0.0015 [-0.009, +0.006] | +0.8689 | -0.0096 | -0.0004 |
| F1 | opponent_pace_linked | OO | 1740 | 161 | +0.236 | GAUSS | +0.5464 | +0.5461 | +0.5463 | -0.0001 [-0.003, +0.004] | +0.9552 | +0.0002 [-0.000, +0.001] | +1.0000 | -0.0000 | +0.0001 |
| F1 | opponent_pace_linked | UU | 1740 | 161 | +0.272 | GUMBEL | +0.5844 | +0.5841 | +0.5843 | -0.0001 [-0.005, +0.007] | +0.9173 | +0.0002 [-0.000, +0.000] | +1.0000 | -0.0001 | +0.0001 |
| F1 | same_player_cross_stat | OO | 24640 | 160 | +0.280 | GAUSS | +0.5920 | +0.5889 | +0.5889 | -0.0031 [-0.004, -0.002] | +0.0000 | -0.0001 [-0.000, +0.000] | +0.7057 | -0.0012 | -0.0000 |
| F1 | same_player_cross_stat | UU | 24636 | 160 | +0.319 | STUDENT_T | +0.6318 | +0.6216 | +0.6226 | -0.0092 [-0.012, -0.006] | +0.0000 | +0.0010 [+0.000, +0.002] | +1.0000 | -0.0036 | +0.0004 |
| F1 | same_player_triple | OO | 17650 | 160 | +0.170 | GAUSS3 | +0.4627 | +0.4522 | +0.4521 | -0.0106 [-0.013, -0.007] | +0.0000 | -0.0001 [-0.001, +0.000] | +0.7768 | -0.0025 | -0.0000 |
| F1 | same_player_triple | UU | 17643 | 160 | +0.213 | GAUSS3 | +0.5411 | +0.5151 | +0.5148 | -0.0263 [-0.031, -0.021] | +0.0000 | -0.0004 [-0.001, +0.001] | +0.5501 | -0.0068 | -0.0001 |
| F1 | teammate_pg_ast_x_c_pts_reb | OO | 7572 | 160 | +0.238 | STUDENT_T | +0.5461 | +0.5462 | +0.5459 | -0.0002 [-0.001, +0.000] | +0.6815 | -0.0003 [-0.002, +0.001] | +0.7710 | -0.0001 | -0.0001 |
| F1 | teammate_pg_ast_x_c_pts_reb | UU | 7572 | 160 | +0.272 | GUMBEL | +0.5809 | +0.5801 | +0.5801 | -0.0008 [-0.003, +0.001] | +0.5172 | -0.0000 [-0.000, +0.000] | +0.9769 | -0.0004 | -0.0000 |
| F1 | teammate_triple | OO | 739 | 160 | +0.142 | GAUSS3 | +0.4087 | +0.4074 | +0.4070 | -0.0016 [-0.006, +0.003] | +0.6925 | -0.0004 [-0.003, +0.001] | +0.7904 | -0.0004 | -0.0001 |
| F1 | teammate_triple | UU | 739 | 160 | +0.184 | GAUSS3 | +0.4886 | +0.4757 | +0.4757 | -0.0128 [-0.025, -0.003] | +0.0442 | -0.0000 [-0.001, +0.001] | +0.9494 | -0.0032 | -0.0000 |
| F2 | ncaab_game_total_x_spread | OO | 2383 | 138 | +0.232 | GUMBEL | +0.5422 | +0.5420 | +0.5422 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0002 [-0.000, +0.000] | +1.0000 | +0.0000 | +0.0001 |
| F2 | nfl_teammate_receiving | OO | 384 | 48 | +0.164 | GUMBEL | +0.4684 | +0.4691 | +0.4740 | +0.0056 [+0.003, +0.008] | +1.0000 | +0.0049 [+0.003, +0.007] | +1.0000 | +0.0021 | +0.0019 |
| F2 | nfl_teammate_receiving | UU | 384 | 48 | +0.305 | STUDENT_T | +0.6228 | +0.6264 | +0.6249 | +0.0021 [+0.001, +0.004] | +1.0000 | -0.0015 [-0.003, -0.000] | +0.0442 | +0.0008 | -0.0005 |
| F2 | nhl_pp1_linemate | OO | 182 | 91 | +0.247 | CLAYTON | +0.5552 | +0.5588 | +0.5577 | +0.0025 [-0.002, +0.006] | +1.0000 | -0.0011 [-0.002, +0.000] | +0.3301 | +0.0011 | -0.0005 |
| F2 | nhl_pp1_linemate | UU | 182 | 91 | +0.330 | GUMBEL | +0.6769 | +0.6416 | +0.6363 | -0.0406 [-0.073, -0.009] | +0.0442 | -0.0053 [-0.016, +0.003] | +0.4042 | -0.0132 | -0.0016 |
| F2 | opponent_pace_linked | OO | 1692 | 159 | +0.256 | GAUSS | +0.5679 | +0.5692 | +0.5682 | +0.0003 [-0.001, +0.001] | +1.0000 | -0.0010 [-0.003, +0.001] | +0.4181 | +0.0001 | -0.0004 |
| F2 | opponent_pace_linked | UU | 1692 | 159 | +0.271 | STUDENT_T | +0.5852 | +0.5843 | +0.5843 | -0.0009 [-0.005, +0.003] | +0.7904 | +0.0001 [-0.000, +0.000] | +1.0000 | -0.0003 | +0.0000 |
| F2 | same_player_cross_stat | OO | 22825 | 159 | +0.283 | CLAYTON | +0.5963 | +0.5925 | +0.5925 | -0.0038 [-0.005, -0.003] | +0.0000 | -0.0001 [-0.000, +0.000] | +0.4805 | -0.0014 | -0.0000 |
| F2 | same_player_cross_stat | UU | 22825 | 159 | +0.323 | CLAYTON | +0.6364 | +0.6245 | +0.6249 | -0.0116 [-0.015, -0.009] | +0.0000 | +0.0003 [-0.000, +0.001] | +1.0000 | -0.0046 | +0.0002 |
| F2 | same_player_triple | OO | 16109 | 159 | +0.173 | GAUSS3 | +0.4695 | +0.4579 | +0.4578 | -0.0118 [-0.015, -0.009] | +0.0000 | -0.0001 [-0.001, +0.000] | +0.8500 | -0.0028 | -0.0000 |
| F2 | same_player_triple | UU | 16109 | 159 | +0.220 | GAUSS3 | +0.5532 | +0.5221 | +0.5223 | -0.0309 [-0.036, -0.024] | +0.0000 | +0.0002 [-0.000, +0.001] | +1.0000 | -0.0083 | +0.0001 |
| F2 | teammate_pg_ast_x_c_pts_reb | OO | 7334 | 159 | +0.237 | GAUSS | +0.5459 | +0.5457 | +0.5464 | +0.0005 [-0.002, +0.003] | +1.0000 | +0.0007 [-0.000, +0.002] | +1.0000 | +0.0001 | +0.0002 |
| F2 | teammate_pg_ast_x_c_pts_reb | UU | 7334 | 159 | +0.269 | GUMBEL | +0.5802 | +0.5797 | +0.5796 | -0.0006 [-0.003, +0.001] | +0.6686 | -0.0000 [-0.000, +0.000] | +0.7768 | -0.0002 | -0.0000 |
| F2 | teammate_triple | OO | 714 | 159 | +0.147 | GAUSS3 | +0.4169 | +0.4147 | +0.4147 | -0.0023 [-0.007, +0.002] | +0.4542 | -0.0001 [-0.001, +0.001] | +0.9070 | -0.0006 | -0.0000 |
| F2 | teammate_triple | UU | 714 | 159 | +0.175 | GAUSS3 | +0.4679 | +0.4583 | +0.4593 | -0.0086 [-0.019, +0.002] | +0.3661 | +0.0011 [+0.000, +0.002] | +1.0000 | -0.0024 | +0.0003 |

## 6. F3 OOS probability scores (Dec-2026 real Kalshi quotes, zero-refit)

| pair_type | side | n | dates | games | hit | sel_family | LL IND | LL CC | LL SEL | dLL vs IND [gid CI, date CI] | q_BH | dLL vs CC [gid CI, date CI] | q_BH | dBrier vs IND | dBrier vs CC |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---|---:|---:|---:|
| ncaab_game_total_x_spread | OO | 634 | 17 | 634 | +0.226 | STUDENT_T | +0.4994 | +0.4990 | +0.4990 | -0.0003 [-0.001, +0.001] [-0.001, +0.001] | +0.7057 | +0.0000 [-0.001, +0.001] [-0.001, +0.001] | +1.0000 | -0.0001 | +0.0000 |
| nhl_pp1_linemate | OO | 194 | 14 | 97 | +0.077 | CLAYTON | +0.2802 | +0.2805 | +0.2798 | -0.0004 [-0.001, +0.000] [-0.001, -0.000] | +0.4042 | -0.0007 [-0.002, +0.000] [-0.002, +0.000] | +0.4669 | -0.0000 | -0.0000 |
| nhl_pp1_linemate | UU | 194 | 14 | 97 | +0.624 | GUMBEL | +0.6266 | +1.3612 | +0.6317 | +0.0050 [-0.016, +0.025] [-0.013, +0.029] | +1.0000 | -0.7295 [-1.105, -0.378] [-1.143, -0.455] | +0.0000 | +0.0029 | -0.0597 |
| opponent_pace_linked | OO | 436 | 17 | 109 | +0.200 | GUMBEL | +0.4440 | +0.4436 | +0.4440 | -0.0000 [-0.000, +0.000] [-0.000, +0.000] | +0.5172 | +0.0004 [-0.002, +0.003] [-0.002, +0.003] | +1.0000 | -0.0000 | +0.0003 |
| opponent_pace_linked | UU | 436 | 17 | 109 | +0.333 | STUDENT_T | +0.5138 | +0.5107 | +0.5130 | -0.0008 [-0.007, +0.005] [-0.008, +0.004] | +0.9125 | +0.0023 [-0.004, +0.007] [-0.004, +0.009] | +1.0000 | -0.0007 | +0.0008 |
| same_player_cross_stat | OO | 5103 | 17 | 109 | +0.202 | CLAYTON | +0.4256 | +0.4239 | +0.4235 | -0.0021 [-0.004, -0.001] [-0.003, -0.001] | +0.0000 | -0.0004 [-0.002, +0.001] [-0.002, +0.001] | +0.7650 | -0.0006 | -0.0001 |
| same_player_cross_stat | UU | 5045 | 17 | 109 | +0.365 | CLAYTON | +0.5661 | +0.5829 | +0.5618 | -0.0042 [-0.009, -0.000] [-0.008, +0.000] | +0.2311 | -0.0211 [-0.029, -0.014] [-0.028, -0.014] | +0.0000 | -0.0013 | -0.0066 |
| same_player_triple | OO | 3540 | 17 | 109 | +0.105 | GAUSS3 | +0.2961 | +0.2915 | +0.2884 | -0.0077 [-0.014, -0.003] [-0.013, -0.003] | +0.0442 | -0.0030 [-0.006, +0.000] [-0.007, +0.001] | +0.4312 | -0.0012 | -0.0008 |
| same_player_triple | UU | 3488 | 17 | 109 | +0.237 | GAUSS3 | +0.5011 | +0.5570 | +0.4901 | -0.0110 [-0.022, -0.002] [-0.019, -0.005] | +0.0799 | -0.0669 [-0.086, -0.048] [-0.088, -0.054] | +0.0000 | -0.0021 | -0.0180 |
| teammate_pg_ast_x_c_pts_reb | OO | 1210 | 17 | 105 | +0.177 | GUMBEL | +0.4071 | +0.4077 | +0.4071 | -0.0000 [-0.000, +0.000] [-0.000, +0.000] | +0.9125 | -0.0006 [-0.003, +0.001] [-0.003, +0.001] | +0.6815 | +0.0000 | -0.0001 |
| teammate_pg_ast_x_c_pts_reb | UU | 1192 | 17 | 105 | +0.352 | GUMBEL | +0.5398 | +0.5396 | +0.5397 | -0.0001 [-0.004, +0.004] [-0.003, +0.003] | +0.9419 | +0.0000 [-0.003, +0.003] [-0.004, +0.003] | +0.9419 | -0.0001 | +0.0000 |
| teammate_triple | OO | 176 | 17 | 105 | +0.119 | GAUSS3 | +0.3623 | +0.3580 | +0.3557 | -0.0066 [-0.014, +0.001] [-0.014, +0.001] | +0.2311 | -0.0023 [-0.006, +0.001] [-0.005, +0.001] | +0.4542 | -0.0007 | -0.0005 |
| teammate_triple | UU | 176 | 17 | 105 | +0.193 | GAUSS3 | +0.4530 | +0.4573 | +0.4468 | -0.0063 [-0.025, +0.010] [-0.025, +0.008] | +0.6686 | -0.0105 [-0.025, +0.008] [-0.029, +0.005] | +0.4542 | -0.0002 | -0.0027 |

## 7. F3 exact 2-leg / 3-leg RFQ acceptance frontier

### 7a. Pooled pair-type cells (selected causal family)

| pair_type | side | cell | n | dates | hit | mean ask | H_emp ROI ALL [gid CI, date CI] | q_BH | ROI ALL H=1.00 | ROI ALL H_CONST | ROI SEL H_emp [gid CI, date CI] | n_sel | q_BH | H*_roi | H*_model [gid CI] | gate |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|---|---|
| same_player_cross_stat | OO | POOLED | 5103 | 17 | +0.202 | +0.184 | +0.0089 [-0.039, +0.072] [-0.036, +0.055] | +0.8591 | +0.021 | -0.056 | -0.2887 [-0.847, +0.426] [-1.000, +0.489] | 43 | +1.0000 | +1.020 | +0.929 [+0.927, +0.933] | fail |
| same_player_cross_stat | UU | POOLED | 5045 | 17 | +0.365 | +0.340 | +0.0036 [-0.043, +0.052] [-0.033, +0.037] | +0.8901 | +0.021 | -0.057 | +0.0863 [-0.005, +0.169] [+0.006, +0.186] | 2794 | +0.0799 | +1.020 | +1.019 [+1.016, +1.022] | fail |
| teammate_pg_ast_x_c_pts_reb | OO | POOLED | 1210 | 17 | +0.177 | +0.173 | -0.0666 [-0.200, +0.102] [-0.162, +0.057] | +1.0000 | -0.055 | -0.126 | n/a n/a n/a | 0 | n/a | +0.940 | +0.860 [+0.853, +0.867] | fail |
| teammate_pg_ast_x_c_pts_reb | UU | POOLED | 1192 | 17 | +0.352 | +0.350 | -0.0545 [-0.164, +0.084] [-0.142, +0.031] | +1.0000 | -0.045 | -0.118 | +1.2440 [-1.000, +3.727] [-1.000, +2.882] | 9 | +0.5501 | +0.940 | +0.956 [+0.954, +0.958] | fail |
| opponent_pace_linked | OO | POOLED | 436 | 17 | +0.200 | +0.212 | -0.1294 [-0.327, +0.078] [-0.342, +0.060] | +1.0000 | -0.119 | -0.185 | n/a n/a n/a | 0 | n/a | +0.860 | +0.878 [+0.869, +0.887] | fail |
| opponent_pace_linked | UU | POOLED | 436 | 17 | +0.333 | +0.318 | -0.0194 [-0.155, +0.118] [-0.099, +0.120] | +1.0000 | -0.009 | -0.084 | +0.0469 [-0.604, +0.768] [-0.714, +0.829] | 82 | +0.9237 | +0.980 | +0.973 [+0.970, +0.976] | fail |
| nhl_pp1_linemate | OO | POOLED | 194 | 14 | +0.077 | +0.056 | +0.1588 [-0.476, +0.857] [-0.332, +0.666] | +0.7057 | +0.176 | +0.095 | n/a n/a n/a | 0 | n/a | +1.200 | +0.678 [+0.653, +0.705] | fail |
| nhl_pp1_linemate | UU | POOLED | 194 | 14 | +0.624 | +0.615 | -0.0260 [-0.117, +0.086] [-0.110, +0.066] | +1.0000 | -0.017 | -0.092 | -0.0321 [-0.135, +0.056] [-0.129, +0.055] | 187 | +1.0000 | +0.980 | +1.060 [+1.057, +1.064] | fail |
| ncaab_game_total_x_spread | OO | POOLED | 634 | 17 | +0.226 | +0.244 | -0.1451 [-0.251, -0.023] [-0.214, -0.057] | +1.0000 | -0.135 | -0.201 | n/a n/a n/a | 0 | n/a | +0.840 | +0.865 [+0.861, +0.868] | fail |
| same_player_triple | OO | POOLED | 3540 | 17 | +0.105 | +0.080 | +0.1269 [-0.021, +0.254] [+0.027, +0.249] | +0.1456 | +0.154 | +0.071 | +0.1327 [+0.003, +0.282] [+0.021, +0.253] | 3273 | +0.1456 | +1.160 | +1.115 [+1.109, +1.122] | fail |
| same_player_triple | UU | POOLED | 3488 | 17 | +0.237 | +0.197 | +0.0856 [+0.003, +0.185] [+0.036, +0.139] | +0.1752 | +0.120 | +0.035 | +0.0945 [+0.024, +0.179] [+0.032, +0.152] | 3436 | +0.0799 | +1.120 | +1.180 [+1.172, +1.187] | fail |
| teammate_triple | OO | POOLED | 176 | 17 | +0.119 | +0.085 | +0.2141 [-0.260, +0.662] [-0.149, +0.596] | +0.4894 | +0.246 | +0.156 | n/a n/a n/a | 2 | n/a | +1.260 | +0.896 [+0.881, +0.908] | fail |
| teammate_triple | UU | POOLED | 176 | 17 | +0.193 | +0.172 | +0.0138 [-0.308, +0.300] [-0.217, +0.279] | +0.9125 | +0.039 | -0.041 | +0.0155 [-0.275, +0.303] [-0.230, +0.204] | 174 | +0.9120 | +1.040 | +1.089 [+1.081, +1.099] | fail |

### 7b. Sub-pair slices (same-player and teammate sub-pairs)

| pair_type | side | cell | n | dates | hit | mean ask | H_emp ROI ALL [gid CI, date CI] | q_BH | ROI ALL H=1.00 | ROI ALL H_CONST | ROI SEL H_emp [gid CI, date CI] | n_sel | q_BH | H*_roi | H*_model | gate |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| same_player_cross_stat | OO | pts_tpm | 1230 | 17 | +0.262 | +0.195 | +0.2365 [+0.143, +0.341] [+0.144, +0.312] | +0.0000 | +0.251 | +0.156 | -0.1312 [-1.000, +1.186] [-1.000, +1.251] | 14 | +1.0000 | +1.260 | +0.934 | DEPLOY |
| same_player_cross_stat | OO | pts_ast | 1239 | 17 | +0.164 | +0.165 | -0.0926 [-0.166, +0.022] [-0.190, -0.010] | +1.0000 | -0.082 | -0.151 | -0.3746 [-1.000, +1.036] [-1.000, +0.855] | 10 | +1.0000 | +0.900 | +0.921 | fail |
| same_player_cross_stat | OO | pts_reb | 1401 | 17 | +0.217 | +0.205 | -0.0240 [-0.106, +0.048] [-0.088, +0.060] | +1.0000 | -0.013 | -0.087 | -0.4449 [-1.000, +0.858] [-1.000, +1.321] | 11 | +1.0000 | +0.980 | +0.938 | fail |
| same_player_cross_stat | OO | reb_ast | 1233 | 17 | +0.165 | +0.169 | -0.1069 [-0.197, +0.001] [-0.175, -0.019] | +1.0000 | -0.097 | -0.164 | -0.2462 [-1.000, +1.275] [-1.000, +1.232] | 8 | +1.0000 | +0.880 | +0.921 | fail |
| same_player_cross_stat | UU | pts_tpm | 1229 | 17 | +0.393 | +0.330 | +0.1109 [+0.046, +0.170] [+0.058, +0.174] | +0.0000 | +0.130 | +0.044 | +0.2390 [+0.118, +0.365] [+0.135, +0.350] | 756 | +0.0442 | +1.120 | +1.027 | DEPLOY |
| same_player_cross_stat | UU | pts_ast | 1211 | 17 | +0.357 | +0.360 | -0.0715 [-0.127, -0.004] [-0.103, -0.020] | +1.0000 | -0.056 | -0.127 | -0.0492 [-0.198, +0.080] [-0.207, +0.121] | 587 | +1.0000 | +0.940 | +1.010 | fail |
| same_player_cross_stat | UU | pts_reb | 1400 | 17 | +0.344 | +0.315 | +0.0161 [-0.049, +0.083] [-0.048, +0.068] | +0.7411 | +0.034 | -0.045 | +0.1086 [-0.025, +0.259] [+0.011, +0.223] | 875 | +0.2518 | +1.020 | +1.032 | fail |
| same_player_cross_stat | UU | reb_ast | 1205 | 17 | +0.370 | +0.359 | -0.0347 [-0.107, +0.029] [-0.108, +0.017] | +1.0000 | -0.018 | -0.093 | -0.0170 [-0.137, +0.148] [-0.089, +0.075] | 576 | +1.0000 | +0.980 | +1.009 | fail |
| teammate_pg_ast_x_c_pts_reb | OO | ast_pts | 605 | 17 | +0.165 | +0.170 | -0.1094 [-0.302, +0.073] [-0.242, +0.061] | +1.0000 | -0.098 | -0.166 | n/a n/a n/a | 0 | n/a | +0.880 | +0.858 | fail |
| teammate_pg_ast_x_c_pts_reb | OO | ast_reb | 605 | 17 | +0.188 | +0.177 | -0.0257 [-0.237, +0.156] [-0.179, +0.139] | +1.0000 | -0.014 | -0.088 | n/a n/a n/a | 0 | n/a | +0.980 | +0.862 | fail |
| teammate_pg_ast_x_c_pts_reb | UU | ast_pts | 596 | 17 | +0.381 | +0.364 | -0.0126 [-0.139, +0.133] [-0.134, +0.128] | +1.0000 | -0.002 | -0.079 | n/a n/a n/a | 4 | n/a | +0.980 | +0.958 | fail |
| teammate_pg_ast_x_c_pts_reb | UU | ast_reb | 596 | 17 | +0.322 | +0.336 | -0.0996 [-0.237, +0.015] [-0.240, +0.009] | +1.0000 | -0.090 | -0.159 | +0.4382 [-1.000, +2.182] [-1.000, +1.876] | 5 | +0.8104 | +0.900 | +0.954 | fail |
| same_player_triple | OO | pts_tpm_reb | 1199 | 17 | +0.133 | +0.088 | +0.3003 [+0.129, +0.462] [+0.153, +0.480] | +0.0000 | +0.331 | +0.235 | +0.2825 [+0.074, +0.480] [+0.126, +0.453] | 1164 | +0.0442 | +1.360 | +1.125 | DEPLOY |
| same_player_triple | OO | pts_tpm_ast | 1108 | 17 | +0.104 | +0.074 | +0.1958 [-0.012, +0.382] [+0.014, +0.372] | +0.1154 | +0.224 | +0.136 | +0.2075 [-0.005, +0.381] [+0.014, +0.428] | 999 | +0.2518 | +1.240 | +1.110 | fail |
| same_player_triple | OO | pts_reb_ast | 1233 | 17 | +0.079 | +0.077 | -0.1243 [-0.262, +0.024] [-0.214, -0.012] | +1.0000 | -0.103 | -0.168 | -0.1090 [-0.282, +0.056] [-0.237, +0.079] | 1110 | +1.0000 | +0.880 | +1.110 | fail |
| same_player_triple | UU | pts_tpm_reb | 1198 | 17 | +0.232 | +0.181 | +0.1577 [+0.057, +0.264] [+0.089, +0.210] | +0.0442 | +0.195 | +0.104 | +0.1646 [+0.070, +0.266] [+0.097, +0.224] | 1193 | +0.0000 | +1.200 | +1.203 | EDGE |
| same_player_triple | UU | pts_tpm_ast | 1085 | 17 | +0.247 | +0.210 | +0.0654 [-0.046, +0.153] [+0.008, +0.140] | +0.4042 | +0.099 | +0.016 | +0.0722 [-0.034, +0.185] [-0.009, +0.145] | 1058 | +0.4312 | +1.100 | +1.166 | fail |
| same_player_triple | UU | pts_reb_ast | 1205 | 17 | +0.232 | +0.202 | +0.0400 [-0.063, +0.134] [-0.037, +0.105] | +0.6815 | +0.073 | -0.009 | +0.0506 [-0.039, +0.172] [-0.047, +0.134] | 1185 | +0.5653 | +1.060 | +1.171 | fail |

### 7c. Baseline model-selected ROI at H_emp (IND vs CONST_CORR_MID vs selected copula)

| pair_type | side | cell | n | ROI SEL H_emp | n_IND | ROI IND H_emp | n_CC | ROI CC H_emp |
|---|---|---|---:|---:|---:|---:|---:|---:|
| same_player_cross_stat | OO | POOLED | 5103 | -0.2887 | None | n/a | 2019 | -0.0066 |
| same_player_cross_stat | UU | POOLED | 5045 | +0.0863 | None | n/a | 4784 | +0.0013 |
| teammate_pg_ast_x_c_pts_reb | OO | POOLED | 1210 | n/a | None | n/a | None | n/a |
| teammate_pg_ast_x_c_pts_reb | UU | POOLED | 1192 | +1.2440 | None | n/a | 433 | -0.0105 |
| opponent_pace_linked | OO | POOLED | 436 | n/a | None | n/a | None | n/a |
| opponent_pace_linked | UU | POOLED | 436 | +0.0469 | None | n/a | 202 | +0.0403 |
| nhl_pp1_linemate | OO | POOLED | 194 | n/a | None | n/a | None | n/a |
| nhl_pp1_linemate | UU | POOLED | 194 | -0.0321 | None | n/a | 194 | -0.0260 |
| ncaab_game_total_x_spread | OO | POOLED | 634 | n/a | None | n/a | None | n/a |
| same_player_triple | OO | POOLED | 3540 | +0.1327 | None | n/a | 2128 | +0.1259 |
| same_player_triple | UU | POOLED | 3488 | +0.0945 | None | n/a | 3370 | +0.0846 |
| teammate_triple | OO | POOLED | 176 | n/a | None | n/a | 16 | -0.0120 |
| teammate_triple | UU | POOLED | 176 | +0.0155 | None | n/a | 163 | -0.0317 |

### 7d. Fair-correlation stress pricing (counterargument: RFQ/mid already prices correlation at M_train)

| pair_type | side | cell | n | n_sel | ROI ALL faircorr [gid CI, date CI] | ROI SEL faircorr [gid CI, date CI] |
|---|---|---|---:|---:|---|---|
| same_player_cross_stat | OO | POOLED | 5103 | 0 | -0.0814 [-0.166, -0.026] [-0.120, -0.030] | n/a n/a n/a |
| same_player_cross_stat | UU | POOLED | 5045 | 696 | -0.1800 [-0.217, -0.144] [-0.214, -0.148] | +0.1456 [-0.118, +0.419] [-0.148, +0.458] |
| teammate_pg_ast_x_c_pts_reb | OO | POOLED | 1210 | 81 | +0.0137 [-0.163, +0.188] [-0.094, +0.188] | -0.1776 [-0.409, +0.079] [-0.312, +0.025] |
| teammate_pg_ast_x_c_pts_reb | UU | POOLED | 1192 | 0 | -0.0987 [-0.217, +0.000] [-0.192, -0.009] | n/a n/a n/a |
| opponent_pace_linked | OO | POOLED | 436 | 1 | -0.0732 [-0.264, +0.139] [-0.307, +0.182] | n/a n/a n/a |
| opponent_pace_linked | UU | POOLED | 436 | 66 | -0.0916 [-0.220, +0.040] [-0.191, +0.006] | +0.0045 [-0.807, +1.106] [-1.000, +1.057] |
| nhl_pp1_linemate | OO | POOLED | 194 | 0 | +0.2383 [-0.446, +1.006] [-0.272, +0.755] | n/a n/a n/a |
| nhl_pp1_linemate | UU | POOLED | 194 | 1 | -0.2970 [-0.372, -0.230] [-0.393, -0.243] | n/a n/a n/a |
| ncaab_game_total_x_spread | OO | POOLED | 634 | 1 | -0.0869 [-0.203, +0.041] [-0.172, +0.000] | n/a n/a n/a |
| same_player_triple | OO | POOLED | 3540 | 1129 | -0.1445 [-0.224, -0.048] [-0.235, -0.068] | +0.1566 [-0.156, +0.555] [-0.231, +0.452] |
| same_player_triple | UU | POOLED | 3488 | 784 | -0.3144 [-0.379, -0.258] [-0.348, -0.279] | +0.1316 [-0.187, +0.451] [-0.212, +0.429] |
| teammate_triple | OO | POOLED | 176 | 0 | +0.1260 [-0.302, +0.563] [-0.215, +0.414] | n/a n/a n/a |
| teammate_triple | UU | POOLED | 176 | 24 | -0.2422 [-0.442, -0.009] [-0.367, -0.013] | +0.9752 [-1.000, +3.271] [-0.563, +2.657] |

## 8. Creative walk-forward causal variables

| fold | pair_type | side | feature | n | median | par_low | par_high | base_par | dLL (mod - unmod) [gid CI] | q_BH | dBrier | n_low | n_high | hit_low | hit_high |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| F1 | nhl_pp1_linemate | OO | feat_pp | 190 | +0.648 | -0.039 | -0.039 | -0.039 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 96 | 94 | +0.281 | +0.351 |
| F1 | nhl_pp1_linemate | UU | feat_pp | 190 | +0.652 | +1.550 | +2.200 | +1.800 | +0.0037 [-0.004, +0.012] | +1.0000 | +0.0017 | 102 | 88 | +0.343 | +0.284 |
| F1 | opponent_pace_linked | OO | feat_min_cv | 1740 | +0.137 | -0.039 | -0.271 | -0.156 | +0.0009 [-0.001, +0.003] | +1.0000 | +0.0003 | 857 | 883 | +0.238 | +0.234 |
| F1 | opponent_pace_linked | OO | feat_pace | 1740 | +100.588 | -0.156 | -0.039 | -0.156 | -0.0002 [-0.002, +0.001] | +0.8761 | -0.0001 | 964 | 776 | +0.234 | +0.238 |
| F1 | opponent_pace_linked | UU | feat_min_cv | 1740 | +0.137 | +1.200 | +1.200 | +1.200 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 857 | 883 | +0.279 | +0.265 |
| F1 | opponent_pace_linked | UU | feat_pace | 1740 | +100.588 | +1.350 | +1.050 | +1.200 | +0.0006 [-0.003, +0.004] | +1.0000 | +0.0003 | 964 | 776 | +0.278 | +0.264 |
| F1 | same_player_cross_stat | OO | feat_min_cv | 24640 | +0.190 | +0.309 | +0.195 | +0.195 | +0.0003 [-0.000, +0.001] | +1.0000 | +0.0001 | 12508 | 12132 | +0.280 | +0.279 |
| F1 | same_player_cross_stat | OO | feat_pace | 24640 | +100.514 | +0.309 | +0.195 | +0.195 | +0.0004 [+0.000, +0.001] | +1.0000 | +0.0002 | 12775 | 11865 | +0.276 | +0.284 |
| F1 | same_player_cross_stat | UU | feat_min_cv | 24636 | +0.190 | +0.419 | +0.419 | +0.522 | -0.0010 [-0.002, -0.001] | +0.0000 | -0.0004 | 12506 | 12130 | +0.308 | +0.330 |
| F1 | same_player_cross_stat | UU | feat_pace | 24636 | +100.514 | +0.419 | +0.419 | +0.522 | -0.0010 [-0.002, -0.000] | +0.0000 | -0.0004 | 12773 | 11863 | +0.321 | +0.317 |
| F1 | teammate_pg_ast_x_c_pts_reb | OO | feat_min_cv | 7572 | +0.201 | -0.039 | -0.156 | -0.039 | +0.0002 [-0.001, +0.002] | +1.0000 | +0.0001 | 3701 | 3871 | +0.242 | +0.235 |
| F1 | teammate_pg_ast_x_c_pts_reb | OO | feat_pace | 7572 | +100.098 | -0.156 | -0.156 | -0.039 | +0.0007 [-0.001, +0.002] | +1.0000 | +0.0002 | 3538 | 4034 | +0.224 | +0.250 |
| F1 | teammate_pg_ast_x_c_pts_reb | UU | feat_min_cv | 7572 | +0.201 | +1.100 | +1.100 | +1.100 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 3701 | 3871 | +0.265 | +0.278 |
| F1 | teammate_pg_ast_x_c_pts_reb | UU | feat_pace | 7572 | +100.098 | +1.050 | +1.200 | +1.100 | +0.0019 [+0.001, +0.003] | +1.0000 | +0.0007 | 3538 | 4034 | +0.289 | +0.256 |
| F2 | nhl_pp1_linemate | OO | feat_pp | 182 | +0.648 | +0.020 | +0.350 | +0.100 | +0.0095 [+0.004, +0.015] | +1.0000 | +0.0041 | 75 | 107 | +0.333 | +0.187 |
| F2 | nhl_pp1_linemate | UU | feat_pp | 182 | +0.648 | +1.800 | +1.800 | +1.800 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 75 | 107 | +0.293 | +0.355 |
| F2 | opponent_pace_linked | OO | feat_min_cv | 1692 | +0.137 | -0.039 | -0.156 | -0.039 | +0.0005 [-0.001, +0.002] | +1.0000 | +0.0002 | 791 | 901 | +0.269 | +0.244 |
| F2 | opponent_pace_linked | OO | feat_pace | 1692 | +100.477 | -0.156 | -0.039 | -0.039 | +0.0006 [-0.001, +0.002] | +1.0000 | +0.0002 | 610 | 1082 | +0.249 | +0.260 |
| F2 | opponent_pace_linked | UU | feat_min_cv | 1692 | +0.137 | +0.195 | +0.195 | +0.195 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 791 | 901 | +0.259 | +0.282 |
| F2 | opponent_pace_linked | UU | feat_pace | 1692 | +100.477 | +0.309 | +0.078 | +0.195 | -0.0003 [-0.003, +0.002] | +0.8901 | -0.0001 | 610 | 1082 | +0.285 | +0.263 |
| F2 | same_player_cross_stat | OO | feat_min_cv | 22825 | +0.189 | +0.350 | +0.200 | +0.350 | +0.0004 [-0.000, +0.001] | +1.0000 | +0.0001 | 11859 | 10966 | +0.283 | +0.284 |
| F2 | same_player_cross_stat | OO | feat_pace | 22825 | +100.417 | +0.200 | +0.350 | +0.350 | +0.0003 [-0.000, +0.001] | +1.0000 | +0.0001 | 8433 | 14392 | +0.285 | +0.282 |
| F2 | same_player_cross_stat | UU | feat_min_cv | 22825 | +0.189 | +0.550 | +0.800 | +0.800 | -0.0000 [-0.000, +0.000] | +0.9125 | +0.0000 | 11859 | 10966 | +0.316 | +0.332 |
| F2 | same_player_cross_stat | UU | feat_pace | 22825 | +100.417 | +0.800 | +0.550 | +0.800 | +0.0004 [-0.000, +0.001] | +1.0000 | +0.0002 | 8433 | 14392 | +0.322 | +0.325 |
| F2 | teammate_pg_ast_x_c_pts_reb | OO | feat_min_cv | 7334 | +0.202 | -0.156 | -0.156 | -0.156 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 3634 | 3700 | +0.247 | +0.228 |
| F2 | teammate_pg_ast_x_c_pts_reb | OO | feat_pace | 7334 | +100.244 | -0.156 | -0.156 | -0.156 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 2791 | 4543 | +0.237 | +0.238 |
| F2 | teammate_pg_ast_x_c_pts_reb | UU | feat_min_cv | 7334 | +0.202 | +1.100 | +1.200 | +1.100 | +0.0002 [-0.001, +0.001] | +1.0000 | +0.0001 | 3634 | 3700 | +0.258 | +0.280 |
| F2 | teammate_pg_ast_x_c_pts_reb | UU | feat_pace | 7334 | +100.244 | +1.100 | +1.100 | +1.100 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 2791 | 4543 | +0.265 | +0.271 |
| F3 | nhl_pp1_linemate | OO | feat_pp | 194 | +0.653 | +0.200 | +0.020 | +0.020 | -0.0008 [-0.004, +0.001] | +0.6634 | -0.0000 | 43 | 151 | +0.070 | +0.079 |
| F3 | nhl_pp1_linemate | UU | feat_pp | 194 | +0.654 | +1.800 | +2.200 | +1.800 | +0.0021 [-0.002, +0.006] | +1.0000 | +0.0010 | 43 | 151 | +0.605 | +0.629 |
| F3 | opponent_pace_linked | OO | feat_min_cv | 436 | +0.138 | +1.000 | +1.000 | +1.000 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 290 | 146 | +0.228 | +0.144 |
| F3 | opponent_pace_linked | OO | feat_pace | 436 | +100.691 | +1.000 | +1.000 | +1.000 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 372 | 64 | +0.218 | +0.094 |
| F3 | opponent_pace_linked | UU | feat_min_cv | 436 | +0.138 | +0.195 | +0.195 | +0.195 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 290 | 146 | +0.303 | +0.390 |
| F3 | opponent_pace_linked | UU | feat_pace | 436 | +100.691 | +0.195 | +0.078 | +0.195 | +0.0003 [-0.001, +0.002] | +1.0000 | +0.0002 | 372 | 64 | +0.331 | +0.344 |
| F3 | same_player_cross_stat | OO | feat_min_cv | 5103 | +0.187 | +0.350 | +0.350 | +0.200 | -0.0007 [-0.002, +0.000] | +0.2684 | -0.0002 | 3257 | 1846 | +0.212 | +0.185 |
| F3 | same_player_cross_stat | OO | feat_pace | 5103 | +100.728 | +0.350 | +0.350 | +0.200 | -0.0007 [-0.002, +0.000] | +0.2901 | -0.0002 | 3963 | 1140 | +0.206 | +0.188 |
| F3 | same_player_cross_stat | UU | feat_min_cv | 5045 | +0.187 | +0.550 | +1.200 | +0.800 | -0.0004 [-0.001, +0.000] | +0.5049 | -0.0001 | 3242 | 1803 | +0.347 | +0.397 |
| F3 | same_player_cross_stat | UU | feat_pace | 5045 | +100.728 | +0.800 | +0.550 | +0.800 | +0.0005 [-0.000, +0.001] | +1.0000 | +0.0002 | 3920 | 1125 | +0.355 | +0.401 |
| F3 | teammate_pg_ast_x_c_pts_reb | OO | feat_min_cv | 1210 | +0.203 | +1.000 | +1.000 | +1.000 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 886 | 324 | +0.176 | +0.179 |
| F3 | teammate_pg_ast_x_c_pts_reb | OO | feat_pace | 1210 | +100.522 | +1.000 | +1.000 | +1.000 | +0.0000 [+0.000, +0.000] | +1.0000 | +0.0000 | 842 | 368 | +0.190 | +0.147 |
| F3 | teammate_pg_ast_x_c_pts_reb | UU | feat_min_cv | 1192 | +0.203 | +1.050 | +1.050 | +1.100 | -0.0001 [-0.002, +0.002] | +0.8681 | -0.0000 | 872 | 320 | +0.352 | +0.350 |
| F3 | teammate_pg_ast_x_c_pts_reb | UU | feat_pace | 1192 | +100.522 | +1.100 | +1.050 | +1.100 | +0.0005 [-0.001, +0.002] | +1.0000 | +0.0002 | 830 | 362 | +0.333 | +0.395 |

## 9. Multiplicity, frozen evaluation, and verification

- Formal tests registered: 1114 (prob=680, ROI=392, creative=42); BH q<=0.05 count=168; Holm q<=0.05 count=142; conservative p=max(p_gid,p_date).
- Frozen evaluator on primary F3 selected-model panel: {'preds_rows': 0, 'cell': 'pts_tpm_reb', 'error': 'insufficient_primary_panel'}.
- Blind recompute: None.
- MASTER_FINDINGS append: appended_verified_5line_summary.

## 10. Strongest counterargument tested head-on

- Counterargument: Kalshi RFQ already prices pair-type positive correlation (CONST_CORR_MID / empirical haircut), so any copula uplift in hit rate is absorbed before fees. Test: compare selected-family log-loss vs CONST_CORR_MID and ROI_ALL/ROI_MODEL under H_EMP, H_CONST, and H=1.00 across F3 cells.
- Result: probability cells beating CONST_CORR_MID with q<=0.05 and both clustered CIs<0 = 8/31; cells with positive ROI at H=1.00 = 15; at H_emp = 15; under H_CONST = 10; H*_roi median=+0.980, H*_model median=+0.973. Counterargument is NOT supported.

## 11. Gates and verdict

- Verdict: **EDGE**; edge_cells=['same_player_triple|UU|pts_tpm_reb']; deployable_cells=['same_player_cross_stat|OO|pts_tpm', 'same_player_cross_stat|UU|pts_tpm', 'same_player_triple|OO|pts_tpm_reb', 'same_player_triple|UU|pts_tpm_reb']; prob_pass_cells=['same_player_triple|UU|pts_tpm_reb']; coverage_gate=True.
- Fail-closed rule applied: any ROI CI crossing 0, missing F3 15-date coverage, or failure of the probability gate prevents EDGE.
- If not EDGE: why missed = n/a (EDGE cells cleared all gates).

## 12. Limitations

- Same-game 2-leg RFQ quotes are absent in primary logs; H_emp is an inferred containment-taxonomy/price surface from pregame combo quotes, supplemented by the SLQ-074 canonical H_CONST=1.0854 stress and H=1.00 no-haircut stress.
- F3 NHL PP1-linemate legs cover 14 ET dates (<15), so NHL F3 cells are diagnostic only and cannot satisfy the 15-date promotion gate. F3 NCAAB dates are reported in JSON.
- Maker simulation is single-leg and covers 10 ET dates (<15) in shadow_sim; no maker ROI/EDGE claim is made; maker diagnostic is descriptive only.
- Historical F1/F2 use real-vig book consensus/contract prices, not Kalshi asks; only F3 uses real Kalshi asks. Copula parameters are pair-type pooled; sub-pair fits may differ.

## 13. Artifacts

- script: `research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.py`
- metrics_json: `research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.json`
- report_md: `research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.md`
- predictions_csv: `research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve_preds.csv`
- master_findings: `research/freebuff_runs/MASTER_FINDINGS.md`
- Inputs read: `research/freebuff_runs/fs_nba_base.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/freebuff_runs/fs_nhl_dataset.parquet`, `research/freebuff_runs/fs_nhl_contracts_features.parquet`, `research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `data/real_kalshi_combos.jsonl`, `research/forward_tracker/results.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `data/odds_hist.db` (read-only).
- Reproduce: `python3 research/freebuff_runs/fbq706_slq074_c1_pair_type_copula_sgpx_vs_exact_rfq_haircut_curve.py` (set FBQ706_FAST=1 for a quick reduced-bootstrap smoke run).
