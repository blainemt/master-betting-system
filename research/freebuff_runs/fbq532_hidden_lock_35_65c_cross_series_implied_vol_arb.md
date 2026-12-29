# FBQ-532: Hidden Locks (35-65c): Cross-Series Implied-Volatility & ML-Spread-Total Consistency Scanner

**Date:** 2026-12-25 | **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | Research only; zero live wiring.

## 1. Data audits and coverage

- `data/odds_hist.db` (read-only URI mode=ro): tables=['events', 'prop_lines', 'ledger', 'runs']; prop_lines rows=689912; game-level priced markets found=[]; NCAAB rows=0. Audit note: odds_hist.db contains player-prop markets only; no game-level moneyline/spread/total cross-series prices and zero NCAAB rows. Used for audit only; historical F1/F2 game-level prices come from real-vig closing-line parquets/CSV instead.
- Real-vig audit (`research/freebuff_runs/fs_parlay_legs.parquet`): rows total=949971; price_source counts={'translated_main_fair': 631421, 'consensus_main': 147886, 'book_contract': 102378, 'book_game_contract': 68286}; NCAAB game rows book_game_contract=68286; NCAAB game rows translated_main_fair=0; NBA game-level rows any source=0. Zero translated_main_fair rows used in any claim.
- F3 full coverage gate: **True** (15+ ET dates=True, 23k+ legs=True); quote_time_log rows=2,951,200, unique_tickers=65,198, games=1,073, game ET dates=23, snapshot ET dates=21; results.jsonl rows=30,799, settled yes/no=30,434, results ET dates=22 (2026-12-02..2026-12-24); Nov 28-29 excluded rows=0.
- F3 game-level filtered pre-tip panel (side=yes, spread<=0.05, bid>0, ask<1, mtt<=1440): rows=562,595, unique_tickers=33,080, games=1,069, ET dates=21; entry games in (15,60]m closest to 30m=924; entry contracts with known outcome=28,809.
- F3 outcome mapping: NCAAB cbb games matched=680, overlap with results.jsonl=178,172, agreement=1.000000; score games matched={'NBA': 119, 'NHL': 132, 'NFL': 34}.

## 2. Methodology

- **F3 entry:** one pre-game snapshot per game in (15,60] minutes-to-tip, preferring snapshots with all three markets (ML+SPREAD+TOTAL simultaneous within <=60s) and closest to 30m. Real Kalshi yes/no bids/asks only; spread<=0.05; exact ceil taker fee 0.07*p*(1-p); side ask restricted to the 35-65c hidden-lock band for all new HL_* arms.
- **Hidden-lock cross-series implied-vol consistency:** per-team spread ladder probit fit P(team wins by over line)=Phi((mu_s-line)/sigma_s); total ladder probit fit P(total over line)=Phi((mu_t-line)/sigma_t); ML devig probability; ML-implied margin mu_ML = sigma_s*Phi^-1(p_ML); mean-consistency gap |mu_s - mu_ML|/sigma_s (mean_gap_sigma); variance-consistency gap |log(sigma_s/sigma_t)| (var_gap_sigma); ML/spread win-prob consistency model p_hl_model = mean(p_spread_win0, p_win_tvar); stochastic-dominance gap; riskless ML YES + spread NO combo cost with fees; implied variance-scale divergence log(sigma_spread_avg/sigma_total).
- **F3 arms (35-65c band):** HL_TAKER_ALL_GE1C (model edge>=1c net of exact fees; also GE2C/GE3C thresholds), HL_TAKER_ML/SPREAD/TOTAL (per-market), HL_TAKER_MEAN / HL_TAKER_VAR (mean- and variance-consistency models), HL_TAKER_AGREE (both models agree), SD_GAP_ML_35_65, VAR_DIVERGENCE_35_65 (+spread/total splits); legacy all-price arms ARB_ML_SPREAD_COMBO, SD_GAP_ML, VAR_DIVERGENCE, LEADLAG_STALE (strict <=10m plus labeled <=45m cadence sensitivity), MODEL_TRANSFER (historical CROSS_Q logistic model applied to F3).
- **Historical F1/F2:** real-vig closing prices: NCAAB `data/cbb/closing_lines.parquet` (2023-24..2025-26), NFL `data/raw/nfl_games.csv` (2023-24..2025-26), NHL fs_nhl_dataset close_p_ml (2023-24..2025-26; ML only because no real spread/total price). F1 = train 2023-24 -> test 2024-25; F2 = train 2023-24..2024-25 -> test 2025-26. Logistic models (L2 C=0.3) with specs CROSS, CROSS_Q, T2735U (creative causal PBP rolling features), FULL; evaluated on both all-price and 35_65 band test cells; benchmarked strictly against B1_market_close (closing fair probability).
- **Inference:** B=2000 game- and ET-date-clustered bootstrap CIs; BH and Holm multiplicity applied globally across all formal cells (tests=498). Maker fill simulation uses `research/freebuff_runs/maker_fill_simulator.py` against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (Guardrail 3), strict future min ask <= L at bid and bid+1c, plus fill-conditional adverse selection (`E[y|ask crosses bid pre-tip]`) priced in.

## 3. Historical OOS F1/F2 results vs B1_market_close

| sport | market | spec | band | fold | n_test | B1_Brier | model_Brier | dBrier | B1_LL | model_LL | dLL | q_Brier_gid | q_LL_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NCAAB | ml | CROSS | all | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5231 | -0.0014 | 0.1752 | 0.0847 |
| NCAAB | ml | CROSS | 35_65 | F1 | 4452 | 0.2439 | 0.2440 | 0.0001 | 0.6808 | 0.6812 | 0.0003 | 0.6763 | 0.6580 |
| NCAAB | ml | CROSS | all | F2 | 11048 | 0.1785 | 0.1784 | -5.800e-05 | 0.5284 | 0.5276 | -0.0008 | 0.8599 | 0.3220 |
| NCAAB | ml | CROSS | 35_65 | F2 | 4258 | 0.2443 | 0.2445 | 0.0002 | 0.6817 | 0.6821 | 0.0004 | 0.4978 | 0.4733 |
| NCAAB | ml | CROSS_Q | all | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5231 | -0.0014 | 0.1745 | 0.0673 |
| NCAAB | ml | CROSS_Q | 35_65 | F1 | 4452 | 0.2439 | 0.2440 | 0.0001 | 0.6808 | 0.6812 | 0.0003 | 0.6654 | 0.6592 |
| NCAAB | ml | CROSS_Q | all | F2 | 11048 | 0.1785 | 0.1784 | -5.800e-05 | 0.5284 | 0.5276 | -0.0008 | 0.8599 | 0.2740 |
| NCAAB | ml | CROSS_Q | 35_65 | F2 | 4258 | 0.2443 | 0.2445 | 0.0002 | 0.6817 | 0.6821 | 0.0004 | 0.5219 | 0.4799 |
| NCAAB | ml | T2735U | all | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5230 | -0.0015 | 0.1075 | 0.0744 |
| NCAAB | ml | T2735U | 35_65 | F1 | 4452 | 0.2439 | 0.2440 | 0.0002 | 0.6808 | 0.6812 | 0.0003 | 0.4800 | 0.4601 |
| NCAAB | ml | T2735U | all | F2 | 11048 | 0.1785 | 0.1785 | -3.700e-05 | 0.5284 | 0.5276 | -0.0008 | 0.9176 | 0.3467 |
| NCAAB | ml | T2735U | 35_65 | F2 | 4258 | 0.2443 | 0.2446 | 0.0002 | 0.6817 | 0.6822 | 0.0005 | 0.4121 | 0.4194 |
| NCAAB | ml | FULL | all | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5231 | -0.0014 | 0.1957 | 0.0766 |
| NCAAB | ml | FULL | 35_65 | F1 | 4452 | 0.2439 | 0.2440 | 0.0001 | 0.6808 | 0.6812 | 0.0003 | 0.6825 | 0.6592 |
| NCAAB | ml | FULL | all | F2 | 11048 | 0.1785 | 0.1784 | -5.800e-05 | 0.5284 | 0.5276 | -0.0008 | 0.8742 | 0.2873 |
| NCAAB | ml | FULL | 35_65 | F2 | 4258 | 0.2443 | 0.2445 | 0.0002 | 0.6817 | 0.6821 | 0.0004 | 0.4930 | 0.4733 |
| NCAAB | spread | CROSS | all | F1 | 5762 | 0.2499 | 0.2503 | 0.0005 | 0.6929 | 0.6938 | 0.0009 | 0.2882 | 0.1957 |
| NCAAB | spread | CROSS | 35_65 | F1 | 5762 | 0.2499 | 0.2503 | 0.0005 | 0.6929 | 0.6938 | 0.0009 | 0.2786 | 0.1952 |
| NCAAB | spread | CROSS | all | F2 | 5717 | 0.2500 | 0.2505 | 0.0005 | 0.6932 | 0.6942 | 0.0010 | 0.1142 | 0.1075 |
| NCAAB | spread | CROSS | 35_65 | F2 | 5717 | 0.2500 | 0.2505 | 0.0005 | 0.6932 | 0.6942 | 0.0010 | 0.1075 | 0.1201 |
| NCAAB | spread | CROSS_Q | all | F1 | 5762 | 0.2499 | 0.2502 | 0.0003 | 0.6929 | 0.6935 | 0.0006 | 0.5085 | 0.4036 |
| NCAAB | spread | CROSS_Q | 35_65 | F1 | 5762 | 0.2499 | 0.2502 | 0.0003 | 0.6929 | 0.6935 | 0.0006 | 0.5145 | 0.3440 |
| NCAAB | spread | CROSS_Q | all | F2 | 5717 | 0.2500 | 0.2504 | 0.0003 | 0.6932 | 0.6939 | 0.0007 | 0.2633 | 0.2601 |
| NCAAB | spread | CROSS_Q | 35_65 | F2 | 5717 | 0.2500 | 0.2504 | 0.0003 | 0.6932 | 0.6939 | 0.0007 | 0.2749 | 0.2690 |
| NCAAB | spread | T2735U | all | F1 | 5762 | 0.2499 | 0.2510 | 0.0011 | 0.6929 | 0.6952 | 0.0023 | 0.1072 | 0.0673 |
| NCAAB | spread | T2735U | 35_65 | F1 | 5762 | 0.2499 | 0.2510 | 0.0011 | 0.6929 | 0.6952 | 0.0023 | 0.1048 | 0.0860 |
| NCAAB | spread | T2735U | all | F2 | 5717 | 0.2500 | 0.2511 | 0.0011 | 0.6932 | 0.6954 | 0.0022 | 0.0581 | 0.0356 |
| NCAAB | spread | T2735U | 35_65 | F2 | 5717 | 0.2500 | 0.2511 | 0.0011 | 0.6932 | 0.6954 | 0.0022 | 0.0356 | 0.0398 |
| NCAAB | spread | FULL | all | F1 | 5762 | 0.2499 | 0.2515 | 0.0017 | 0.6929 | 0.6963 | 0.0034 | 0.0533 | 0.0166 |
| NCAAB | spread | FULL | 35_65 | F1 | 5762 | 0.2499 | 0.2515 | 0.0017 | 0.6929 | 0.6963 | 0.0034 | 0.0673 | 0.0269 |
| NCAAB | spread | FULL | all | F2 | 5717 | 0.2500 | 0.2515 | 0.0015 | 0.6932 | 0.6963 | 0.0031 | 0.0166 | 0.0269 |
| NCAAB | spread | FULL | 35_65 | F2 | 5717 | 0.2500 | 0.2515 | 0.0015 | 0.6932 | 0.6963 | 0.0031 | 0.0166 | 0.0166 |
| NCAAB | total | CROSS | all | F1 | 5762 | 0.2499 | 0.2506 | 0.0007 | 0.6929 | 0.6943 | 0.0014 | 0.2397 | 0.2690 |
| NCAAB | total | CROSS | 35_65 | F1 | 5761 | 0.2498 | 0.2506 | 0.0007 | 0.6928 | 0.6943 | 0.0015 | 0.1833 | 0.2421 |
| NCAAB | total | CROSS | all | F2 | 5736 | 0.2500 | 0.2504 | 0.0004 | 0.6932 | 0.6940 | 0.0008 | 0.1967 | 0.2690 |
| NCAAB | total | CROSS | 35_65 | F2 | 5736 | 0.2500 | 0.2504 | 0.0004 | 0.6932 | 0.6940 | 0.0008 | 0.1826 | 0.2642 |
| NCAAB | total | CROSS_Q | all | F1 | 5762 | 0.2499 | 0.2502 | 0.0003 | 0.6929 | 0.6935 | 0.0006 | 0.4171 | 0.4733 |
| NCAAB | total | CROSS_Q | 35_65 | F1 | 5761 | 0.2498 | 0.2502 | 0.0004 | 0.6928 | 0.6935 | 0.0007 | 0.3443 | 0.3492 |
| NCAAB | total | CROSS_Q | all | F2 | 5736 | 0.2500 | 0.2500 | -7.000e-06 | 0.6932 | 0.6932 | -1.400e-05 | 1.0000 | 1.0000 |
| NCAAB | total | CROSS_Q | 35_65 | F2 | 5736 | 0.2500 | 0.2500 | -7.000e-06 | 0.6932 | 0.6932 | -1.400e-05 | 1.0000 | 1.0000 |
| NCAAB | total | T2735U | all | F1 | 5762 | 0.2499 | 0.2507 | 0.0008 | 0.6929 | 0.6945 | 0.0016 | 0.2163 | 0.2590 |
| NCAAB | total | T2735U | 35_65 | F1 | 5761 | 0.2498 | 0.2507 | 0.0008 | 0.6928 | 0.6945 | 0.0017 | 0.1392 | 0.1952 |
| NCAAB | total | T2735U | all | F2 | 5736 | 0.2500 | 0.2509 | 0.0009 | 0.6932 | 0.6949 | 0.0017 | 0.0581 | 0.0744 |
| NCAAB | total | T2735U | 35_65 | F2 | 5736 | 0.2500 | 0.2509 | 0.0009 | 0.6932 | 0.6949 | 0.0017 | 0.0855 | 0.0744 |
| NCAAB | total | FULL | all | F1 | 5762 | 0.2499 | 0.2512 | 0.0014 | 0.6929 | 0.6957 | 0.0028 | 0.0766 | 0.1048 |
| NCAAB | total | FULL | 35_65 | F1 | 5761 | 0.2498 | 0.2512 | 0.0014 | 0.6928 | 0.6957 | 0.0029 | 0.0803 | 0.1012 |
| NCAAB | total | FULL | all | F2 | 5736 | 0.2500 | 0.2510 | 0.0010 | 0.6932 | 0.6951 | 0.0019 | 0.0673 | 0.0855 |
| NCAAB | total | FULL | 35_65 | F2 | 5736 | 0.2500 | 0.2510 | 0.0010 | 0.6932 | 0.6951 | 0.0019 | 0.0673 | 0.0744 |
| NFL | ml | CROSS | all | F1 | 570 | 0.2010 | 0.2013 | 0.0003 | 0.5892 | 0.5906 | 0.0014 | 0.9598 | 0.8923 |
| NFL | ml | CROSS | 35_65 | F1 | 296 | 0.2292 | 0.2293 | 0.0001 | 0.6509 | 0.6507 | -0.0001 | 1.0000 | 1.0000 |
| NFL | ml | CROSS | all | F2 | 568 | 0.2109 | 0.2137 | 0.0028 | 0.6070 | 0.6135 | 0.0065 | 0.4192 | 0.4197 |
| NFL | ml | CROSS | 35_65 | F2 | 284 | 0.2409 | 0.2442 | 0.0033 | 0.6747 | 0.6816 | 0.0069 | 0.6592 | 0.6592 |
| NFL | ml | CROSS_Q | all | F1 | 570 | 0.2010 | 0.2013 | 0.0003 | 0.5892 | 0.5906 | 0.0014 | 0.9900 | 0.8599 |
| NFL | ml | CROSS_Q | 35_65 | F1 | 296 | 0.2292 | 0.2293 | 0.0001 | 0.6509 | 0.6507 | -0.0001 | 1.0000 | 1.0000 |
| NFL | ml | CROSS_Q | all | F2 | 568 | 0.2109 | 0.2137 | 0.0028 | 0.6070 | 0.6135 | 0.0065 | 0.4033 | 0.4733 |
| NFL | ml | CROSS_Q | 35_65 | F2 | 284 | 0.2409 | 0.2442 | 0.0033 | 0.6747 | 0.6816 | 0.0069 | 0.6580 | 0.6593 |
| NFL | ml | T2735U | all | F1 | 570 | 0.2010 | 0.2021 | 0.0011 | 0.5892 | 0.5919 | 0.0027 | 0.1075 | 0.0909 |
| NFL | ml | T2735U | 35_65 | F1 | 296 | 0.2292 | 0.2301 | 0.0009 | 0.6509 | 0.6528 | 0.0019 | 0.1201 | 0.1202 |
| NFL | ml | T2735U | all | F2 | 568 | 0.2109 | 0.2115 | 0.0006 | 0.6070 | 0.6080 | 0.0010 | 0.6592 | 0.8160 |
| NFL | ml | T2735U | 35_65 | F2 | 284 | 0.2409 | 0.2409 | 1.000e-06 | 0.6747 | 0.6747 | -2.400e-05 | 1.0000 | 1.0000 |
| NFL | ml | FULL | all | F1 | 570 | 0.2010 | 0.2013 | 0.0003 | 0.5892 | 0.5906 | 0.0014 | 0.9757 | 0.9176 |
| NFL | ml | FULL | 35_65 | F1 | 296 | 0.2292 | 0.2293 | 0.0001 | 0.6509 | 0.6507 | -0.0001 | 1.0000 | 1.0000 |
| NFL | ml | FULL | all | F2 | 568 | 0.2109 | 0.2137 | 0.0028 | 0.6070 | 0.6135 | 0.0065 | 0.4079 | 0.4325 |
| NFL | ml | FULL | 35_65 | F2 | 284 | 0.2409 | 0.2442 | 0.0033 | 0.6747 | 0.6816 | 0.0069 | 0.6592 | 0.6696 |
| NFL | spread | CROSS | all | F1 | 281 | 0.2509 | 0.2639 | 0.0130 | 0.6950 | 0.7250 | 0.0300 | 0.1702 | 0.1048 |
| NFL | spread | CROSS | 35_65 | F1 | 281 | 0.2509 | 0.2639 | 0.0130 | 0.6950 | 0.7250 | 0.0300 | 0.1616 | 0.1238 |
| NFL | spread | CROSS | all | F2 | 284 | 0.2495 | 0.2553 | 0.0058 | 0.6922 | 0.7040 | 0.0118 | 0.4325 | 0.4733 |
| NFL | spread | CROSS | 35_65 | F2 | 284 | 0.2495 | 0.2553 | 0.0058 | 0.6922 | 0.7040 | 0.0118 | 0.4171 | 0.4930 |
| NFL | spread | CROSS_Q | all | F1 | 281 | 0.2509 | 0.2555 | 0.0046 | 0.6950 | 0.7047 | 0.0098 | 0.5219 | 0.5055 |
| NFL | spread | CROSS_Q | 35_65 | F1 | 281 | 0.2509 | 0.2555 | 0.0046 | 0.6950 | 0.7047 | 0.0098 | 0.4978 | 0.4930 |
| NFL | spread | CROSS_Q | all | F2 | 284 | 0.2495 | 0.2523 | 0.0028 | 0.6922 | 0.6979 | 0.0058 | 0.6592 | 0.7331 |
| NFL | spread | CROSS_Q | 35_65 | F2 | 284 | 0.2495 | 0.2523 | 0.0028 | 0.6922 | 0.6979 | 0.0058 | 0.6592 | 0.7061 |
| NFL | spread | T2735U | all | F1 | 281 | 0.2509 | 0.2719 | 0.0210 | 0.6950 | 0.7440 | 0.0491 | 0.0860 | 0.1072 |
| NFL | spread | T2735U | 35_65 | F1 | 281 | 0.2509 | 0.2719 | 0.0210 | 0.6950 | 0.7440 | 0.0491 | 0.1048 | 0.0970 |
| NFL | spread | T2735U | all | F2 | 284 | 0.2495 | 0.2694 | 0.0199 | 0.6922 | 0.7355 | 0.0434 | 0.0744 | 0.0269 |
| NFL | spread | T2735U | 35_65 | F2 | 284 | 0.2495 | 0.2694 | 0.0199 | 0.6922 | 0.7355 | 0.0434 | 0.0398 | 0.0398 |
| NFL | spread | FULL | all | F1 | 281 | 0.2509 | 0.2768 | 0.0259 | 0.6950 | 0.7559 | 0.0609 | 0.0470 | 0.0470 |
| NFL | spread | FULL | 35_65 | F1 | 281 | 0.2509 | 0.2768 | 0.0259 | 0.6950 | 0.7559 | 0.0609 | 0.0744 | 0.0533 |
| NFL | spread | FULL | all | F2 | 284 | 0.2495 | 0.2689 | 0.0194 | 0.6922 | 0.7365 | 0.0444 | 0.0860 | 0.1048 |
| NFL | spread | FULL | 35_65 | F2 | 284 | 0.2495 | 0.2689 | 0.0194 | 0.6922 | 0.7365 | 0.0444 | 0.0855 | 0.0860 |
| NFL | total | CROSS | all | F1 | 282 | 0.2498 | 0.2644 | 0.0146 | 0.6928 | 0.7234 | 0.0306 | 0.1075 | 0.1142 |
| NFL | total | CROSS | 35_65 | F1 | 282 | 0.2498 | 0.2644 | 0.0146 | 0.6928 | 0.7234 | 0.0306 | 0.1075 | 0.1069 |
| NFL | total | CROSS | all | F2 | 285 | 0.2502 | 0.2541 | 0.0039 | 0.6936 | 0.7016 | 0.0080 | 0.6367 | 0.5564 |
| NFL | total | CROSS | 35_65 | F2 | 285 | 0.2502 | 0.2541 | 0.0039 | 0.6936 | 0.7016 | 0.0080 | 0.5861 | 0.5648 |
| NFL | total | CROSS_Q | all | F1 | 282 | 0.2498 | 0.2583 | 0.0085 | 0.6928 | 0.7103 | 0.0175 | 0.2890 | 0.3443 |
| NFL | total | CROSS_Q | 35_65 | F1 | 282 | 0.2498 | 0.2583 | 0.0085 | 0.6928 | 0.7103 | 0.0175 | 0.3279 | 0.3443 |
| NFL | total | CROSS_Q | all | F2 | 285 | 0.2502 | 0.2534 | 0.0032 | 0.6936 | 0.7002 | 0.0065 | 0.6593 | 0.6579 |
| NFL | total | CROSS_Q | 35_65 | F2 | 285 | 0.2502 | 0.2534 | 0.0032 | 0.6936 | 0.7002 | 0.0065 | 0.6628 | 0.6299 |
| NFL | total | T2735U | all | F1 | 282 | 0.2498 | 0.2938 | 0.0440 | 0.6928 | 0.7965 | 0.1037 | 0.0166 | 0.0166 |
| NFL | total | T2735U | 35_65 | F1 | 282 | 0.2498 | 0.2938 | 0.0440 | 0.6928 | 0.7965 | 0.1037 | 0.0166 | 0.0166 |
| NFL | total | T2735U | all | F2 | 285 | 0.2502 | 0.2498 | -0.0004 | 0.6936 | 0.6927 | -0.0010 | 0.9834 | 1.0000 |
| NFL | total | T2735U | 35_65 | F2 | 285 | 0.2502 | 0.2498 | -0.0004 | 0.6936 | 0.6927 | -0.0010 | 1.0000 | 1.0000 |
| NFL | total | FULL | all | F1 | 282 | 0.2498 | 0.2943 | 0.0445 | 0.6928 | 0.7999 | 0.1071 | 0.0166 | 0.0166 |
| NFL | total | FULL | 35_65 | F1 | 282 | 0.2498 | 0.2943 | 0.0445 | 0.6928 | 0.7999 | 0.1071 | 0.0166 | 0.0166 |
| NFL | total | FULL | all | F2 | 285 | 0.2502 | 0.2543 | 0.0041 | 0.6936 | 0.7023 | 0.0086 | 0.6579 | 0.6592 |
| NFL | total | FULL | 35_65 | F2 | 285 | 0.2502 | 0.2543 | 0.0041 | 0.6936 | 0.7023 | 0.0086 | 0.6632 | 0.6637 |
| NHL | ml | CROSS | all | F1 | 2624 | 0.2331 | 0.2330 | -9.100e-05 | 0.6582 | 0.6580 | -0.0002 | 0.7155 | 0.7563 |
| NHL | ml | CROSS | 35_65 | F1 | 2016 | 0.2431 | 0.2431 | -2.200e-05 | 0.6793 | 0.6793 | -3.200e-05 | 0.9733 | 1.0000 |
| NHL | ml | CROSS | all | F2 | 2624 | 0.2444 | 0.2449 | 0.0005 | 0.6817 | 0.6827 | 0.0011 | 0.1075 | 0.1075 |
| NHL | ml | CROSS | 35_65 | F2 | 2324 | 0.2488 | 0.2493 | 0.0006 | 0.6907 | 0.6919 | 0.0012 | 0.0860 | 0.0909 |
| NHL | ml | CROSS_Q | all | F1 | 2624 | 0.2331 | 0.2330 | -9.100e-05 | 0.6582 | 0.6580 | -0.0002 | 0.7545 | 0.7299 |
| NHL | ml | CROSS_Q | 35_65 | F1 | 2016 | 0.2431 | 0.2431 | -2.200e-05 | 0.6793 | 0.6793 | -3.200e-05 | 1.0000 | 0.9944 |
| NHL | ml | CROSS_Q | all | F2 | 2624 | 0.2444 | 0.2449 | 0.0005 | 0.6817 | 0.6827 | 0.0011 | 0.1072 | 0.1072 |
| NHL | ml | CROSS_Q | 35_65 | F2 | 2324 | 0.2488 | 0.2493 | 0.0006 | 0.6907 | 0.6919 | 0.0012 | 0.1012 | 0.0909 |
| NHL | ml | T2735U | all | F1 | 2624 | 0.2331 | 0.2330 | -6.700e-05 | 0.6582 | 0.6581 | -0.0002 | 0.8058 | 0.7634 |
| NHL | ml | T2735U | 35_65 | F1 | 2016 | 0.2431 | 0.2432 | 2.600e-05 | 0.6793 | 0.6794 | 6.300e-05 | 0.9622 | 0.9315 |
| NHL | ml | T2735U | all | F2 | 2624 | 0.2444 | 0.2447 | 0.0003 | 0.6817 | 0.6823 | 0.0006 | 0.1572 | 0.2235 |
| NHL | ml | T2735U | 35_65 | F2 | 2324 | 0.2488 | 0.2491 | 0.0003 | 0.6907 | 0.6914 | 0.0007 | 0.1075 | 0.1012 |
| NHL | ml | FULL | all | F1 | 2624 | 0.2331 | 0.2330 | -9.100e-05 | 0.6582 | 0.6580 | -0.0002 | 0.7605 | 0.7375 |
| NHL | ml | FULL | 35_65 | F1 | 2016 | 0.2431 | 0.2431 | -2.200e-05 | 0.6793 | 0.6793 | -3.200e-05 | 1.0000 | 1.0000 |
| NHL | ml | FULL | all | F2 | 2624 | 0.2444 | 0.2449 | 0.0005 | 0.6817 | 0.6827 | 0.0011 | 0.1075 | 0.1072 |
| NHL | ml | FULL | 35_65 | F2 | 2324 | 0.2488 | 0.2493 | 0.0006 | 0.6907 | 0.6919 | 0.0012 | 0.0909 | 0.0673 |

Strict historical pass cells (same sport/market/spec/cluster beats B1 on Brier AND log-loss in BOTH F1 and F2, CI upper<0, BH q<=0.05): 0 -> []. Loose metric-specific pass cells: 0.

## 4. F3 taker arms (real Kalshi asks, exact fees, 15+ ET dates gate)

| arm | n | ET dates | games | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | BH_q_gid | BH_q_date | note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HL_TAKER_ALL_35_65 | 1495 | 18 | 704 | 0.5639 | 0.5621 | -0.0314 | [-0.0757, 0.0106] | [-0.0801, 0.0108] | 0.3026 | 0.3266 |  |
| HL_TAKER_GE2C_35_65 | 824 | 18 | 549 | 0.5825 | 0.5811 | -0.0309 | [-0.0876, 0.0247] | [-0.0953, 0.0267] | 0.4733 | 0.5009 |  |
| HL_TAKER_GE3C_35_65 | 385 | 18 | 320 | 0.5922 | 0.5916 | -0.0318 | [-0.1107, 0.0489] | [-0.1124, 0.0641] | 0.6580 | 0.6593 |  |
| HL_TAKER_ML_35_65 | 71 | 17 | 70 | 0.5211 | 0.4820 | 0.0382 | [-0.1912, 0.2763] | [-0.1786, 0.2318] | 0.8745 | 0.8682 |  |
| HL_TAKER_SPREAD_35_65 | 317 | 17 | 211 | 0.3691 | 0.4164 | -0.1543 | [-0.3051, 0.0016] | [-0.3483, 0.0363] | 0.1491 | 0.2674 |  |
| HL_TAKER_TOTAL_35_65 | 1107 | 17 | 615 | 0.6224 | 0.6090 | -0.0105 | [-0.0541, 0.0331] | [-0.0590, 0.0315] | 0.7815 | 0.7623 |  |
| HL_TAKER_MEAN_35_65 | 1634 | 18 | 714 | 0.5551 | 0.5637 | -0.0490 | [-0.0945, -0.0030] | [-0.0998, -0.0082] | 0.1072 | 0.0897 |  |
| HL_TAKER_VAR_35_65 | 2192 | 18 | 747 | 0.5046 | 0.5048 | -0.0385 | [-0.0748, -0.0024] | [-0.0782, 0.0088] | 0.1139 | 0.2163 |  |
| HL_TAKER_AGREE_35_65 | 1703 | 18 | 726 | 0.5690 | 0.5726 | -0.0398 | [-0.0805, -0.0012] | [-0.0747, -0.0045] | 0.1244 | 0.0944 |  |
| SD_GAP_ML_35_65 | 199 | 16 | 109 | 0.5025 | 0.5003 | -0.0343 | [-0.0776, 0.0081] | [-0.0716, -0.0012] | 0.2690 | 0.1164 |  |
| VAR_DIVERGENCE_35_65 | 2022 | 18 | 725 | 0.5104 | 0.5109 | -0.0387 | [-0.0757, -0.0013] | [-0.0759, 0.0035] | 0.1244 | 0.1752 |  |
| VAR_DIV_SPREAD_35_65 | 906 | 18 | 560 | 0.3731 | 0.3902 | -0.0906 | [-0.1635, -0.0167] | [-0.1601, 0.0020] | 0.0860 | 0.1509 |  |
| VAR_DIV_TOTAL_35_65 | 1116 | 17 | 622 | 0.6219 | 0.6089 | -0.0112 | [-0.0515, 0.0305] | [-0.0594, 0.0316] | 0.7344 | 0.7662 |  |
| ARB_ML_SPREAD_COMBO | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |  |
| SD_GAP_ML | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |  |
| VAR_DIVERGENCE | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |  |
| VAR_DIV_SPREAD | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |  |
| VAR_DIV_TOTAL | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |  |
| LEADLAG_STALE_STRICT_10M | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | strict <=10m request rule; structurally zero events |
| LEADLAG_STALE_SENS_45M | 381 | 19 | 196 | 0.4619 | 0.5019 | -0.1149 | [-0.1886, -0.0465] | [-0.1828, -0.0576] | 0.0269 | 0.0166 | clearly labeled <=45m cadence sensitivity, not the <=10m rule |
| MODEL_TRANSFER_ALL | 110 | 17 | 82 | 0.4818 | 0.4802 | -0.0367 | [-0.2312, 0.1648] | [-0.2353, 0.0969] | 0.8599 | 0.7563 |  |
| MODEL_TRANSFER_NCAAB | 70 | 15 | 54 | 0.4429 | 0.4701 | -0.0965 | [-0.3401, 0.1546] | [-0.2937, 0.1167] | 0.6592 | 0.5592 |  |
| MODEL_TRANSFER_NFL | 40 | 8 | 28 | 0.5500 | 0.4978 | 0.0623 | [-0.2755, 0.3645] | [-0.4737, 0.2831] | 0.7763 | 0.7662 |  |
| MODEL_TRANSFER_NHL | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |  |

F3 transfer-model score diagnostic: n=2723, B1_Brier=0.2083, model_Brier=0.2088, dBrier=0.0005, B1_LL=0.5938, model_LL=0.5946, dLL=0.0008.

## 5. Maker simulation and adverse selection (Guardrail 3)

- `maker_fill_simulator.py` on `shadow_sim.parquet`: total rows=9989, ET dates=10 (2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11...), game-series rows=3889; note: shadow_sim.parquet game series cover 10 ET dates (<15-date F3 gate); diagnostic Guardrail-3 fill-conditional simulation only, not used for EDGE claim.
| shadow policy | n | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | roi_fill_ceil | ROI_CI_gid | ROI_CI_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bid | 3889 | 486 | 0.1250 | 0.5140 | 0.5494 | 0.0354 | 0.0521 | [-0.0571, 0.1531] | [-0.0410, 0.1556] |
| bid1c | 3889 | 853 | 0.2193 | 0.5140 | 0.5205 | 0.0065 | 0.0102 | [-0.0588, 0.0774] | [-0.0645, 0.0765] |

Shadow 35-65c band rows=1327 (ET dates=10):
| shadow policy (35-65c) | n | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | roi_fill_ceil | ROI_CI_gid | ROI_CI_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bid | 1327 | 273 | 0.2057 | 0.4883 | 0.5092 | 0.0208 | 0.0205 | [-0.1453, 0.1735] | [-0.1183, 0.1859] |
| bid1c | 1327 | 388 | 0.2924 | 0.4883 | 0.4897 | 0.0014 | -0.0212 | [-0.1364, 0.0917] | [-0.1405, 0.0957] |
- F3 real-panel maker arm `HL_TAKER_ALL_35_65`: {"status": "ok", "n_trades": 1495, "n_maker_rows": 1495, "n_with_future": 31, "n_dates": 18, "n_games": 704, "bid": {"n": 1495, "n_fill": 6, "fill_rate": 0.00401, "y_all": 0.56388, "y_fill": 1.0, "y_unfilled": 0.56212, "adverse_vs_all": 0.43612, "adverse_vs_unfilled": 0.43788, "roi_fill_ceil": 0.643836, "ci_gid_adverse": [0.40964674, 0.46308831], "ci_date_adverse": [0.4102589, 0.46723528], "ci_gid_roi_fill": [0.57894737, 0.72413793], "ci_date_roi_fill": [0.58730159, 0.75438596], "p_roi_fill_le0": 0.000503}, "bid1c": {"n": 1495, "n_fill": 7, "fill_rate": 0.00468, "y_all": 0.56388, "y_fill": 1.0, "y_unfilled": 0.56183, "adverse_vs_all": 0.43612, "adverse_vs_unfilled": 0.43817, "roi_fill_ceil": 0.643192, "ci_gid_adverse": [0.40944564, 0.46268051], "ci_date_adverse": [0.40968081, 0.46925008], "ci_gid_roi_fill": [0.58676291, 0.70228296], "ci_date_roi_fill": [0.58730159, 0.75438596], "p_roi_fill_le0": 0.000501}, "bid_roi_boot": {"n_fill": 6, "fill_dates": 3, "fill_games": 5, "point": 0.643836, "ci_gid": [0.592357, 0.706485], "ci_date": [0.587302, 0.754386], "p_two_gid": 0.0009995, "p_two_date": 0.0009995}, "bid1c_roi_boot": {"n_fill": 7, "fill_dates": 3, "fill_games": 6, "point": 0.643192, "ci_gid": [0.593625, 0.694915], "ci_date": [0.587302, 0.754386], "p_two_gid": 0.0009995, "p_two_date": 0.0009995}, "delta_as_bid1c_minus_bid": {"point": 0.0, "ci_gid": [0.0, 0.0], "ci_date": [0.0, 0.0], "p_two_gid": 1.0, "p_two_date": 1.0}}
- F3 real-panel maker arm `_MAKER_CAND_35_65`: {"status": "ok", "n_trades": 6483, "n_maker_rows": 6483, "n_with_future": 195, "n_dates": 18, "n_games": 828, "bid": {"n": 6483, "n_fill": 36, "fill_rate": 0.00555, "y_all": 0.49684, "y_fill": 0.58333, "y_unfilled": 0.49635, "adverse_vs_all": 0.0865, "adverse_vs_unfilled": 0.08698, "roi_fill_ceil": 0.125402, "ci_gid_adverse": [-0.14153993, 0.31875401], "ci_date_adverse": [-0.21733321, 0.27625227], "ci_gid_roi_fill": [-0.28657301, 0.53847634], "ci_date_roi_fill": [-0.43796959, 0.48906033], "p_roi_fill_le0": 0.271364}, "bid1c": {"n": 6483, "n_fill": 40, "fill_rate": 0.00617, "y_all": 0.49684, "y_fill": 0.6, "y_unfilled": 0.4962, "adverse_vs_all": 0.10316, "adverse_vs_unfilled": 0.1038, "roi_fill_ceil": 0.155513, "ci_gid_adverse": [-0.11725551, 0.32323951], "ci_date_adverse": [-0.21981926, 0.30534772], "ci_gid_roi_fill": [-0.23316796, 0.53161347], "ci_date_roi_fill": [-0.42300873, 0.5282126], "p_roi_fill_le0": 0.201899}, "bid_roi_boot": {"n_fill": 36, "fill_dates": 8, "fill_games": 14, "point": 0.125402, "ci_gid": [-0.307637, 0.495733], "ci_date": [-0.398779, 0.500556], "p_two_gid": 0.54972514, "p_two_date": 0.53073463}, "bid1c_roi_boot": {"n_fill": 40, "fill_dates": 8, "fill_games": 15, "point": 0.155513, "ci_gid": [-0.220936, 0.50733], "ci_date": [-0.434138, 0.488536], "p_two_gid": 0.3968016, "p_two_date": 0.46776612}, "delta_as_bid1c_minus_bid": {"point": 0.016667, "ci_gid": [-0.028582, 0.06934], "ci_date": [-0.041313, 0.044825], "p_two_gid": 0.46276862, "p_two_date": 0.54072964}}

## 6. Multiplicity, gates and verdict

- Formal tests=498; BH q<=0.05 count=53; Holm<=0.05 count=0; B=2000 game- and ET-date-clustered bootstrap.
- Historical strict pass cells=0; F3 taker pass arms=[]; F3 maker pass arms=[]; AS-reduction pass arms=[].
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Gate definitions: EDGE=hist strict pass (F1&F2 both Brier+log-loss vs B1_market_close, clustered CI<0, BH q<=0.05) AND positive F3 net-fee taker or fill-conditional maker ROI (15+ ET dates, both clustered CI>0, BH q<=0.05); DEPLOYABLE_FIX=hist strict pass OR fill-conditional |Delta_AS| reduction with BH q<=0.05.

## 7. Frozen evaluator and blind recompute

- Primary F3 OOS prediction variant: `F3_HL_TAKER_ALL_35_65` rows=1495; frozen_evaluator status=ran; metrics={"n": 1495, "brier": 0.235756, "brier_model": 0.235756, "brier_market": 0.23382796, "brier_skill_vs_market": -0.00824554, "log_loss": 0.66451619, "ece_10bin": 0.04620574, "roi_pre_fee": -0.00279857, "roi_post_fee": -0.03664176, "hit_rate": 0.5638796, "p_value_roi_post_fee_le0": 0.91704148}; blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 1495, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-24)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 1495, "claimed": 1495.0, "units": "count", "recomputed": 1495, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.235756, "claimed": 0.235756, "units": "fraction", "recomputed": 0.235756, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.66451619, "claimed": 0.66451619, "units": "fraction", "recomputed": 0.66451619, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.03664176, "claimed": -0.03664176, "units": "fraction", "recomputed": -0.03664176, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 1495, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.5638796, "hit_rate_wilson95": [0.53860997, 0.58882178], "prob_source": "p_model", "n_prob": 1495, "brier": 0.235756, "log_loss": 0.66451619, "ece_10bin": 0.04620574, "brier_model": 0.235756, "brier_market": 0.23382796, "brier_skill_vs_market": -0.00824554, "log_loss_market": 0.66041846, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 1495, "fees_total_usd": 52.52, "capital_pre_fee_usd": 1495.0, "pnl_pre_fee_usd": -4.18385542, "pnl_post_fee_usd": -56.70385542, "roi_pre_fee": -0.00279857, "roi_post_fee": -0.03664176, "roi_one_contract_pre_fee": 0.00309376, "roi_one_contract_post_fee": -0.03136849, "roi_post_fee_boot95_row": [-0.08230251, 0.01079261], "p_value_roi_post_fee_le0_row": 0.93906094, "roi_post_fee_boot95_cluster": [-0.08463031, 0.01400358], "cluster_col": "gid", "n_clusters": 704, "n_effective_cluster": 572.93642656, "p_value_roi_post_fee_le0": 0.92007992, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-24 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}. Temporary prediction CSV/JSON were deleted after the run.

## 8. Limitations and guardrails

- Strict <=10m lead-lag rule has zero events because global snapshot cadence is ~20-40m; only a labeled <=45m sensitivity is estimable.
- data/odds_hist.db contains only player-prop markets (no game-level ML/spread/total, zero NCAAB); historical game prices come from real-vig closing parquets/CSV instead.
- NBA historical F1/F2 game-level priced ML/spread/total rows are unavailable in local real-vig game inputs; NBA only appears in F3 taker/maker audits and odds_hist prop audit.
- NHL historical dataset has close_p_ml and close_tot but no real spread/total prices, so NHL historical model tests are ML-only.
- shadow_sim.parquet game series cover 10 ET dates (<15-date F3 gate); Guardrail-3 maker simulation on it is diagnostic and never used for an EDGE claim.
- NCAAB F3 outcomes use `data/cbb/games.parquet` Dec-2026 scores matched by ET date + exact team name (validated 100% agreement with results.jsonl on overlapping quote-ticks); NBA/NHL/NFL outcomes use ET-date box/nfl scores.
- FBQ-532 band rule: all new HL_* taker/maker arms require side ask in [0.35, 0.65], simultaneous ML+SPREAD+TOTAL timestamps within <=60s, and spread<=0.05; historical cells report both all-price and 35_65 bands.
- Guardrails: zero `translated_main_fair` rows used; ET slate_date from UTC->America/New_York everywhere (no raw UTC date slicing); full F3 15+ ET-date / 23k+ leg coverage gate passed; real Kalshi asks with spread<=0.05 and exact ceil fees; read-only SQLite only on `data/odds_hist.db`; read-only derived inputs; no live wiring/APIs/secrets/bets; no git commit or push.

## 9. Artifacts

- Script: `research/freebuff_runs/fbq532_hidden_lock_35_65c_cross_series_implied_vol_arb.py`
- Report: `research/freebuff_runs/fbq532_hidden_lock_35_65c_cross_series_implied_vol_arb.md`
- Metrics: `research/freebuff_runs/fbq532_hidden_lock_35_65c_cross_series_implied_vol_arb.json`
- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`
- Shared inputs used read-only: `research/freebuff_runs/maker_fill_simulator.py`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/freebuff_runs/fs_nhl_dataset.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/games.parquet`, `data/raw/nfl_games.csv`, `research/forward_tracker/results.jsonl`, `research/model_continuous/quote_time_log/log/` snapshots.
