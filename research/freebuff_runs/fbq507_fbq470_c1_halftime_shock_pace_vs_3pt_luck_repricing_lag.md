# FBQ-507: Halftime 1H Shock Decomposition (Structural Pace/FTr vs 1H 3P% Luck) & Live Repricing Lag

- **Verdict:** `DEPLOYABLE FIX` | EDGE=False | DEPLOYABLE_FIX=True | F3 coverage gate=True
- **Gates:** hist F1=True F2=True matched=True (4/4 matched cells); F3 taker pass=False (arms=[]); F3 shadow maker pass=False; tail-bust pass=True; |Delta_AS| pass=False (0 cells)
- **Multiplicity:** tests=282 formal=226 families=16; BH q<=0.05=121; Holm q<=0.05=118
- **F3 coverage:** quote_time_log rows=2,942,652, unique legs=65,197, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled ET dates=22; full 15+ date / 23k+ leg gate=True.
- **Guardrails:** fs_parlay_legs NCAAB price_source={'book_game_contract': 68286}; translated_main_fair NCAAB rows=0; maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows=1,758, mapped=1,729, dates=10); read-only inputs; no live wiring/API/secrets/bets/git push.

## 1. Data & Fixed Split
- NCAAB historical dataset: 19,140 games with real-vig closing lines {'2023-24': 5443, '2024-25': 5761, '2025-26': 5703, '2026-27': 2233}; first-half scores merged for all rows.
- NCAAB has no 1H box score, so its decomposition uses a training-fold prior-structural expectation `nc_struct_shock = E_train[h1_total|pregame priors] - 0.5*line` vs in-half residual `nc_luck_proxy = h1_total - E_train[h1_total|pregame priors]` (zero leakage).
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded; zero gid overlap in walk-forward folds.
- NBA 2025-26 PBP panel: 1,225 games with exact 1H box (FGM/FGA/3PM/3PA/FTM/FTA/TOV/OREB/PF/poss) and novel halftime micro-features (1H pts identity MAE=1.2269); shooting priors {'p3': 0.36405, 'p2': 0.58128, 'pft': 0.78064}.
- NBA 2025-26 decomposition = exact identity: `h1_shock = d_struct_shock + d_luck_shock` where `d_struct_shock = E[1H pts | observed 1H FGA/3PA/FTA, training shooting pct] - 0.5*line` and `d_luck_shock = 1H pts - E[1H pts | observed volumes]` (split 3P/2P/FT luck).
- F3 NCAAB totals mapped: 6,522 legs, 624 games, 17 ET dates, outcome agreement=0.998928; F3 NBA totals mapped: 3,013 tickers, 104 games, 16 ET dates.
- Live NBA real-ask TOTAL panel: earliest period-3 snapshot per event; 89 events, 15 ET dates, 2031 both-side lines (4062 legs), spread<=0.05 derived from both-side asks (mean=0.01533, median=0.01).

## 2. Historical Out-of-Sample F1/F2 (NCAAB totals vs B1 closing static Student-t)
| spec | fold | n_train | n_test | df | mu_sd | sigma_mean | Brier | logloss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1_CLOSING_STATIC | F1 | 5443 | 5761 | 7.47 | 0.000 | 14.458 | 0.162047 | 0.495230 |
| PRIOR_PRETIP | F1 | 5443 | 5761 | 7.50 | 0.000 | 14.350 | 0.162172 | 0.495749 |
| HALF_BASIC | F1 | 5443 | 5761 | 9.64 | 10.902 | 10.676 | 0.116456 | 0.366756 |
| HALF_REGIME_FULL_FBQ470 | F1 | 5443 | 5761 | 9.72 | 11.002 | 10.645 | 0.117139 | 0.369122 |
| DECOMP_FBQ507 | F1 | 5443 | 5761 | 9.58 | 11.049 | 10.619 | 0.116680 | 0.367732 |
| DECOMP_MICRO_FBQ507 | F1 | 5443 | 5761 | 9.56 | 11.044 | 10.619 | 0.116887 | 0.368400 |
| B1_CLOSING_STATIC | F2 | 11204 | 5703 | 7.46 | 0.000 | 14.317 | 0.169161 | 0.512954 |
| PRIOR_PRETIP | F2 | 11204 | 5703 | 7.59 | 0.000 | 14.459 | 0.169203 | 0.513145 |
| HALF_BASIC | F2 | 11204 | 5703 | 8.41 | 11.136 | 10.550 | 0.120201 | 0.375773 |
| HALF_REGIME_FULL_FBQ470 | F2 | 11204 | 5703 | 8.41 | 11.183 | 10.536 | 0.120262 | 0.375876 |
| DECOMP_FBQ507 | F2 | 11204 | 5703 | 8.32 | 11.371 | 10.514 | 0.120119 | 0.375460 |
| DECOMP_MICRO_FBQ507 | F2 | 11204 | 5703 | 8.33 | 11.331 | 10.517 | 0.120129 | 0.375446 |
- OOS score tests with BH q<=0.05: 34; primary spec `DECOMP_MICRO_FBQ507` beats B1 in matched F1&F2 cells=True.
- Head-to-head primary vs FBQ-470 aggregate `HALF_REGIME_FULL`: tests=8, BH q<=0.05 wins=0. The 1H decomposition adds only small score gain over the aggregate 1H shock because most of the B1 edge comes from using halftime information at all.

## 3. Mechanism: Structural vs Shooting-Luck Persistence Slopes
| sport | variable | bucket | n | slope | mean_shock | mean_y_tot |
| --- | --- | --- | --- | --- | --- | --- |
| NCAAB | h1_shock | all | 5703 | 1.1277 | -4.401 | 0.589 |
| NCAAB | nc_struct_shock | all | 5703 | 0.1604 | -5.165 | 0.589 |
| NCAAB | nc_luck_proxy | all | 5703 | 1.0324 | 0.764 | 0.589 |
| NBA | h1_shock | all | 1225 | 0.9981 | 0.930 | 0.478 |
| NBA | d_struct_shock | all | 1225 | 0.6930 | -0.297 | 0.478 |
| NBA | d_luck_shock | all | 1225 | 0.8357 | 0.000 | 0.478 |
| NBA | d_luck_3p | all | 1225 | 0.8276 | -0.000 | 0.478 |
| NBA | d_luck_2p | all | 1225 | 0.8724 | 0.000 | 0.478 |
| NBA | d_luck_ft | all | 1225 | 0.9710 | -0.000 | 0.478 |
| NBA | d_pace_shock | all | 1209 | 0.7233 | -11.730 | 0.291 |
| NBA | d_ftr_shock | all | 1209 | 0.3660 | -1.246 | 0.291 |

| sport | variable | bucket | n | slope | mean_shock | mean_y_tot |
| --- | --- | --- | --- | --- | --- | --- |
| NBA | d_struct_shock | low | 404 | 0.4284 | -8.417 | -4.849 |
| NBA | d_struct_shock | mid | 417 | 0.8463 | -0.427 | -1.140 |
| NBA | d_struct_shock | high | 404 | 0.4250 | 7.957 | 7.475 |
| NBA | d_luck_shock | low | 404 | 0.9557 | -12.414 | -10.111 |
| NBA | d_luck_shock | mid | 417 | 1.3414 | 0.032 | 0.934 |
| NBA | d_luck_shock | high | 404 | 0.5794 | 12.381 | 10.597 |
| NBA | d_luck_3p | low | 403 | 0.8643 | -9.255 | -7.299 |
| NBA | d_luck_3p | mid | 421 | 1.4633 | 0.240 | 0.821 |
| NBA | d_luck_3p | high | 401 | 0.5576 | 9.049 | 7.934 |
| NCAAB | nc_struct_shock | low | 2623 | 0.1026 | -7.671 | 0.274 |
| NCAAB | nc_struct_shock | mid | 1853 | 0.1971 | -4.235 | 0.643 |
| NCAAB | nc_struct_shock | high | 1227 | 0.5398 | -1.211 | 1.181 |
| NCAAB | nc_luck_proxy | low | 1809 | 0.9107 | -10.892 | -11.243 |
| NCAAB | nc_luck_proxy | mid | 1838 | 1.0300 | -0.036 | -0.683 |
| NCAAB | nc_luck_proxy | high | 2056 | 1.0914 | 11.735 | 12.136 |
- NBA `corr(d_struct_shock, d_luck_shock)`=-0.2232. Measured final-total persistence slopes: aggregate h1_shock=0.998, structural volume shock=0.693, shooting-luck residual=0.836 (3P luck=0.828). The hypothesis that 1H 3P%/FG% luck mean-reverts while structural pace/FTr persists is NOT supported: the structural volume shock reverts more (slope < luck) and 1H 3P% luck mostly persists. Live taker ROI stays negative because both components persist and the live ask already prices the shock; next testable mechanism: cross-game team 3P% cold/hot regression with player-level 3P% priors or in-game 2H early-clock pace response.

## 4. NBA Supplementary Chronological Within-2025-26 OOS (not the F1/F2 gate)
| spec | fold | n_train | n_test | df | Brier | logloss |
| --- | --- | --- | --- | --- | --- | --- |
| B1_STATIC | N1 | 650 | 308 | 7.61 | 0.173869 | 0.524153 |
| B1_NAIVE | N1 | 650 | 308 | 7.57 | 0.129941 | 0.402307 |
| HALF_BASIC | N1 | 650 | 308 | 13.01 | 0.129573 | 0.401058 |
| HALF_BOX_FBQ470 | N1 | 650 | 308 | 12.32 | 0.130732 | 0.404319 |
| HALF_DECOMP | N1 | 650 | 308 | 12.49 | 0.130165 | 0.402524 |
| HALF_DECOMP_MICRO | N1 | 650 | 308 | 12.46 | 0.130760 | 0.404306 |
| B1_STATIC | N2 | 958 | 267 | 7.57 | 0.179491 | 0.538667 |
| B1_NAIVE | N2 | 958 | 267 | 7.53 | 0.130221 | 0.402672 |
| HALF_BASIC | N2 | 958 | 267 | 14.68 | 0.133708 | 0.412094 |
| HALF_BOX_FBQ470 | N2 | 958 | 267 | 14.46 | 0.133666 | 0.411633 |
| HALF_DECOMP | N2 | 958 | 267 | 14.37 | 0.133288 | 0.410278 |
| HALF_DECOMP_MICRO | N2 | 958 | 267 | 13.58 | 0.133616 | 0.411226 |
- Folds: [{'name': 'N1', 'train_dates': ['2025-10-21', '2026-01-21'], 'test_dates': ['2026-01-22', '2026-03-09']}, {'name': 'N2', 'train_dates': ['2025-10-21', '2026-03-09'], 'test_dates': ['2026-03-10', '2026-04-12']}]. Only 2025-26 has 1H PBP box, so this is supplementary and cannot certify F1/F2; the formal F1/F2 gate is NCAAB section 2.

## 5. F3 Real-Ask Scoring & Live Halftime Re-Entry (NBA totals)
F3 NBA pregame Kalshi totals (real asks):
| spec | n_tickers | Brier | logloss | pred_hit | actual_hit |
| --- | --- | --- | --- | --- | --- |
| B1_STATIC | 3013 | 0.158561 | 0.482905 | 0.5054 | 0.5211 |
| B1_NAIVE | 3013 | 0.116708 | 0.362623 | 0.5120 | 0.5211 |
| PRIOR_PRETIP | 3013 | 0.159425 | 0.486194 | 0.5053 | 0.5211 |
| HALF_BASIC | 3013 | 0.116380 | 0.361804 | 0.5025 | 0.5211 |
| HALF_BOX_FBQ470 | 3013 | 0.116383 | 0.361408 | 0.5019 | 0.5211 |
| HALF_DECOMP | 3013 | 0.115823 | 0.359677 | 0.5108 | 0.5211 |
| HALF_DECOMP_MICRO | 3013 | 0.116002 | 0.360232 | 0.5121 | 0.5211 |
- Market mid Brier=0.157299; market mid logloss=0.479460.

F3 NCAAB totals retrospective score (pre-tip real Kalshi asks; h1-informed, not a pregame trade):
| spec | n_legs | Brier | logloss | df |
| --- | --- | --- | --- | --- |
| B1_CLOSING_STATIC | 6522 | 0.127186 | 0.412775 | 7.56 |
| PRIOR_PRETIP | 6522 | 0.127344 | 0.413684 | 7.62 |
| HALF_BASIC | 6522 | 0.092291 | 0.300742 | 9.12 |
| HALF_REGIME_FULL_FBQ470 | 6522 | 0.092458 | 0.300769 | 9.14 |
| DECOMP_FBQ507 | 6522 | 0.092259 | 0.300435 | 9.09 |
| DECOMP_MICRO_FBQ507 | 6522 | 0.092332 | 0.300611 | 9.09 |

Live NBA halftime real-ask taker arms (primary `HALF_DECOMP_MICRO`, exact ceil 0.07 fee, spread<=0.05):
| model | arm | n | games | dates | avg_px | hit | avg_edge | ROI | CI gid | q_gid | CI date | q_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HALF_BASIC | all_tau03 | 877 | 80 | 15 | 0.338 | 0.336 | 0.100 | -4.98% | [-24.59%, +18.10%] | 0.7203 | [-31.28%, +17.24%] | 0.7474 |
| HALF_BASIC | alt_tau03 | 821 | 80 | 15 | 0.326 | 0.330 | 0.099 | -3.54% | [-24.39%, +18.38%] | 0.7921 | [-29.49%, +18.85%] | 0.8064 |
| HALF_BASIC | alt_tau05 | 603 | 69 | 15 | 0.317 | 0.318 | 0.120 | -4.56% | [-29.81%, +22.95%] | 0.7921 | [-31.52%, +17.39%] | 0.7921 |
| HALF_BASIC | alt_yes_tau03 | 314 | 31 | 13 | 0.293 | 0.312 | 0.096 | +0.98% | [-40.78%, +43.79%] | 0.9935 | [-36.02%, +29.74%] | 0.9601 |
| HALF_BOX_FBQ470 | all_tau03 | 852 | 76 | 15 | 0.346 | 0.337 | 0.099 | -7.00% | [-29.64%, +17.10%] | 0.7063 | [-30.99%, +13.91%] | 0.7063 |
| HALF_BOX_FBQ470 | alt_tau03 | 796 | 76 | 15 | 0.335 | 0.328 | 0.099 | -6.47% | [-27.60%, +16.62%] | 0.7063 | [-31.42%, +14.17%] | 0.7063 |
| HALF_BOX_FBQ470 | alt_tau05 | 600 | 65 | 15 | 0.320 | 0.312 | 0.118 | -7.18% | [-33.49%, +20.96%] | 0.7063 | [-36.24%, +18.25%] | 0.7063 |
| HALF_BOX_FBQ470 | alt_yes_tau03 | 300 | 30 | 12 | 0.312 | 0.317 | 0.095 | -3.48% | [-42.66%, +35.27%] | 0.8504 | [-42.04%, +28.61%] | 0.8660 |
| HALF_DECOMP | all_tau03 | 815 | 78 | 15 | 0.340 | 0.320 | 0.100 | -10.03% | [-31.99%, +12.43%] | 0.6900 | [-37.28%, +12.97%] | 0.6900 |
| HALF_DECOMP | alt_tau03 | 763 | 78 | 15 | 0.328 | 0.312 | 0.099 | -9.41% | [-30.86%, +14.40%] | 0.6900 | [-35.94%, +13.81%] | 0.6924 |
| HALF_DECOMP | alt_tau05 | 568 | 66 | 15 | 0.317 | 0.306 | 0.120 | -7.94% | [-35.46%, +22.08%] | 0.7063 | [-38.46%, +17.36%] | 0.7063 |
| HALF_DECOMP | alt_yes_tau03 | 347 | 36 | 13 | 0.315 | 0.308 | 0.097 | -6.80% | [-43.52%, +28.60%] | 0.7474 | [-41.23%, +20.70%] | 0.7063 |
| HALF_DECOMP_MICRO | all_tau03 | 867 | 77 | 15 | 0.351 | 0.323 | 0.099 | -12.05% | [-32.21%, +8.89%] | 0.6054 | [-34.06%, +6.30%] | 0.6054 |
| HALF_DECOMP_MICRO | alt_tau03 | 811 | 77 | 15 | 0.340 | 0.317 | 0.098 | -11.01% | [-32.13%, +10.46%] | 0.6468 | [-32.26%, +7.37%] | 0.6054 |
| HALF_DECOMP_MICRO | alt_tau05 | 621 | 65 | 15 | 0.325 | 0.280 | 0.116 | -18.01% | [-42.59%, +7.73%] | 0.6054 | [-43.93%, +3.02%] | 0.6054 |
| HALF_DECOMP_MICRO | alt_yes_tau03 | 382 | 36 | 12 | 0.321 | 0.319 | 0.097 | -5.20% | [-38.80%, +28.69%] | 0.8064 | [-36.56%, +20.13%] | 0.7651 |
- Unconditional live cheapest-side baseline: n=2031, ROI=-9.76%, hit=0.190. Primary arm 1c extra slippage ROI=-13.44%.

## 6. Maker Fill-Conditional Simulation (shadow_sim.parquet; diagnostic only)
| selection | policy | n | n_fill | games | dates | fill_rate | y_all | y_fill | adverse_vs_all | roi_fill | CI | p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all | bid | 1729 | 197 | 265 | 10 | 0.114 | 0.510 | 0.472 | -0.037 | -1.05% | [-19.52%, +16.62%] | 1.0000 |
| all | bid1c | 1729 | 369 | 265 | 10 | 0.213 | 0.510 | 0.458 | -0.052 | -3.33% | [-14.52%, +8.51%] | 1.0000 |
| alt | bid | 1605 | 161 | 262 | 10 | 0.100 | 0.510 | 0.497 | -0.013 | +6.27% | [-10.74%, +23.05%] | 0.4688 |
| alt | bid1c | 1605 | 328 | 262 | 10 | 0.204 | 0.510 | 0.473 | -0.038 | +0.91% | [-9.92%, +12.08%] | 0.8476 |
| alt_pos_ev | bid | 104 | 3 | 68 | 10 | 0.029 | 0.654 | 1.000 | 0.346 | +31.58% | [+11.11%, +47.06%] | 0.0010 |
| alt_pos_ev | bid1c | 104 | 9 | 68 | 10 | 0.087 | 0.654 | 0.889 | 0.235 | +17.99% | [+7.81%, +29.54%] | 0.0080 |
- Shadow ET dates=10 (<15 gate), so maker cells are diagnostic only; `E[y | ask_crosses_bid_pretip]` adverse selection is priced from the strict min ask <= L crossing rule. Note: maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask <= L crossing; B=2000 gid/date bootstrap; maker fee 0.0175 ceil..

## 7. Verification, Frozen/Blind Recompute & Artifacts
- frozen_evaluator exit=0; status=ok; blind_recompute exit=0; result=PROMOTE_OK.
- verify_study_evidence exit=0 result=PASS.
- Artifacts: script `research/freebuff_runs/fbq507_fbq470_c1_halftime_shock_pace_vs_3pt_luck_repricing_lag.py`, JSON `research/freebuff_runs/fbq507_fbq470_c1_halftime_shock_pace_vs_3pt_luck_repricing_lag.json`, MD `research/freebuff_runs/fbq507_fbq470_c1_halftime_shock_pace_vs_3pt_luck_repricing_lag.md`.
- Temp prediction dumps deleted after frozen/blind; only compact JSON/MD/script remain.
