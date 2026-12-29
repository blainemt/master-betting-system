# FBQ-628: IDEA-402 Targeted CoS-085C MC Directional SGP Pairs vs Real RFQ

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; zero live wiring; zero bets; no API/secrets; no SQLite writes.

## 1. Executive Summary & Limits
- **Verdict:** NO EDGE (`EDGE=False`, `DEPLOYABLE_FIX=False`. No template beat BOTH baselines on F1&F2 Brier/logloss with clustered 95% CI and BH q<=0.05, and no F3 real-ask taker ROI arm cleared CI>0 & q<=0.05; IDEA-402 SGP pairs = NO EDGE under the stated gate.
- **Multiplicity:** tests=25 with_p=25, BH q<=0.05=0, Holm q<=0.05=0; B=2000 game- and ET-date-clustered bootstrap CIs.
- **CoS-064 guardrails:** zero translated_main_fair / synthetic fair-ask rows used anywhere; real-vig consensus close (nv_over) for B1 on F1/F2; real Kalshi bid/ask/mid on F3; ET slate_date = game_start_utc -> America/New_York (no raw UTC [:10]); Nov 28-29 excluded; spread<=0.05; exact ceil taker fees; settled/DNP results only; odds_hist.db not written; read-only research only.

## 2. Data & Fixed Walk-Forward Split
- Historical panel: `fs_nba_base.parquet` n=73,943 rows over ['2023-24', '2024-25', '2025-26'] games=1,297; pairs per template in JSON.
- Folds: F1 train 2023-24 -> test 2024-25 (train_pairs=0, test_pairs=3996); F2 train 2023-24+2024-25 -> test 2025-26 (train_pairs=0, test_pairs=3886); zero gid overlap; Nov 28-29 excluded.
- F3: quote_time_log NBA prop_points/rebounds/threes nearest-T-30 pregame snapshot per (ticker, side) joined to results.jsonl; 17 ET slate dates (2026-12-03..2026-12-26); 3,002,138 raw rows / 66042 legs / 24 ET dates scanned; settled legs=30,437; full coverage gate=True; spread<=0.05.
- Player role map (star/center/starter/bench) built from 2025-26 fs_nba_base (pre-F3 prior info) and applied to F3 players by normalized name+team.

## 3. Model & Baselines
- Marginal leg probability: real-vig no-vig close (nv_over; 1-nv_over for NO) = B1_market_close on F1/F2; Kalshi side-specific mid on F3.
- Dependence: Gaussian copula correlation rho fit by MLE on train-fold joint-hit likelihood only (no test leakage); model joint P = C(q1,q2;rho). Baseline combo price = independence q1*q2 (Kalshi-mid independence on F3 = B1/Kalshi-mid proxy).
- Creative t2735u candidate: prior role (starter/center/bench) + prior mean_stat + rest/dvp as marginal shifters; rho stability WF-tested across F1/F2 folds (in JSON).

## 4. Templates
- (a) OPP_REBOUND: Team-A STAR PTS/3PT NO + Team-B CENTER REB YES (opponent teams; CoS-085C opp-rebound coupling).
- (b) CANNIB_NO_NO: same team, two players both PTS/3PT NO (cannibalization).
- (c) BENCH_YES: same team, STARTER PTS NO + BENCH PTS/REB YES (starter/bench split).

## 5. F1/F2 OOS vs B1_market_close (Brier/log-loss)
| template | fold | n | games | rho | p_model | p_b1 | dBrier | dLogLoss | CI_lo | CI_hi | p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| OPP_REBOUND | F1 | 684 | 361 | -0.092 | 0.2349 | 0.2494 | 0.00180 | - | 0.00082 | 0.00281 | 1.0000 |
| OPP_REBOUND | F2 | 655 | 348 | 0.145 | 0.2709 | 0.2479 | 0.00056 | - | -0.00112 | 0.00211 | 0.7316 |
| CANNIB_NO_NO | F1 | 878 | 439 | 0.183 | 0.2798 | 0.2505 | 0.00019 | - | -0.00150 | 0.00197 | 0.5917 |
| CANNIB_NO_NO | F2 | 862 | 432 | 0.123 | 0.2698 | 0.2503 | 0.00032 | - | -0.00085 | 0.00155 | 0.7186 |
| BENCH_YES | F1 | 436 | 436 | 0.409 | 0.3188 | 0.2519 | 0.00442 | - | -0.00110 | 0.01001 | 0.9440 |
| BENCH_YES | F2 | 426 | 426 | 0.197 | 0.2823 | 0.2508 | 0.00022 | - | -0.00247 | 0.00289 | 0.5657 |
dBrier/dLogLoss < 0 and CI_hi < 0 means the copula beats independence (B1 close).

## 6. F3 Dec-2026 real-Kalshi vs Kalshi mid & real-ask taker ROI
| template | metric | n | games | dates | p_model | p_kalshi_mid | delta | CI_lo | CI_hi | p_gid |
|---|---|---|---|---|---|---|---|---|---|---|
| OPP_REBOUND | brier | 208 | 104 | 16 | 0.3052 | 0.2958 | 0.00009 | -0.00088 | 0.00108 | 0.5727 |
| OPP_REBOUND | logloss | 208 | 104 | 16 | 0.3052 | 0.2958 | 0.00125 | -0.00230 | 0.00458 | 0.7641 |
| CANNIB_NO_NO | brier | 104 | 104 | 16 | 0.7111 | 0.7045 | -0.00059 | -0.00176 | 0.00068 | 0.1799 |
| CANNIB_NO_NO | logloss | 104 | 104 | 16 | 0.7111 | 0.7045 | -0.00152 | -0.00442 | 0.00160 | 0.1714 |
| BENCH_YES | brier | 104 | 104 | 16 | 0.2314 | 0.2199 | 0.00001 | -0.00204 | 0.00196 | 0.5032 |
| BENCH_YES | logloss | 104 | 104 | 16 | 0.2314 | 0.2199 | -0.00383 | -0.01628 | 0.00621 | 0.2704 |
- delta < 0 & CI_hi < 0: copula model beats Kalshi-mid independence calibration.
| arm | n | games | dates | avg_price | hit_rate | roi | CI_lo_gid | CI_hi_gid | p_pos_gid |
|---|---|---|---|---|---|---|---|---|---|
| taker_real_ask | 9 | 0 | 0 | - | - | - | - | - | - |
| taker_real_ask | 12 | 0 | 0 | - | - | - | - | - | - |
- Real-ask taker ROI: bet when model_fair > combo_ask + exact ceil taker fee (spread<=0.05); net-of-fee ROI with clustered 95% CI > 0 required.

## 7. Maker Simulation (CoS-064 guardrail 3)
- maker_fill_simulator.py on `fbq404_work/shadow_sim.parquet`: cache rows=9989, maker rows=9989; arm=bid1c (bid+1c passive), band=ALL35-95.
  fill_rate=0.2511 y_fill=0.5104 roi_fill_ceil=-1.78% adverse_vs_all=0.0047
  ci_gid_roi={'n_clusters': 435, 'fill_rate': [0.2379857139345564, 0.2640247326114797], 'y_fill': [0.48703618062076304, 0.5322065757614375], 'y_all': [0.5042642118245645, 0.5072778537376956], 'adverse_vs_all': [-0.018811692082966493, 0.026493350820738046], 'adverse_vs_unfilled': [-0.0250089823792186, 0.035347047893145495], 'realized_minus_ask': [-0.008757600965449511, -0.008092718372352434], 'tail_bust_rate': [0.4927221462623043, 0.4957357881754355], 'roi_fill_ceil': [-0.04945418195123532, 0.01573651766121656], 'roi_uncond_ceil': [-0.01195291664776787, -0.011246199826676476], 'p_roi_fill_pos': 0.8450774612693653, 'p_rma_two': 0.0009995002498750624} ci_date_roi={'n_clusters': 10, 'fill_rate': [0.23624698827726018, 0.27396677562340127], 'y_fill': [0.4858599424001121, 0.5338313542484868], 'y_all': [0.5023472666954667, 0.5100246022509844], 'adverse_vs_all': [-0.01919670558010028, 0.02854284445750859], 'adverse_vs_unfilled': [-0.02522660871050819, 0.03930229092629817], 'realized_minus_ask': [-0.009094906085864347, -0.007874715026617992], 'tail_bust_rate': [0.4899753977490156, 0.4976527333045333], 'roi_fill_ceil': [-0.04603393610716471, 0.01159392698500254], 'roi_uncond_ceil': [-0.012051226408619041, -0.011018886315291467], 'p_roi_fill_pos': 0.8875562218890555, 'p_rma_two': 0.0009995002498750624}
- Reported as diagnostic only; not the primary EDGE claim (primary = taker SGP pair).

## 8. Verdict & Gate
- EDGE requires beat BOTH B1_market_close & Kalshi mid on F1&F2 Brier/logloss (clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker ROI on F3 (CI>0, q<=0.05). DEPLOYABLE FIX requires matched F1&F2 B1 beat or F3 calibration/|Delta_AS| improvement q<=0.05.
- EDGE=False DEPLOYABLE_FIX=False f1_ok=False f2_ok=False matched=False f3_score_pass=False f3_roi_pass=False.

## 9. Artifacts
- Script: `fbq628_idea402_cos085c_targeted_positive_corr_sgp_pairs_rfq.py`; Metrics: `fbq628_idea402_cos085c_targeted_positive_corr_sgp_pairs_rfq.json`; Report: `fbq628_idea402_cos085c_targeted_positive_corr_sgp_pairs_rfq.md`; 5-line verified summary appended to `MASTER_FINDINGS.md` (via verify_study_evidence.py).
