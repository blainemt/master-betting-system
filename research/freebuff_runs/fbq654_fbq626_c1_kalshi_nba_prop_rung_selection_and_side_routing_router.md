# FBQ-654 — FBQ-626 Child #1: Optimal Rung-Selection & YES/NO Side Router Across Liquid Kalshi NBA Prop Ladders (main-1, main, main+1)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- Run (PT): 2026-12-25T22:05:50.336088-08:00; B=2000 gid + ET-date clustered bootstrap; BH + Holm across 76 formal cells (BH<=0.05=43, Holm<=0.05=0).
- Research only: zero API calls, zero live wiring/bets, zero DB writes; `odds_hist.db` opened `?mode=ro` only; `translated_main_fair` used=0; exact ceil taker fee; H29 RFQ cut=1.0854 noted (single-leg taker arms do not use RFQ); Nov 28-29 and scalar/DNP excluded.

## 1. Strongest Counterargument First

- **Historical 2023-26 Kalshi mid does not exist locally** (quote_time_log begins 2026-12-03). The mandatory F1/F2 dual-baseline gate (beat BOTH B1_market_close AND Kalshi mid) is structurally uncertifiable, forcing `NO EDGE` (same gap as FBQ-626/650/658).
- **Kalshi's ladder is already near-internally-consistent.** Probit CDF fit to all liquid rungs has main-rung Brier 0.18648 vs raw Kalshi mid 0.18333 (see Section 3), so `rung_slope_tax` offers little exploitable mispricing after spread + ceil fee.
- **Naive main-line YES taker ROI on F3 = -7.41%** (spread + ceil fee is the dominant friction; the lowest-friction router reduces mean spread + fee from 0.0350 to 0.0310, i.e. <0.5c).

## 2. Data & Coverage Audit

- **F3 Dec-2026 full quote_time_log:** tickers=24,113, legs=48,226, ET dates=20 (2026-12-03 00:00:00..2026-12-26 00:00:00), games=116, coverage gate=True; settled YES rungs=13,413, long (rung,side) rows=17,010, ladders=5,067 over 18 ET dates / 105 games; scalar excluded=365.
- **F1/F2 historical real-vig bookmaker ladders (odds_hist.db `?mode=ro` + fs_nba_base + consensus_main):** long rows=227,298, ladders=73,141, dates=472, games=1284, seasons=['2023-24', '2024-25', '2025-26'], matched consensus_main=73,943, max|consensus_main fair - nv_over|=0.000000, translated_main_fair rows used=0.

## 3. Ladder Geometry & Friction Decomposition (F3 real Kalshi)

| rung_off | n | YES ask | spread | ceil fee | spread+fee | rung_slope_tax | hit | YES mid |
|---|---|---|---|---|---|---|---|---|
| -1 | 1387 | 0.4827 | 0.0188 | 0.0173 | 0.0361 | 0.0138 | 0.4758 | 0.4733 |
| 0 | 5067 | 0.3471 | 0.0191 | 0.0159 | 0.0350 | 0.0123 | 0.3361 | 0.3376 |
| 1 | 2051 | 0.1429 | 0.0217 | 0.0119 | 0.0336 | 0.0151 | 0.1277 | 0.1321 |

- 3-rung parametric-CDF-fitted ladders: n=328; main-rung Brier Kalshi mid=0.18333, probit-CDF smooth=0.18648, live model_p=0.15085 (all main).

## 4. F1/F2 Expanding WF Router Suite (real-vig consensus_main / book devig)

- Folds: F1: train=['2023-24'] test=2024-25 (n_train=71126, n_test=71346, gid_overlap=0); F2: train=['2023-24', '2024-25'] test=2025-26 (n_train=142472, n_test=84826, gid_overlap=0).
- Naive main YES real-vig bookmaker ROI=-9.41%; hist B1 pass=10, devig pass=0, dual matched=[]; historical Kalshi mid unavailable.
| best cell (model - baseline) | n | dBrier | dLogLoss | gid CI | date CI | BH q | real-vig ROI |
|---|---|---|---|---|---|---|---|
| HIST|M_HIST_CREATIVE|EDGE_THRESHOLD_t0.02|vs_B1_market_close | 22971 | -0.00576 | -0.01160 | [-0.0063, -0.0053] | [-0.0064, -0.0051] | 0.0023 | -10.02% |
| HIST|M_HIST_CORE|EDGE_THRESHOLD_t0.02|vs_B1_market_close | 22969 | -0.00576 | -0.01160 | [-0.0063, -0.0052] | [-0.0064, -0.0051] | 0.0023 | -10.00% |
| HIST|M_HIST_CORE|EDGE_THRESHOLD_t0.01|vs_B1_market_close | 26078 | -0.00504 | -0.01014 | [-0.0055, -0.0045] | [-0.0057, -0.0044] | 0.0023 | -9.25% |
| HIST|M_HIST_CREATIVE|EDGE_THRESHOLD_t0.01|vs_B1_market_close | 26077 | -0.00503 | -0.01012 | [-0.0055, -0.0045] | [-0.0056, -0.0043] | 0.0023 | -9.31% |
| HIST|M_HIST_CREATIVE|EDGE_THRESHOLD_t0.00|vs_B1_market_close | 30186 | -0.00430 | -0.00865 | [-0.0048, -0.0038] | [-0.0049, -0.0037] | 0.0023 | -8.41% |
| HIST|M_HIST_CORE|EDGE_THRESHOLD_t0.00|vs_B1_market_close | 30184 | -0.00429 | -0.00864 | [-0.0048, -0.0038] | [-0.0049, -0.0037] | 0.0023 | -8.40% |
| HIST|M_HIST_CREATIVE|SLOPE_TAX_MIN|vs_B1_market_close | 48560 | -0.00235 | -0.00472 | [-0.0027, -0.0020] | [-0.0027, -0.0020] | 0.0023 | -8.02% |
| HIST|M_HIST_CORE|SLOPE_TAX_MIN|vs_B1_market_close | 48560 | -0.00235 | -0.00471 | [-0.0027, -0.0020] | [-0.0027, -0.0020] | 0.0023 | -8.02% |

**Best F1/F2 cells vs real-vig bookmaker devig mid (historical Kalshi mid proxy, NOT Kalshi mid):**

| cell | n | dBrier | dLogLoss | BH q |
|---|---|---|---|---|
| HIST|M_HIST_CREATIVE|NAIVE_MAIN_YES|vs_Kalshi_mid_or_book_devig | 48560 | 0.00047 | 0.00099 | 0.0057 |
| HIST|M_HIST_CORE|SIDE_ONLY|vs_Kalshi_mid_or_book_devig | 48560 | 0.00047 | 0.00099 | 0.0057 |
| HIST|M_HIST_CREATIVE|SIDE_ONLY|vs_Kalshi_mid_or_book_devig | 48560 | 0.00047 | 0.00099 | 0.0042 |
| HIST|M_HIST_CORE|NAIVE_MAIN_YES|vs_Kalshi_mid_or_book_devig | 48560 | 0.00047 | 0.00099 | 0.0072 |
| HIST|M_HIST_CREATIVE|LOWEST_FRICTION|vs_Kalshi_mid_or_book_devig | 48560 | 0.00502 | 0.01031 | 0.0023 |

## 5. F3 Dec-2026 Expanding WF Router Suite (real Kalshi asks & mid)

- Folds: 1: train ['2026-12-03', '2026-12-05'] test ['2026-12-06', '2026-12-08'] (gid_overlap=0); 2: train ['2026-12-03', '2026-12-08'] test ['2026-12-10', '2026-12-12'] (gid_overlap=0); 3: train ['2026-12-03', '2026-12-12'] test ['2026-12-13', '2026-12-17'] (gid_overlap=0); 4: train ['2026-12-03', '2026-12-17'] test ['2026-12-18', '2026-12-22'] (gid_overlap=0); 5: train ['2026-12-03', '2026-12-22'] test ['2026-12-23', '2026-12-25'] (gid_overlap=0).
- Naive main YES taker ROI=-7.41%; F3 Kalshi-mid pass=0, B1_market_close pass=1, matched both=[], real-ask taker ROI pass=0.
| best F3 score cell | n | dBrier | dLogLoss | gid CI | date CI | BH q |
|---|---|---|---|---|---|---|
| F3|M_CDF_SMOOTH|SLOPE_TAX_MIN|vs_B1_market_close | 5067 | -0.00023 | -0.00090 | [-0.0004, -0.0001] | [-0.0004, -0.0001] | 0.0177 |
| F3|M_WF_CREATIVE|NAIVE_MAIN_YES|vs_B1_market_close | 4743 | -0.00016 | -0.00047 | [-0.0005, 0.0002] | [-0.0005, 0.0003] | 0.6282 |
| F3|M_WF_CORE|NAIVE_MAIN_YES|vs_B1_market_close | 4743 | -0.00014 | -0.00049 | [-0.0005, 0.0002] | [-0.0005, 0.0003] | 0.6114 |
| F3|M_WF_CORE|SLOPE_TAX_MIN|vs_B1_market_close | 4743 | -0.00005 | -0.00010 | [-0.0004, 0.0003] | [-0.0004, 0.0004] | 0.9552 |
| F3|M_CDF_SMOOTH|LOWEST_FRICTION|vs_B1_market_close | 5067 | -0.00004 | -0.00044 | [-0.0003, 0.0002] | [-0.0003, 0.0002] | 0.7976 |
| F3|M_WF_CREATIVE|SLOPE_TAX_MIN|vs_B1_market_close | 4743 | -0.00003 | -0.00002 | [-0.0004, 0.0003] | [-0.0004, 0.0004] | 0.9835 |
| F3|M_CDF_SMOOTH|SIDE_ONLY|vs_B1_market_close | 5067 | -0.00003 | -0.00052 | [-0.0003, 0.0002] | [-0.0002, 0.0002] | 0.8516 |
| F3|M_CDF_SMOOTH|NAIVE_MAIN_YES|vs_B1_market_close | 5067 | 0.00001 | -0.00040 | [-0.0003, 0.0003] | [-0.0003, 0.0003] | 0.9835 |

| best F3 taker ROI cell | n | dates | ROI | gid CI | date CI | BH q | spread+fee | slope tax | rungs | YES rate |
|---|---|---|---|---|---|---|---|---|---|---|
| F3|M_WF_CREATIVE|SIDE_ONLY|vs_B1_market_close | 4743 | 15 | -2.82% | [-4.40, -1.30] | [-4.67, -1.40] | 0.9168 | 0.0346 | 0.0143 | {'0': 4743} | 0.40333122496310353 |
| F3|M_WF_CREATIVE|SIDE_ONLY|vs_Kalshi_mid_or_book_devig | 4743 | 15 | -2.82% | [-4.35, -1.18] | [-4.73, -1.43] | 0.7540 | 0.0346 | 0.0143 | {'0': 4743} | 0.40333122496310353 |
| F3|M_WF_CORE|EDGE_THRESHOLD_t0.00|vs_B1_market_close | 333 | 15 | -3.08% | [-8.74, 2.55] | [-9.08, 0.63] | 0.7222 | 0.0235 | 0.0089 | {'0': 238, '-1': 92, '1': 3} | 0.9459459459459459 |
| F3|M_WF_CORE|EDGE_THRESHOLD_t0.00|vs_Kalshi_mid_or_book_devig | 333 | 15 | -3.08% | [-9.07, 2.73] | [-8.95, 0.82] | 0.6920 | 0.0235 | 0.0089 | {'0': 238, '-1': 92, '1': 3} | 0.9459459459459459 |
| F3|M_WF_CORE|SIDE_ONLY|vs_B1_market_close | 4743 | 15 | -3.45% | [-5.19, -1.72] | [-6.46, -1.64] | 0.9835 | 0.0346 | 0.0134 | {'0': 4743} | 0.42947501581277675 |
| F3|M_WF_CORE|SIDE_ONLY|vs_Kalshi_mid_or_book_devig | 4743 | 15 | -3.45% | [-5.28, -1.81] | [-6.56, -1.58] | 0.5435 | 0.0346 | 0.0134 | {'0': 4743} | 0.42947501581277675 |
| F3|M_WF_CORE|LOWEST_FRICTION|vs_B1_market_close | 4743 | 15 | -4.31% | [-5.92, -2.55] | [-5.89, -2.57] | 0.7849 | 0.0310 | 0.0107 | {'0': 3205, '1': 1159, '-1': 379} | 0.5121231288214211 |
| F3|M_WF_CORE|LOWEST_FRICTION|vs_Kalshi_mid_or_book_devig | 4743 | 15 | -4.31% | [-5.98, -2.60] | [-5.80, -2.63] | 0.3253 | 0.0310 | 0.0107 | {'0': 3205, '1': 1159, '-1': 379} | 0.5121231288214211 |

**Paired routing gain vs naive main YES (F3, exact ceil taker fee):** n=4742 ladders / 15 ET dates; naive ROI=-7.41% -> SIDE_ONLY router ROI=-2.83%; paired Delta ROI=8.35pp (gid CI [2.60, 14.27], date CI [2.21, 12.90], p=0.0110); Delta spread+fee=-0.04c (gid CI [-0.05, -0.04]); main-definition sensitivity (|mid-0.5| min instead of max volume): naive main YES ROI=-6.02% (still negative).

## 6. Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)

- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows=9989, NBA rows=5536, ET dates=10 (<15 diagnostic only), maker claim allowed=False.
| arm | n_fill | fill_rate | y_all | y_fill | AS | AS gid CI | fill ROI | p(ROI<=0) |
|---|---|---|---|---|---|---|---|---|
| SHADOW|NBA_PROPS|ALL_NBA|bid | 677 | 0.122 | 0.5004 | 0.5362 | 0.0358 | [-0.0104, 0.0796] | -3.61% | 0.8996 |
| SHADOW|NBA_PROPS|ALL_NBA|bid1c | 1476 | 0.267 | 0.5004 | 0.5156 | 0.0152 | [-0.0144, 0.0431] | -2.92% | 0.9340 |
| SHADOW|NBA_PROPS|MID_35_65|bid | 80 | 0.191 | 0.4916 | 0.4500 | -0.0416 | [-0.1827, 0.0941] | -4.94% | 0.6582 |
| SHADOW|NBA_PROPS|MID_35_65|bid1c | 130 | 0.310 | 0.4916 | 0.4615 | -0.0301 | [-0.1134, 0.0502] | -2.42% | 0.5987 |
| SHADOW|NBA_PROPS|HIGH_80_95|bid | 188 | 0.112 | 0.8748 | 0.8564 | -0.0184 | [-0.0749, 0.0286] | -1.41% | 0.6832 |
| SHADOW|NBA_PROPS|HIGH_80_95|bid1c | 457 | 0.271 | 0.8748 | 0.8643 | -0.0104 | [-0.0375, 0.0133] | -1.29% | 0.7781 |
| SHADOW|NBA_PROPS|LOW_05_20|bid | 113 | 0.070 | 0.1175 | 0.1416 | 0.0241 | [-0.0405, 0.1016] | 4.23% | 0.4443 |
| SHADOW|NBA_PROPS|LOW_05_20|bid1c | 355 | 0.220 | 0.1175 | 0.1239 | 0.0064 | [-0.0282, 0.0403] | -5.29% | 0.6557 |

- FBQ-404 shadow_sim cache covers 10 ET dates (<15): fill-conditional maker results are diagnostic only; no maker ROI/EDGE claim is certified.

## 7. Frozen Evaluator + Blind Recompute

- frozen_evaluator: rows=4743, variant=F3_NBA_PROPS_RUNG_SIDE_ONLY_ROUTER, metrics={"n": 4743, "brier": 0.14507702026052013, "brier_model": 0.14507702026052013, "brier_market": 0.14505199240986716, "brier_skill_vs_market": -0.00017254399775668006, "log_loss": 0.4576342876477789, "ece_10bin": 0.017850028667568855, "roi_pre_fee": -0.03206527867519221, "roi_post_fee": -0.05665238230156386, "hit_rate": 0.6940754796542273}.
- blind_recompute: result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL.

## 8. Gates, Verdict & Artifacts

- Historical 2023-26 Kalshi mid does not exist locally (quote_time_log starts 2026-12-03), so the mandatory F1/F2 dual-baseline B1_market_close + Kalshi mid gate cannot be certified; per CoS-064 and Blindspots Pass 178 this forces NO EDGE regardless of F3 results.
- **Verdict: NO EDGE** — formal tests=76, BH q<=0.05=43, Holm q<=0.05=0.
- Script: `research/freebuff_runs/fbq654_fbq626_c1_kalshi_nba_prop_rung_selection_and_side_routing_router.py`; JSON: `fbq654_fbq626_c1_kalshi_nba_prop_rung_selection_and_side_routing_router.json`; report: `fbq654_fbq626_c1_kalshi_nba_prop_rung_selection_and_side_routing_router.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
- Creative t2735u causal variables WF-tested: f_rung_slope_tax, f_cdf_kink, f_cdf_slope, f_friction, f_fee, f_spread_ratio, f_vol_share, f_mid_change, f_spread_delta, f_main_mid_gap, f_z_line_rel, f_overround, f_n_books, f_line_vs_main, f_min_cv, f_blowout_damp, f_rest_load, f_pace_x_min, f_min_risk_proxy.
