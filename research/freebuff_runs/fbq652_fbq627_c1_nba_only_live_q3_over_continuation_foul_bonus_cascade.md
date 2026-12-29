# FBQ-652 (FBQ-627 Child #1): NBA-Native Historical PBP (2023-26) + F3 Live Q3 Over-Continuation & Early-Bonus Foul-Cascade Decomposition

**Verdict: NO EDGE**

## 0. Bottom line

- The NBA-only hypothesis was tested on a full 3-season NBA-native Q1 early-continuation panel (3,677 games, 2023-24..2025-26) and the Dec-2026 live Q3 real-ask F3 panel (91 events, 16 ET slate dates).
- Historical data constraint: full 1H PBP for 2023-24 and 2024-25 is unavailable locally (offloaded). F1/F2 therefore use the NBA-native Q1 scoring + team-foul + bonus-attainment proxy; direct 1H PBP decomposition (including early-bonus timing and 3PT-luck residual) is tested chronologically within 2025-26 (N1/N2, supplementary) and trained on full 2025-26 for F3, as in FBQ-627.
- Primary historical model `Q1_FOUL` at `thr8`: F1 pass=False (4/8), F2 pass=False (4/8) vs BOTH B1_MARKET_CLOSE and B1_LIVE_MARKET. `hist_both_folds_pass=False`.
- F3 live real-ask panel: score pass vs BOTH Kalshi mid and B1_LIVE_MARKET=False; taker ROI (main-line OVER 0.50-0.65 and alt-OVER 0.80-0.92 plus foul-cascade regime arms) pass=True; passing arms=5.
- Maker simulation ran via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` and is diagnostic only (10 ET dates <15, no KXNBATOTAL); no maker ROI claim is made.

## 1. Coverage and CoS-064 guardrails

- quote_time_log: rows=3,007,664, unique_legs=66,357, unique_games=1,094, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00). results.jsonl rows=30,802, settled dates=23. Full F3 coverage gate=True.
- `translated_main_fair` rows total=631421; rows used=0. Real-vig `consensus_main` / `book_contract` and real Kalshi asks only; spread<=0.05; exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; DNP excluded.
- ET slate_date joins everywhere (UTC -> America/New_York); Nov 28-29 excluded; zero gid overlap between train/test folds asserted.
- Shadow cache audit: rows=9989, dates=10, has KXNBATOTAL=False.

## 2. NBA historical Q1 early-continuation panel (2023-26)

- Panel: rows=3,677 ({'2023-24': 1228, '2024-25': 1224, '2025-26': 1225}); Q1 points+fouls coverage=3606/3677 games.
- F1: train=1228 (['2023-24']) -> test=1224 (2024-25); B1_LIVE a=0.2141, b=1.0818, sigma=13.6827; B1_CLOSE sigma=15.7366.
- F2: train=2452 (['2023-24', '2024-25']) -> test=1225 (2025-26); B1_LIVE a=0.3325, b=1.0007, sigma=13.9518; B1_CLOSE sigma=15.6943.

Primary model `Q1_FOUL` conditional cells (delta<0 = better; CI clustered; BH q across all formal cells):

| fold | cell | baseline | n | base_brier | model_brier | delta | CI_gid | q_BH |
|---|---|---|---|---|---|---|---|---|
| F1 | thr8 | B1_MARKET_CLOSE | 202 | 0.304677 | 0.252138 | -0.052539 | [-0.083242, -0.021025] | 0.003912 |
| F1 | thr8 | B1_LIVE_MARKET | 202 | 0.25 | 0.252138 | 0.002138 | [-0.013466, 0.017513] | 0.877662 |
| F1 | thr12 | B1_MARKET_CLOSE | 95 | 0.315161 | 0.254577 | -0.060585 | [-0.110664, -0.012894] | 0.034122 |
| F1 | thr12 | B1_LIVE_MARKET | 95 | 0.25 | 0.254577 | 0.004577 | [-0.023726, 0.033955] | 0.84005 |
| F1 | thr15 | B1_MARKET_CLOSE | 50 | 0.356271 | 0.265913 | -0.090358 | [-0.158738, -0.021816] | 0.019513 |
| F1 | thr15 | B1_LIVE_MARKET | 50 | 0.25 | 0.265913 | 0.015913 | [-0.027066, 0.062591] | 0.636575 |
| F1 | ALL | B1_MARKET_CLOSE | 1224 | 0.275657 | 0.251597 | -0.02406 | [-0.032755, -0.016214] | 0.003912 |
| F1 | ALL | B1_LIVE_MARKET | 1224 | 0.25 | 0.251597 | 0.001597 | [-0.002062, 0.0051] | 0.57125 |
| F1 | foul_hi | B1_MARKET_CLOSE | 590 | 0.268392 | 0.248041 | -0.020351 | [-0.031136, -0.008897] | 0.003912 |
| F1 | foul_hi | B1_LIVE_MARKET | 590 | 0.25 | 0.248041 | -0.001959 | [-0.007123, 0.003354] | 0.603845 |
| F1 | bonus_hi | B1_MARKET_CLOSE | 670 | 0.269993 | 0.249684 | -0.02031 | [-0.031649, -0.008968] | 0.010327 |
| F1 | bonus_hi | B1_LIVE_MARKET | 670 | 0.25 | 0.249684 | -0.000316 | [-0.004553, 0.003692] | 0.925906 |
| F2 | thr8 | B1_MARKET_CLOSE | 234 | 0.349278 | 0.260372 | -0.088906 | [-0.123766, -0.054421] | 0.003912 |
| F2 | thr8 | B1_LIVE_MARKET | 234 | 0.25 | 0.260372 | 0.010372 | [0.001105, 0.019605] | 0.065677 |
| F2 | thr12 | B1_MARKET_CLOSE | 105 | 0.41173 | 0.260837 | -0.150893 | [-0.205977, -0.097757] | 0.003912 |
| F2 | thr12 | B1_LIVE_MARKET | 105 | 0.25 | 0.260837 | 0.010837 | [-0.005949, 0.028061] | 0.364417 |
| F2 | thr15 | B1_MARKET_CLOSE | 59 | 0.410191 | 0.262696 | -0.147495 | [-0.231205, -0.066134] | 0.003912 |
| F2 | thr15 | B1_LIVE_MARKET | 59 | 0.25 | 0.262696 | 0.012696 | [-0.011247, 0.038292] | 0.50822 |
| F2 | ALL | B1_MARKET_CLOSE | 1225 | 0.28768 | 0.251935 | -0.035744 | [-0.045457, -0.025876] | 0.003912 |
| F2 | ALL | B1_LIVE_MARKET | 1225 | 0.25 | 0.251935 | 0.001935 | [-0.000428, 0.004442] | 0.239378 |
| F2 | foul_hi | B1_MARKET_CLOSE | 636 | 0.285806 | 0.252604 | -0.033202 | [-0.046448, -0.019926] | 0.003912 |
| F2 | foul_hi | B1_LIVE_MARKET | 636 | 0.25 | 0.252604 | 0.002604 | [-0.00116, 0.006394] | 0.339288 |
| F2 | bonus_hi | B1_MARKET_CLOSE | 828 | 0.284603 | 0.252044 | -0.032559 | [-0.044752, -0.02051] | 0.003912 |
| F2 | bonus_hi | B1_LIVE_MARKET | 828 | 0.25 | 0.252044 | 0.002044 | [-0.001009, 0.005088] | 0.3533 |

All-model F1/F2 conditional pass summary (beats BOTH baselines on brier/logloss both clusters, delta<0 & CI upper<0 & BH q<=0.05):

| fold | spec | cell | pass_all | n_pass | n_total |
|---|---|---|---|---|---|
| F1 | Q1_BASIC | ALL | False | 4 | 8 |
| F1 | Q1_BASIC | thr8 | False | 4 | 8 |
| F1 | Q1_BASIC | thr12 | False | 4 | 8 |
| F1 | Q1_BASIC | thr15 | False | 4 | 8 |
| F1 | Q1_BASIC | foul_hi | False | 4 | 8 |
| F1 | Q1_BASIC | foul_lo | False | 4 | 8 |
| F1 | Q1_BASIC | foulshock_hi | False | 4 | 8 |
| F1 | Q1_BASIC | bonus_hi | False | 4 | 8 |
| F1 | Q1_BASIC | reb_hi | False | 4 | 8 |
| F1 | Q1_FOUL | ALL | False | 4 | 8 |
| F1 | Q1_FOUL | thr8 | False | 4 | 8 |
| F1 | Q1_FOUL | thr12 | False | 3 | 8 |
| F1 | Q1_FOUL | thr15 | False | 4 | 8 |
| F1 | Q1_FOUL | foul_hi | False | 4 | 8 |
| F1 | Q1_FOUL | foul_lo | False | 4 | 8 |
| F1 | Q1_FOUL | foulshock_hi | False | 4 | 8 |
| F1 | Q1_FOUL | bonus_hi | False | 4 | 8 |
| F1 | Q1_FOUL | reb_hi | False | 4 | 8 |
| F1 | Q1_PRE | ALL | False | 4 | 8 |
| F1 | Q1_PRE | thr8 | False | 3 | 8 |
| F1 | Q1_PRE | thr12 | False | 1 | 8 |
| F1 | Q1_PRE | thr15 | False | 3 | 8 |
| F1 | Q1_PRE | foul_hi | False | 4 | 8 |
| F1 | Q1_PRE | foul_lo | False | 4 | 8 |
| F1 | Q1_PRE | foulshock_hi | False | 3 | 8 |
| F1 | Q1_PRE | bonus_hi | False | 4 | 8 |
| F1 | Q1_PRE | reb_hi | False | 4 | 8 |
| F1 | Q1_CRE | ALL | False | 4 | 8 |
| F1 | Q1_CRE | thr8 | False | 3 | 8 |
| F1 | Q1_CRE | thr12 | False | 1 | 8 |
| F1 | Q1_CRE | thr15 | False | 4 | 8 |
| F1 | Q1_CRE | foul_hi | False | 4 | 8 |
| F1 | Q1_CRE | foul_lo | False | 4 | 8 |
| F1 | Q1_CRE | foulshock_hi | False | 4 | 8 |
| F1 | Q1_CRE | bonus_hi | False | 4 | 8 |
| F1 | Q1_CRE | reb_hi | False | 4 | 8 |
| F2 | Q1_BASIC | ALL | False | 4 | 8 |
| F2 | Q1_BASIC | thr8 | False | 4 | 8 |
| F2 | Q1_BASIC | thr12 | False | 4 | 8 |
| F2 | Q1_BASIC | thr15 | False | 4 | 8 |
| F2 | Q1_BASIC | foul_hi | False | 4 | 8 |
| F2 | Q1_BASIC | foul_lo | False | 4 | 8 |
| F2 | Q1_BASIC | foulshock_hi | False | 4 | 8 |
| F2 | Q1_BASIC | bonus_hi | False | 4 | 8 |
| F2 | Q1_BASIC | reb_hi | False | 4 | 8 |
| F2 | Q1_FOUL | ALL | False | 4 | 8 |
| F2 | Q1_FOUL | thr8 | False | 4 | 8 |
| F2 | Q1_FOUL | thr12 | False | 4 | 8 |
| F2 | Q1_FOUL | thr15 | False | 4 | 8 |
| F2 | Q1_FOUL | foul_hi | False | 4 | 8 |
| F2 | Q1_FOUL | foul_lo | False | 4 | 8 |
| F2 | Q1_FOUL | foulshock_hi | False | 4 | 8 |
| F2 | Q1_FOUL | bonus_hi | False | 4 | 8 |
| F2 | Q1_FOUL | reb_hi | False | 4 | 8 |
| F2 | Q1_PRE | ALL | False | 4 | 8 |
| F2 | Q1_PRE | thr8 | False | 4 | 8 |
| F2 | Q1_PRE | thr12 | False | 4 | 8 |
| F2 | Q1_PRE | thr15 | False | 4 | 8 |
| F2 | Q1_PRE | foul_hi | False | 4 | 8 |
| F2 | Q1_PRE | foul_lo | False | 4 | 8 |
| F2 | Q1_PRE | foulshock_hi | False | 4 | 8 |
| F2 | Q1_PRE | bonus_hi | False | 4 | 8 |
| F2 | Q1_PRE | reb_hi | False | 4 | 8 |
| F2 | Q1_CRE | ALL | False | 4 | 8 |
| F2 | Q1_CRE | thr8 | False | 4 | 8 |
| F2 | Q1_CRE | thr12 | False | 4 | 8 |
| F2 | Q1_CRE | thr15 | False | 4 | 8 |
| F2 | Q1_CRE | foul_hi | False | 4 | 8 |
| F2 | Q1_CRE | foul_lo | False | 4 | 8 |
| F2 | Q1_CRE | foulshock_hi | False | 4 | 8 |
| F2 | Q1_CRE | bonus_hi | False | 4 | 8 |
| F2 | Q1_CRE | reb_hi | False | 4 | 8 |

Mechanism (Q1 shock -> live over rate):

| fold | thr | n | over_rate | CI_gid | mean_y_minus_live | bonus_rate | fouls_rel_hi |
|---|---|---|---|---|---|---|---|
| F1 | 8 | 202 | 0.4455 | [0.3713, 0.5099] | -1.919 | 0.5842 | 0.5396 |
| F1 | 12 | 95 | 0.4211 | [0.3263, 0.5263] | -2.627 | 0.5684 | 0.5263 |
| F1 | 15 | 50 | 0.46 | [0.32, 0.6] | -1.411 | 0.58 | 0.6 |
| F2 | 8 | 234 | 0.5299 | [0.4701, 0.5897] | 1.234 | 0.7222 | 0.6068 |
| F2 | 12 | 105 | 0.581 | [0.4857, 0.6762] | 2.28 | 0.7714 | 0.6952 |
| F2 | 15 | 59 | 0.5424 | [0.4068, 0.678] | -1.55 | 0.8305 | 0.7288 |

## 3. Direct 1H PBP decomposition (2025-26 supplementary + F3 training)

- 2025-26 1H PBP train rows=1,225; chronological within-season folds N1/N2 are supplementary (not the F1/F2 gate). Specs (feature counts)={'F652_BASIC': 2, 'F652_DECOMP': 16, 'F652_CASCADE': 51, 'F652_CRE': 116}.

Supplementary N1/N2 passing cells (beats BOTH baselines on brier/logloss both clusters, BH q<=0.05):

| fold | spec | cell | pass_all | n_pass | n_total |
|---|---|---|---|---|---|
| N1_within_2025_26 | F652_BASIC | ALL | False | 4 | 8 |
| N1_within_2025_26 | F652_BASIC | thr8 | False | 4 | 8 |
| N1_within_2025_26 | F652_BASIC | thr12 | False | 3 | 8 |
| N1_within_2025_26 | F652_BASIC | thr15 | False | 2 | 8 |
| N1_within_2025_26 | F652_DECOMP | ALL | False | 4 | 8 |
| N1_within_2025_26 | F652_DECOMP | thr12 | False | 1 | 8 |
| N1_within_2025_26 | F652_CASCADE | ALL | False | 4 | 8 |
| N1_within_2025_26 | F652_CRE | ALL | False | 4 | 8 |
| N2_within_2025_26 | F652_BASIC | ALL | False | 4 | 8 |
| N2_within_2025_26 | F652_BASIC | thr8 | False | 4 | 8 |
| N2_within_2025_26 | F652_BASIC | thr12 | False | 4 | 8 |
| N2_within_2025_26 | F652_BASIC | thr15 | False | 1 | 8 |
| N2_within_2025_26 | F652_DECOMP | ALL | False | 4 | 8 |
| N2_within_2025_26 | F652_DECOMP | thr8 | False | 4 | 8 |
| N2_within_2025_26 | F652_DECOMP | thr12 | False | 4 | 8 |
| N2_within_2025_26 | F652_CASCADE | ALL | False | 4 | 8 |
| N2_within_2025_26 | F652_CASCADE | thr8 | False | 4 | 8 |
| N2_within_2025_26 | F652_CASCADE | thr12 | False | 4 | 8 |
| N2_within_2025_26 | F652_CRE | ALL | False | 4 | 8 |
| N2_within_2025_26 | F652_CRE | thr8 | False | 4 | 8 |
| N2_within_2025_26 | F652_CRE | thr12 | False | 4 | 8 |

## 4. F3 Dec-2026 live Q3 real-ask panel

- Panel: events=91, ET dates=16, main rows=91, main band rows=67, alt band rows=268; dates=['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-07', '2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25'].
- B1_LIVE_MARKET (fit on 2025-26 1H train): a=-0.45028, b=0.9981, sigma=12.16061.

Main-line YES scoring (delta<0 = model better):

| cell | spec | n | dates | mid_brier | mid_ll | model_brier | model_ll | b1live_brier |
|---|---|---|---|---|---|---|---|---|
| ALL | F652_BASIC | 91 | 16 | 0.245324 | 0.682072 | 0.272417 | 0.739643 | 0.269536 |
| ALL | F652_CASCADE | 91 | 16 | 0.245324 | 0.682072 | 0.262311 | 0.71795 | 0.269536 |
| ALL | F652_CRE | 91 | 16 | 0.245324 | 0.682072 | 0.279976 | 0.757643 | 0.269536 |
| thr12 | F652_BASIC | 12 | 6 | 0.24184 | 0.6769 | 0.303609 | 0.810168 | 0.306783 |
| thr12 | F652_CASCADE | 12 | 6 | 0.24184 | 0.6769 | 0.278862 | 0.756467 | 0.306783 |
| thr12 | F652_CRE | 12 | 6 | 0.24184 | 0.6769 | 0.300004 | 0.79889 | 0.306783 |
| thr15 | F652_BASIC | 6 | 4 | 0.239554 | 0.672414 | 0.315534 | 0.842547 | 0.3279 |
| thr15 | F652_CASCADE | 6 | 4 | 0.239554 | 0.672414 | 0.290635 | 0.785887 | 0.3279 |
| thr15 | F652_CRE | 6 | 4 | 0.239554 | 0.672414 | 0.29955 | 0.799366 | 0.3279 |

Alt-OVER 0.80-0.92 scoring:

| cell | spec | n | dates | avg_ask | actual_hit | mean_mid | model_p | mid_brier | model_brier |
|---|---|---|---|---|---|---|---|---|---|
| ALL | F652_BASIC | 268 | 15 | 0.8652 | 0.8172 | 0.8578 | 0.7808 | 0.147703 | 0.162481 |
| ALL | F652_CASCADE | 268 | 15 | 0.8652 | 0.8172 | 0.8578 | 0.8028 | 0.147703 | 0.153443 |
| ALL | F652_CRE | 268 | 15 | 0.8652 | 0.8172 | 0.8578 | 0.8105 | 0.147703 | 0.159635 |
| thr8 | F652_BASIC | 79 | 9 | 0.8659 | 0.9114 | 0.8589 | 0.7207 | 0.083144 | 0.125067 |
| thr8 | F652_CASCADE | 79 | 9 | 0.8659 | 0.9114 | 0.8589 | 0.7695 | 0.083144 | 0.103564 |
| thr8 | F652_CRE | 79 | 9 | 0.8659 | 0.9114 | 0.8589 | 0.7623 | 0.083144 | 0.117267 |
| thr12 | F652_BASIC | 41 | 6 | 0.8654 | 0.9512 | 0.8594 | 0.7065 | 0.05482 | 0.10791 |
| thr12 | F652_CASCADE | 41 | 6 | 0.8654 | 0.9512 | 0.8594 | 0.7762 | 0.05482 | 0.07974 |
| thr12 | F652_CRE | 41 | 6 | 0.8654 | 0.9512 | 0.8594 | 0.7844 | 0.05482 | 0.080436 |

Net-of-fee real-ask taker ROI arms (all formal arms):

| arm_type | model | band | thr | n | dates | avg_ask | hit | roi | ci_gid | ci_date |
|---|---|---|---|---|---|---|---|---|---|---|
| threshold | none | main_over_50_65 | 0 | 67 | 14 | 0.5224 | 0.5075 | -0.06439 | [-0.28594, 0.1583] | [-0.20768, 0.06721] |
| threshold | none | main_over_50_65 | 8 | 15 | 8 | 0.538 | 0.6667 | 0.19474 | [-0.28232, 0.58344] | [-0.11851, 0.62602] |
| threshold | none | main_over_50_65 | 12 | 7 | 4 | 0.5471 | 0.7143 | 0.25945 | [-0.27361, 0.80412] | [-0.13043, 0.79641] |
| threshold | none | alt_over_80_92 | 0 | 268 | 15 | 0.8652 | 0.8172 | -0.06852 | [-0.15713, 0.01373] | [-0.14651, -0.01049] |
| threshold | none | alt_over_80_92 | 8 | 79 | 9 | 0.8659 | 0.9114 | 0.03821 | [-0.09858, 0.1266] | [-0.07006, 0.13022] |
| threshold | none | alt_over_80_92 | 12 | 41 | 6 | 0.8654 | 0.9512 | 0.08363 | [-0.02053, 0.14226] | [0.00756, 0.14604] |
| model_edge | F652_CASCADE | main_over_50_65 | 0 | 26 | 11 | 0.5181 | 0.5 | -0.07076 | [-0.42734, 0.27932] | [-0.47918, 0.23895] |
| model_edge | F652_CASCADE | alt_over_80_92 | 0 | 9 | 5 | 0.8389 | 1.0 | 0.17187 | [0.15304, 0.20069] | [0.15425, 0.19332] |
| model_edge | F652_CRE | main_over_50_65 | 0 | 27 | 11 | 0.5215 | 0.5185 | -0.04241 | [-0.38187, 0.28991] | [-0.37888, 0.30324] |
| model_edge | F652_CRE | alt_over_80_92 | 0 | 31 | 9 | 0.8435 | 0.9032 | 0.05461 | [-0.10505, 0.16141] | [-0.14337, 0.16667] |
| model_edge | F652_CRE | alt_over_80_92 | 8 | 5 | 3 | 0.832 | 0.8 | -0.05437 | [-1.0, 0.21951] | [-1.0, 0.21951] |
| regime | struct_hi | main_over_50_65 | 0 | 30 | 11 | 0.531 | 0.6333 | 0.14943 | [-0.15715, 0.4467] | [-0.06337, 0.36596] |
| regime | struct_hi | main_over_50_65 | 8 | 12 | 8 | 0.5408 | 0.6667 | 0.18871 | [-0.27333, 0.65912] | [-0.17811, 0.5899] |
| regime | struct_lo | main_over_50_65 | 0 | 37 | 12 | 0.5154 | 0.4054 | -0.24281 | [-0.54362, 0.05687] | [-0.48187, -0.08692] |
| regime | luck3_lo | main_over_50_65 | 0 | 36 | 12 | 0.5244 | 0.5833 | 0.07143 | [-0.22842, 0.3734] | [-0.11597, 0.24195] |
| regime | luck3_hi | main_over_50_65 | 0 | 31 | 9 | 0.52 | 0.4194 | -0.22342 | [-0.52467, 0.0798] | [-0.45905, 0.0352] |
| regime | luck3_hi | main_over_50_65 | 8 | 11 | 6 | 0.5336 | 0.5455 | -0.01478 | [-0.52153, 0.50754] | [-0.56012, 0.53374] |
| regime | foulres_hi | main_over_50_65 | 0 | 34 | 12 | 0.5212 | 0.5 | -0.07609 | [-0.39461, 0.24197] | [-0.35136, 0.1998] |
| regime | foulres_hi | main_over_50_65 | 8 | 8 | 6 | 0.5337 | 0.625 | 0.12867 | [-0.54026, 0.64706] | [-0.28571, 0.57895] |
| regime | foulres_lo | main_over_50_65 | 0 | 33 | 11 | 0.5236 | 0.5152 | -0.0524 | [-0.38412, 0.2757] | [-0.31742, 0.17649] |
| regime | foulres_lo | main_over_50_65 | 8 | 7 | 5 | 0.5429 | 0.7143 | 0.26904 | [-0.5, 0.82292] | [-0.56989, 0.83823] |
| regime | ftrshock_hi | main_over_50_65 | 0 | 36 | 11 | 0.5228 | 0.4722 | -0.12999 | [-0.43705, 0.17053] | [-0.33506, 0.09055] |
| regime | ftrshock_hi | main_over_50_65 | 8 | 11 | 7 | 0.5391 | 0.6364 | 0.13821 | [-0.36611, 0.64474] | [-0.05277, 0.51844] |
| regime | paceres_hi | main_over_50_65 | 0 | 30 | 11 | 0.521 | 0.5667 | 0.04744 | [-0.26652, 0.36481] | [-0.18645, 0.25093] |
| regime | paceres_hi | main_over_50_65 | 8 | 6 | 5 | 0.55 | 0.6667 | 0.16959 | [-0.42529, 0.77515] | [-0.4152, 0.79212] |
| regime | bonus_early | main_over_50_65 | 0 | 35 | 11 | 0.5229 | 0.5714 | 0.05263 | [-0.26082, 0.35278] | [-0.15475, 0.26673] |
| regime | bonus_early | main_over_50_65 | 8 | 6 | 5 | 0.5467 | 0.6667 | 0.17647 | [-0.42196, 0.77004] | [-0.40653, 0.71821] |
| regime | bonus_no | main_over_50_65 | 0 | 32 | 12 | 0.5219 | 0.4375 | -0.19262 | [-0.48756, 0.14353] | [-0.53308, 0.04508] |
| regime | bonus_no | main_over_50_65 | 8 | 9 | 5 | 0.5322 | 0.6667 | 0.20724 | [-0.40594, 0.8075] | [-0.34354, 0.65441] |
| regime | struct_hi | alt_over_80_92 | 0 | 135 | 13 | 0.8663 | 0.8519 | -0.02986 | [-0.15725, 0.073] | [-0.13313, 0.06211] |
| regime | struct_hi | alt_over_80_92 | 8 | 60 | 9 | 0.865 | 0.9 | 0.02662 | [-0.13931, 0.1418] | [-0.11297, 0.13963] |
| regime | struct_lo | alt_over_80_92 | 0 | 133 | 13 | 0.8641 | 0.782 | -0.10783 | [-0.25213, 0.01461] | [-0.24453, 0.0032] |
| regime | struct_lo | alt_over_80_92 | 8 | 19 | 2 | 0.8689 | 0.9474 | 0.07463 | [-0.04077, 0.13708] | [0.06383, 0.13207] |
| regime | luck3_lo | alt_over_80_92 | 0 | 142 | 15 | 0.8644 | 0.8239 | -0.05986 | [-0.18885, 0.04897] | [-0.19539, 0.02871] |
| regime | luck3_lo | alt_over_80_92 | 8 | 23 | 6 | 0.8635 | 1.0 | 0.14257 | [0.13575, 0.14841] | [0.13813, 0.1488] |
| regime | luck3_hi | alt_over_80_92 | 0 | 126 | 10 | 0.8662 | 0.8095 | -0.07826 | [-0.21558, 0.0484] | [-0.22974, 0.06685] |
| regime | luck3_hi | alt_over_80_92 | 8 | 56 | 7 | 0.867 | 0.875 | -0.00447 | [-0.17797, 0.11866] | [-0.21392, 0.1182] |
| regime | foulres_hi | alt_over_80_92 | 0 | 148 | 14 | 0.8647 | 0.7703 | -0.12139 | [-0.26171, 0.00933] | [-0.25033, -0.02759] |
| regime | foulres_hi | alt_over_80_92 | 8 | 46 | 8 | 0.8661 | 0.8913 | 0.01561 | [-0.18989, 0.14208] | [-0.17536, 0.14058] |
| regime | foulres_lo | alt_over_80_92 | 0 | 120 | 10 | 0.8658 | 0.875 | -0.00342 | [-0.11148, 0.08001] | [-0.05413, 0.0648] |
| regime | foulres_lo | alt_over_80_92 | 8 | 33 | 5 | 0.8658 | 0.9394 | 0.0697 | [-0.04553, 0.14204] | [0.00861, 0.14679] |
| regime | ftrshock_hi | alt_over_80_92 | 0 | 158 | 12 | 0.8652 | 0.7911 | -0.09819 | [-0.23285, 0.01782] | [-0.19076, -0.01193] |
| regime | ftrshock_hi | alt_over_80_92 | 8 | 55 | 9 | 0.8669 | 0.8909 | 0.01407 | [-0.1694, 0.13932] | [-0.12018, 0.13961] |
| regime | paceres_hi | alt_over_80_92 | 0 | 148 | 13 | 0.8651 | 0.8784 | 0.00131 | [-0.10532, 0.09354] | [-0.09813, 0.09791] |
| regime | paceres_hi | alt_over_80_92 | 8 | 44 | 7 | 0.865 | 0.9773 | 0.11428 | [0.06195, 0.14456] | [0.07414, 0.14399] |
| regime | bonus_early | alt_over_80_92 | 0 | 143 | 12 | 0.8654 | 0.8951 | 0.02049 | [-0.06753, 0.09622] | [-0.06907, 0.08329] |
| regime | bonus_early | alt_over_80_92 | 8 | 39 | 8 | 0.8659 | 0.9487 | 0.08124 | [-0.00904, 0.14286] | [0.02089, 0.14177] |
| regime | bonus_no | alt_over_80_92 | 0 | 125 | 13 | 0.865 | 0.728 | -0.17031 | [-0.32943, -0.02235] | [-0.30177, -0.058] |
| regime | bonus_no | alt_over_80_92 | 8 | 40 | 5 | 0.866 | 0.875 | -0.0037 | [-0.26174, 0.14192] | [-0.24242, 0.14467] |
| regime | cascade_luck3lo | main_over_50_65 | 0 | 18 | 9 | 0.5322 | 0.6667 | 0.20724 | [-0.18948, 0.58107] | [0.03269, 0.45867] |
| regime | cascade_bonus | main_over_50_65 | 0 | 21 | 9 | 0.5243 | 0.619 | 0.13736 | [-0.21744, 0.4952] | [-0.16589, 0.43541] |
| regime | cascade_ftrhi | main_over_50_65 | 0 | 17 | 9 | 0.5235 | 0.5882 | 0.08225 | [-0.35345, 0.51029] | [-0.25926, 0.36721] |
| regime | cascade_luck3lo | alt_over_80_92 | 0 | 78 | 13 | 0.8667 | 0.859 | -0.02218 | [-0.17523, 0.10564] | [-0.14795, 0.08201] |
| regime | cascade_luck3lo | alt_over_80_92 | 8 | 23 | 6 | 0.8635 | 1.0 | 0.14257 | [0.13575, 0.1489] | [0.1378, 0.1488] |
| regime | cascade_bonus | alt_over_80_92 | 0 | 92 | 11 | 0.8659 | 0.8804 | 0.00347 | [-0.1251, 0.10158] | [-0.09985, 0.08628] |
| regime | cascade_bonus | alt_over_80_92 | 8 | 28 | 7 | 0.8675 | 0.9643 | 0.09756 | [0.0067, 0.14417] | [0.02079, 0.14266] |
| regime | cascade_ftrhi | alt_over_80_92 | 0 | 80 | 11 | 0.8642 | 0.8125 | -0.07275 | [-0.25692, 0.08848] | [-0.24437, 0.06823] |
| regime | cascade_ftrhi | alt_over_80_92 | 8 | 20 | 6 | 0.8645 | 1.0 | 0.14155 | [0.13365, 0.1488] | [0.13493, 0.14885] |

Net-of-fee real-ask taker ROI pass (both gid/date clustered CI>0, BH q<=0.05): True; passing arms=[{"arm": "REG_luck3_lo_alt_over_80_92_thr8", "n": 23, "n_dates": 6, "roi": 0.14257, "q_bh": 0.003912, "ci": [0.13575, 0.14841]}, {"arm": "REG_paceres_hi_alt_over_80_92_thr8", "n": 44, "n_dates": 7, "roi": 0.11428, "q_bh": 0.003912, "ci": [0.06195, 0.14456]}, {"arm": "REG_cascade_luck3lo_alt_over_80_92_thr8", "n": 23, "n_dates": 6, "roi": 0.14257, "q_bh": 0.003912, "ci": [0.13575, 0.1489]}, {"arm": "REG_cascade_bonus_alt_over_80_92_thr8", "n": 28, "n_dates": 7, "roi": 0.09756, "q_bh": 0.042814, "ci": [0.0067, 0.14417]}, {"arm": "REG_cascade_ftrhi_alt_over_80_92_thr8", "n": 20, "n_dates": 6, "roi": 0.14155, "q_bh": 0.003912, "ci": [0.13365, 0.1488]}].

Combo study (F3 alt-OVER same-date event pairs; independent product vs Gaussian copula rho_train=-0.01762, H29 RFQ cut=1.0854):

| joint_model | Brier | LogLoss |
|---|---|---|
| independent_product | 0.204668 | 0.598378 |
| gaussian_copula | 0.204815 | 0.598698 |
| kalshi_mid_product | 0.200953 | 0.591401 |
| independent_product_h29cut | 0.213042 | 0.617003 |

Combo pairs n=319 on 12 ET dates, joint hit rate=0.7179. No combo ROI/EDGE claim is made.

## 5. Maker fill-conditional simulation (diagnostic only)

| cell | policy | n | n_fill | dates | fill_rate | y_all | y_fill | adverse_vs_all |
|---|---|---|---|---|---|---|---|---|
| ALL | bid | 9989 | 1260 | 10 | 0.12614 | 0.50566 | 0.52698 | 0.02133 |
| ALL | bid1c | 9989 | 2508 | 10 | 0.25108 | 0.50566 | 0.51037 | 0.00471 |
| NBA_ALL | bid | 5536 | 677 | 9 | 0.12229 | 0.50036 | 0.53619 | 0.03583 |
| NBA_ALL | bid1c | 5536 | 1476 | 9 | 0.26662 | 0.50036 | 0.51558 | 0.01522 |
| NBA_TOTAL | None | 0 | None | None | None | None | None | None |
| NBA_TOTAL_YES_50_65 | None | 0 | None | None | None | None | None | None |
| NBA_TOTAL_YES_80_92 | None | 0 | None | None | None | None | None | None |

Shadow cache: 9989 rows, 10 ET dates, KXNBATOTAL present=False; gate-eligible 15+ dates=False. No maker ROI/EDGE claim is made.

## 6. Gates and verdict

- F1 pass=False (4/8); F2 pass=False (4/8).
- F3 score pass=False; F3 taker ROI pass=True; maker pass=False; AS reduction pass=False.
- **EDGE=False; DEPLOYABLE_FIX=False; VERDICT=NO EDGE.**
- Gate note: EDGE requires F1+F2 beat BOTH B1 baseline and live-market baseline AND positive F3 taker/maker ROI on 15+ ET dates (clustered CI>0, BH q<=0.05); DEPLOYABLE FIX requires F1+F2 beat both AND F3 Brier/log-loss or AS reduction (BH q<=0.05). F3 score is vs Kalshi mid AND B1_LIVE_MARKET. Maker sim is diagnostic only (shadow 10 ET dates <15; no KXNBATOTAL). Historical F1/F2 use the Q1 early-continuation proxy because 2023-25 1H PBP is unavailable; Kalshi historical NBA totals do not exist locally.

## 7. Verification and artifacts

- Formal cells: 1064; BH q<=0.05: 393; Holm q<=0.05: 0.
- frozen_evaluator: status=ok, variant=F3_LIVE_MAIN_OVER_0.50_0.65_NBA652_CASCADE, preds_rows=67, metrics={"n": 67, "hit_rate": 0.5074626865671642, "brier": 0.2677462226913662, "log_loss": 0.7306087537317177, "brier_model": 0.2677462226913662, "brier_market": 0.24834029850746267, "brier_skill_vs_market": -0.07814246942817626, "ece_10bin": 0.15126384278886415, "roi_pre_fee": -0.0285714285714286, "roi_post_fee": -0.06439185470555867, "roi_one_contract_post_fee": -0.06439185470555867, "p_value_roi_post_fee_le0": 0.7396301849075462}.
- blind_recompute: result=REPRO_OK_NO_EDGE, exit=0, promotion_edge=FAIL.
- Temp prediction dumps deleted after eval; no raw prediction CSV/parquet remains.
- Artifacts: `fbq652_fbq627_c1_nba_only_live_q3_over_continuation_foul_bonus_cascade.py`, `fbq652_fbq627_c1_nba_only_live_q3_over_continuation_foul_bonus_cascade.json`, `fbq652_fbq627_c1_nba_only_live_q3_over_continuation_foul_bonus_cascade.md`; shared inputs untouched.
