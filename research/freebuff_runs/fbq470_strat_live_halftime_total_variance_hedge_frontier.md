# FBQ-470: Halftime Live-Total Pace-Shock & Foul-Rate Regime

- **Verdict:** `DEPLOYABLE FIX` | EDGE=False | DEPLOYABLE_FIX=True | F3 coverage gate=True
- **Gates:** hist F1=True F2=True matched=True (4/4 matched cells); F3 taker pass=False (arms=[]); F3 shadow maker pass=False; tail-bust pass=True; |Delta_AS| pass=False (0 cells)
- **Multiplicity:** tests=198 formal=198 families=11; BH q<=0.05=60; Holm q<=0.05=58
- **F3 coverage:** quote_time_log rows=2,939,804, unique legs=65,197, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled ET dates=22; full 15+ date / 23k+ leg gate=True.
- **Guardrails:** fs_parlay_legs NCAAB price_source={'book_game_contract': 68286}; translated_main_fair NCAAB rows=0; maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows=1,758, mapped=1,729, dates=10); read-only inputs; no live wiring/API/secrets/bets/git push.

## 1. Data & Fixed Split
- NCAAB historical dataset: 19,140 games with real-vig closing lines {'2023-24': 5443, '2024-25': 5761, '2025-26': 5703, '2026-27': 2233}; first-half scores merged for all rows; closing-line B1 baseline and halftime location-scale Student-t models.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded; zero gid overlap in walk-forward folds.
- NBA 2025-26 training panel: 1,225 games with 1H play-by-play box splits (eFG, FTA rate, fouls/poss, pace) and m461 causal pregame priors; F3 NBA 2026-27 feature rows=104 across 16 ET dates.
- F3 NCAAB totals mapped: 6,522 legs, 624 games, 17 ET dates, outcome agreement=0.998928; F3 NBA totals mapped: 3,013 tickers, 104 games, 16 ET dates.
- Live NBA real-ask TOTAL panel: earliest period-3 snapshot per event; 89 events, 15 ET dates, 2031 both-side lines (4062 legs), spread<=0.05 derived from both-side asks (mean=0.01533, median=0.01).

## 2. Historical Out-of-Sample F1/F2 (NCAAB totals vs B1 closing static Student-t)
| spec | fold | n_train | n_test | df | mu_sd | sigma_mean | Brier | logloss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1_CLOSING_STATIC | F1 | 5443 | 5761 | 7.47 | 0.000 | 14.458 | 0.162047 | 0.495230 |
| PRIOR_PRETIP | F1 | 5443 | 5761 | 7.50 | 0.000 | 14.350 | 0.162172 | 0.495749 |
| HALF_BASIC | F1 | 5443 | 5761 | 9.64 | 10.902 | 10.676 | 0.116456 | 0.366756 |
| HALF_REGIME_STRONG | F1 | 5443 | 5761 | 9.71 | 10.967 | 10.685 | 0.116792 | 0.368005 |
| HALF_REGIME_FULL | F1 | 5443 | 5761 | 9.75 | 10.981 | 10.667 | 0.117294 | 0.369529 |
| B1_CLOSING_STATIC | F2 | 11204 | 5703 | 7.46 | 0.000 | 14.317 | 0.169161 | 0.512954 |
| PRIOR_PRETIP | F2 | 11204 | 5703 | 7.59 | 0.000 | 14.459 | 0.169203 | 0.513145 |
| HALF_BASIC | F2 | 11204 | 5703 | 8.41 | 11.136 | 10.550 | 0.120201 | 0.375773 |
| HALF_REGIME_STRONG | F2 | 11204 | 5703 | 8.40 | 11.159 | 10.548 | 0.120123 | 0.375576 |
| HALF_REGIME_FULL | F2 | 11204 | 5703 | 8.43 | 11.184 | 10.548 | 0.120292 | 0.376020 |
- OOS score tests with BH q<=0.05: 26; primary spec `HALF_REGIME_FULL` beats B1 in matched F1&F2 cells=True.
- Note: B1_NAIVE (mu = 1H shock) and HALF_BASIC are also evaluated in JSON; the gate compares against pre-tip closing B1. Incremental gain over B1_NAIVE is small, so most of the score gain is from using halftime information at all, not from the foul/pace regime interactions.

## 3. Mechanism: 1H Pace-Shock Persistence & Foul/Shooting Regimes
| sport | kind | variable | bucket | n | slope | mean_shock | mean_y_tot |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NCAAB | regime | fouls_pg | low | 1056 | 1.1708 | -4.059 | 0.181 |
| NCAAB | regime | fouls_pg | mid | 1780 | 1.1484 | -4.451 | 0.439 |
| NCAAB | regime | fouls_pg | high | 2721 | 1.0984 | -4.572 | 0.718 |
| NCAAB | regime | three_pa_rate | low | 1418 | 1.1564 | -4.395 | 0.339 |
| NCAAB | regime | three_pa_rate | mid | 1680 | 1.1441 | -4.725 | 0.020 |
| NCAAB | regime | three_pa_rate | high | 2459 | 1.1003 | -4.261 | 0.980 |
| NCAAB | shock_magnitude | h1_shock | extreme_abs_gt12 | 1617 | 1.1219 | -10.781 | -6.175 |
| NCAAB | shock_magnitude | h1_shock | moderate_abs_le8 | 2973 | 1.2989 | -0.939 | 4.275 |
| NCAAB | shock_magnitude | h1_shock | extreme_neg_lt_m12 | 1296 | 0.9544 | -17.587 | -13.914 |
| NCAAB | shock_magnitude | h1_shock | extreme_pos_gt12 | 321 | 1.1186 | 16.699 | 25.073 |
| NCAAB | quadratic_train | h1_shock | quad_coef | 11204 | 0.0005 | 1.125 | - |

NBA 2025-26 training 1H box-regime slopes (y_tot on h1_shock):
| variable | bucket | n | slope | mean_shock | mean_y_tot |
| --- | --- | --- | --- | --- | --- |
| h1_efg | low | 403 | 1.0166 | -9.452 | -10.138 |
| h1_efg | mid | 418 | 1.0689 | 0.604 | 1.426 |
| h1_efg | high | 404 | 1.0413 | 11.624 | 10.087 |
| h1_fouls_poss | low | 404 | 1.0255 | -1.066 | -1.413 |
| h1_fouls_poss | mid | 417 | 0.9473 | 1.558 | 0.924 |
| h1_fouls_poss | high | 404 | 1.0287 | 2.277 | 1.908 |
| h1_fta_rate | low | 403 | 1.0659 | -1.781 | -2.366 |
| h1_fta_rate | mid | 420 | 0.9001 | 1.051 | 1.169 |
| h1_fta_rate | high | 402 | 1.0335 | 3.521 | 2.607 |
| h1_3pa_rate | low | 400 | 1.0232 | 1.499 | 0.295 |
| h1_3pa_rate | mid | 421 | 0.9918 | 0.814 | -0.120 |
| h1_3pa_rate | high | 404 | 0.9850 | 0.488 | 1.282 |
| h1_shock | extreme_abs_gt12 | 383 | 0.9943 | 2.600 | 1.863 |
| h1_shock | moderate_abs_le8 | 620 | 1.1180 | 0.073 | -0.577 |
- Interpretation: aggregate 1H pace shock persists into the final total (slope near 1.0); extreme negative shocks revert more than moderate shocks. High-foul and high-3PA pregame regimes show only small slope differences, so the mean-reversion claim is not supported in aggregate; the 1H box model gain over the naive 1H-shock baseline is small.

## 4. F3 Real-Ask Scoring & Live Halftime Re-Entry (NBA totals)
F3 NBA pregame Kalshi totals (real asks, 104 games / 16 ET dates):
| spec | n_tickers | Brier | logloss | pred_hit | actual_hit |
| --- | --- | --- | --- | --- | --- |
| B1_STATIC | 3013 | 0.158561 | 0.482905 | 0.5054 | 0.5211 |
| B1_NAIVE | 3013 | 0.116708 | 0.362623 | 0.5120 | 0.5211 |
| PRIOR_PRETIP | 3013 | 0.159425 | 0.486194 | 0.5053 | 0.5211 |
| HALF_BASIC | 3013 | 0.116380 | 0.361804 | 0.5025 | 0.5211 |
| HALF_BOX | 3013 | 0.116383 | 0.361408 | 0.5019 | 0.5211 |
| HALF_BOX_REGIME | 3013 | 0.119824 | 0.369165 | 0.5085 | 0.5211 |
- Market mid Brier=0.157299; market mid logloss=0.479460.

F3 NCAAB totals retrospective score (pre-tip real Kalshi asks; h1-informed model, not a pregame trade):
| spec | n_legs | Brier | logloss | df |
| --- | --- | --- | --- | --- |
| B1_CLOSING_STATIC | 6522 | 0.127186 | 0.412775 | 7.56 |
| PRIOR_PRETIP | 6522 | 0.127344 | 0.413684 | 7.62 |
| HALF_BASIC | 6522 | 0.092291 | 0.300742 | 9.12 |
| HALF_REGIME_STRONG | 6522 | 0.092403 | 0.300919 | 9.13 |
| HALF_REGIME_FULL | 6522 | 0.092567 | 0.301060 | 9.14 |

Live NBA halftime real-ask taker arms (primary model `HALF_BOX`, exact ceil 0.07 fee, spread<=0.05):
| model | arm | n | games | dates | avg_px | hit | avg_edge | ROI | CI gid | q_gid | CI date | q_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1_NAIVE | all_tau03 | 809 | 74 | 15 | 0.369 | 0.336 | 0.094 | -12.91% | [-33.49%, +8.08%] | 0.4593 | [-33.88%, +4.60%] | 0.4181 |
| B1_NAIVE | alt_tau03 | 752 | 73 | 15 | 0.359 | 0.330 | 0.093 | -12.09% | [-33.24%, +9.72%] | 0.5123 | [-33.67%, +5.06%] | 0.4181 |
| B1_NAIVE | alt_tau05 | 539 | 58 | 15 | 0.355 | 0.306 | 0.115 | -17.59% | [-39.73%, +7.90%] | 0.4181 | [-46.03%, +4.59%] | 0.4181 |
| B1_NAIVE | alt_yes_tau03 | 351 | 33 | 13 | 0.334 | 0.302 | 0.092 | -13.96% | [-48.15%, +21.15%] | 0.6427 | [-49.78%, +13.93%] | 0.5674 |
| B1_NAIVE | alt_no_tau03 | 401 | 41 | 12 | 0.380 | 0.354 | 0.094 | -10.64% | [-34.56%, +14.34%] | 0.6427 | [-28.17%, +7.92%] | 0.4547 |
| HALF_BASIC | all_tau03 | 877 | 80 | 15 | 0.338 | 0.336 | 0.100 | -4.98% | [-25.14%, +17.93%] | 0.7319 | [-29.48%, +17.57%] | 0.7491 |
| HALF_BASIC | alt_tau03 | 821 | 80 | 15 | 0.326 | 0.330 | 0.099 | -3.54% | [-24.13%, +18.97%] | 0.7877 | [-30.22%, +18.71%] | 0.8291 |
| HALF_BASIC | alt_tau05 | 603 | 69 | 15 | 0.317 | 0.318 | 0.120 | -4.56% | [-29.73%, +22.82%] | 0.7623 | [-33.05%, +18.74%] | 0.7623 |
| HALF_BASIC | alt_yes_tau03 | 314 | 31 | 13 | 0.293 | 0.312 | 0.096 | +0.98% | [-39.94%, +42.34%] | 0.9925 | [-36.14%, +28.47%] | 0.9454 |
| HALF_BASIC | alt_no_tau03 | 507 | 52 | 13 | 0.347 | 0.341 | 0.101 | -5.92% | [-30.70%, +19.83%] | 0.7378 | [-30.75%, +16.93%] | 0.7253 |
| HALF_BOX | all_tau03 | 852 | 76 | 15 | 0.346 | 0.337 | 0.099 | -7.00% | [-27.87%, +14.91%] | 0.6978 | [-30.91%, +15.06%] | 0.6978 |
| HALF_BOX | alt_tau03 | 796 | 76 | 15 | 0.335 | 0.328 | 0.099 | -6.47% | [-27.34%, +17.11%] | 0.6978 | [-31.46%, +14.65%] | 0.7020 |
| HALF_BOX | alt_tau05 | 600 | 65 | 15 | 0.320 | 0.312 | 0.118 | -7.18% | [-32.44%, +21.14%] | 0.7214 | [-36.50%, +17.39%] | 0.7056 |
| HALF_BOX | alt_yes_tau03 | 300 | 30 | 12 | 0.312 | 0.317 | 0.095 | -3.48% | [-46.33%, +37.67%] | 0.8677 | [-42.64%, +28.39%] | 0.8871 |
| HALF_BOX | alt_no_tau03 | 496 | 50 | 13 | 0.348 | 0.335 | 0.101 | -8.09% | [-32.41%, +19.31%] | 0.6978 | [-31.56%, +15.88%] | 0.6978 |
- Unconditional live cheapest-side baseline: n=2031, ROI=-9.76%, hit=0.190. Primary arm 1c extra slippage ROI=-9.06%.

## 5. Pre-Tip Alt-Total Static Hold vs Halftime Re-Entry / Hedge
| pregame side | halftime rule | pos | triggers | dates | static ROI | rule ROI | dProfit/pos | CI gid | p_gid | CI date | p_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| favorite | reentry_tau03 | 1342 | 238 | 15 | -5.73% | -6.90% | -0.0145 | [-0.0389, 0.0102] | 0.2579 | [-0.0360, 0.0054] | 0.1579 |
| favorite | hedge_tau03 | 1342 | 283 | 15 | -5.73% | -5.68% | -0.0018 | [-0.0196, 0.0186] | 0.8396 | [-0.0169, 0.0173] | 0.8476 |
| favorite | hedge_tau05 | 1342 | 192 | 15 | -5.73% | -5.54% | -0.0000 | [-0.0156, 0.0186] | 0.9345 | [-0.0147, 0.0181] | 1.0000 |
| underdog | reentry_tau03 | 1372 | 286 | 15 | -3.00% | -3.30% | -0.0021 | [-0.0192, 0.0177] | 0.8286 | [-0.0169, 0.0149] | 0.8066 |
| underdog | hedge_tau03 | 1372 | 241 | 15 | -3.00% | -6.13% | -0.0140 | [-0.0370, 0.0091] | 0.2709 | [-0.0340, 0.0059] | 0.1379 |
| underdog | hedge_tau05 | 1372 | 193 | 15 | -3.00% | -6.40% | -0.0136 | [-0.0342, 0.0080] | 0.2239 | [-0.0314, 0.0020] | 0.0930 |
- Paired bootstrap over pregame alt-total favorite/underdog positions. Re-entry/hedge capital is added only when the live HALF_BOX edge threshold triggers; positive delta means the live rule improves per-position profit over static hold.

## 6. Maker Fill-Conditional Simulation (shadow_sim.parquet; diagnostic only)
| selection | policy | n | n_fill | games | dates | fill_rate | y_all | y_fill | adverse_vs_all | roi_fill | CI gid | p_gid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all | bid | 1729 | 197 | 265 | 10 | 0.114 | 0.510 | 0.472 | -0.0375 | -1.05% | [-19.89%, +17.09%] | 1.0000 |
| all | bid1c | 1729 | 369 | 265 | 10 | 0.213 | 0.510 | 0.458 | -0.0515 | -3.33% | [-14.15%, +8.21%] | 1.0000 |
| alt | bid | 1605 | 161 | 262 | 10 | 0.100 | 0.510 | 0.497 | -0.0134 | +6.27% | [-10.49%, +23.32%] | 0.4508 |
| alt | bid1c | 1605 | 328 | 262 | 10 | 0.204 | 0.510 | 0.473 | -0.0377 | +0.91% | [-10.27%, +12.34%] | 0.8346 |
| alt_pos_ev | bid | 104 | 3 | 68 | 10 | 0.029 | 0.654 | 1.000 | 0.3462 | +31.58% | [+11.11%, +47.06%] | 0.0010 |
| alt_pos_ev | bid1c | 104 | 9 | 68 | 10 | 0.087 | 0.654 | 0.889 | 0.2350 | +17.99% | [+7.09%, +29.54%] | 0.0160 |
- Shadow cache has 10 NCAAB ET dates (<15), so maker gate cannot certify; |Delta_AS| reduction pass=False. Shadow fills are pregame quotes and are not used for EDGE.

## 7. Frozen Evaluation, Blind Recompute & Verification
- frozen_evaluator exit=0; status=ok; preds_rows=796.
- blind_recompute exit=0; result=PROMOTE_OK.
- Frozen metrics: n=796, hit_rate=0.3279, brier_model=0.19608, brier_market=0.17520, log_loss=0.58114, roi_post_fee_dollar_staked=+4.33%, roi_one_contract_post_fee=-6.47% (one-contract ROI matches Section 4 primary arm ROI).
- Evidence verifier exit=0; result=PASS.

## 8. Limitations
- Live NBA forward files record top-of-book asks on both sides; spread is derived from YES+NO asks. Some events lack both-side quotes at the earliest 3Q snapshot; the live panel covers 15 ET dates, meeting the 15+ date minimum but with smaller event count than full F3 coverage.
- NBA 1H box model trains on one season (2025-26) and scores a Dec-2026 F3 window; NBA has no F1/F2 first-half history locally, so the formal F1/F2 score gate uses NCAAB only.
- The historical NCAAB panel lacks 1H eFG%/FTA splits before 2026-27; regime mechanism uses pregame foul/3PA priors and h1_shock, while the NBA F3 model adds measured 1H box splits.
- No opening-line panel is available locally; B1 is the real-vig closing total baseline. All reported F3 ROI uses real Kalshi asks and exact ceil fees; zero synthetic translated_main_fair rows.

## 9. Artifacts
- Script: `research/freebuff_runs/fbq470_strat_live_halftime_total_variance_hedge_frontier.py`
- JSON: `research/freebuff_runs/fbq470_strat_live_halftime_total_variance_hedge_frontier.json`
- Report: `research/freebuff_runs/fbq470_strat_live_halftime_total_variance_hedge_frontier.md`
- MASTER_FINDINGS 5-line verified append only if frozen+blind and verifier pass.
