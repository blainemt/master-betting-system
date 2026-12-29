# FBQ-487: Cross-Series No-Arbitrage, Stochastic-Dominance & Lead-Lag Repricing Detector

**Date:** 2026-12-24 | **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | Research only; zero live wiring.

## 1. Data audits and coverage

- `data/odds_hist.db` (read-only URI mode=ro): tables=['events', 'prop_lines', 'ledger', 'runs']; prop_lines rows=689912; game-level priced markets found=[]; NCAAB rows=0. Audit note: odds_hist.db contains player-prop markets only; no game-level moneyline/spread/total cross-series prices and zero NCAAB rows. Used for audit only; historical F1/F2 game-level prices come from real-vig closing-line parquets/CSV instead.
- Real-vig audit (`research/freebuff_runs/fs_parlay_legs.parquet`): rows total=949971; price_source counts={'translated_main_fair': 631421, 'consensus_main': 147886, 'book_contract': 102378, 'book_game_contract': 68286}; NCAAB game rows book_game_contract=68286; NCAAB game rows translated_main_fair=0; NBA game-level rows any source=0. Zero translated_main_fair rows used in any claim.
- F3 full coverage gate: **True** (15+ ET dates=True, 23k+ legs=True); quote_time_log rows=2,939,804, unique_tickers=65,197, games=1,073, game ET dates=23, snapshot ET dates=20; results.jsonl rows=30,799, settled yes/no=30,434, results ET dates=22 (2026-12-02..2026-12-24); Nov 28-29 excluded rows=0.
- F3 game-level filtered pre-tip panel (side=yes, spread<=0.05, bid>0, ask<1, mtt<=1440): rows=560,772, unique_tickers=33,080, games=1,069, ET dates=21; entry games in (15,60]m closest to 30m=924; entry contracts with known outcome=28,761.
- F3 outcome mapping: NCAAB cbb games matched=680, overlap with results.jsonl=178,172, agreement=1.000000; score games matched={'NBA': 119, 'NHL': 132, 'NFL': 33}.

## 2. Methodology

- **F3 entry:** one pre-game snapshot per game in (15,60] minutes-to-tip, preferring snapshots with all three markets and closest to 30m. Real Kalshi yes/no bids/asks only; spread<=0.05; exact ceil taker fee 0.07*p*(1-p).
- **Cross-series features:** per-team spread ladder probit fit P(team wins by over line)=Phi((mu_s-line)/sigma_s); total ladder probit fit P(total over line)=Phi((mu_t-line)/sigma_t); ML devig probability; stochastic-dominance gap = P_spread(margin>0.5) - P_ML(win); riskless ML YES + spread NO combo cost with fees; implied variance-scale divergence log(sigma_spread_avg/sigma_total).
- **F3 arms:** ARB_ML_SPREAD_COMBO (guaranteed payout pair), SD_GAP_ML (spread-fit win prob vs ML devig gap>=0.03 and positive net-fee edge), VAR_DIVERGENCE (spread rungs priced with total sigma and total rungs priced with spread sigma), LEADLAG_STALE (strict <=10m plus labeled <=45m cadence sensitivity), MODEL_TRANSFER (historical CROSS_Q logistic model applied to F3 NCAAB/NFL main lines and NHL ML).
- **Historical F1/F2:** real-vig closing prices: NCAAB `data/cbb/closing_lines.parquet` (2023-24..2025-26), NFL `data/raw/nfl_games.csv` (2023-24..2025-26), NHL fs_nhl_dataset close_p_ml (2023-24..2025-26; ML only because no real spread/total price). F1 = train 2023-24 -> test 2024-25; F2 = train 2023-24..2024-25 -> test 2025-26. Logistic models (L2 C=0.3) with specs CROSS, CROSS_Q, T2735U (creative causal PBP rolling features), FULL; benchmarked strictly against B1_market_close (closing fair probability).
- **Inference:** B=2000 game- and ET-date-clustered bootstrap CIs; BH and Holm multiplicity applied globally across all formal cells (tests=250). Maker fill simulation uses `research/freebuff_runs/maker_fill_simulator.py` against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (Guardrail 3), strict future min ask <= L at bid and bid+1c, plus fill-conditional adverse selection (`E[y|ask crosses bid pre-tip]`) priced in.

## 3. Historical OOS F1/F2 results vs B1_market_close

| sport | market | spec | fold | n_test | B1_Brier | model_Brier | dBrier | B1_LL | model_LL | dLL | q_Brier_gid | q_LL_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NCAAB | ml | CROSS | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5231 | -0.0014 | 0.2205 | 0.1249 |
| NCAAB | ml | CROSS | F2 | 11048 | 0.1785 | 0.1784 | -5.800e-05 | 0.5284 | 0.5276 | -0.0008 | 0.8291 | 0.3058 |
| NCAAB | ml | CROSS_Q | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5231 | -0.0014 | 0.2330 | 0.1060 |
| NCAAB | ml | CROSS_Q | F2 | 11048 | 0.1785 | 0.1784 | -5.800e-05 | 0.5284 | 0.5276 | -0.0008 | 0.8337 | 0.3332 |
| NCAAB | ml | T2735U | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5230 | -0.0015 | 0.1566 | 0.1034 |
| NCAAB | ml | T2735U | F2 | 11048 | 0.1785 | 0.1785 | -3.700e-05 | 0.5284 | 0.5276 | -0.0008 | 0.9248 | 0.3283 |
| NCAAB | ml | FULL | F1 | 11294 | 0.1769 | 0.1766 | -0.0003 | 0.5245 | 0.5231 | -0.0014 | 0.1993 | 0.1060 |
| NCAAB | ml | FULL | F2 | 11048 | 0.1785 | 0.1784 | -5.800e-05 | 0.5284 | 0.5276 | -0.0008 | 0.8450 | 0.3048 |
| NCAAB | spread | CROSS | F1 | 5762 | 0.2499 | 0.2503 | 0.0005 | 0.6929 | 0.6938 | 0.0009 | 0.2651 | 0.2347 |
| NCAAB | spread | CROSS | F2 | 5717 | 0.2500 | 0.2505 | 0.0005 | 0.6932 | 0.6942 | 0.0010 | 0.1406 | 0.1580 |
| NCAAB | spread | CROSS_Q | F1 | 5762 | 0.2499 | 0.2502 | 0.0003 | 0.6929 | 0.6935 | 0.0006 | 0.4731 | 0.3664 |
| NCAAB | spread | CROSS_Q | F2 | 5717 | 0.2500 | 0.2504 | 0.0003 | 0.6932 | 0.6939 | 0.0007 | 0.2707 | 0.2796 |
| NCAAB | spread | T2735U | F1 | 5762 | 0.2499 | 0.2505 | 0.0006 | 0.6929 | 0.6942 | 0.0013 | 0.3058 | 0.2400 |
| NCAAB | spread | T2735U | F2 | 5717 | 0.2500 | 0.2506 | 0.0006 | 0.6932 | 0.6944 | 0.0012 | 0.2205 | 0.2347 |
| NCAAB | spread | FULL | F1 | 5762 | 0.2499 | 0.2510 | 0.0012 | 0.6929 | 0.6953 | 0.0024 | 0.1349 | 0.0900 |
| NCAAB | spread | FULL | F2 | 5717 | 0.2500 | 0.2510 | 0.0010 | 0.6932 | 0.6953 | 0.0021 | 0.1060 | 0.1034 |
| NCAAB | total | CROSS | F1 | 5762 | 0.2499 | 0.2506 | 0.0007 | 0.6929 | 0.6943 | 0.0014 | 0.2651 | 0.2651 |
| NCAAB | total | CROSS | F2 | 5736 | 0.2500 | 0.2504 | 0.0004 | 0.6932 | 0.6940 | 0.0008 | 0.2347 | 0.2651 |
| NCAAB | total | CROSS_Q | F1 | 5762 | 0.2499 | 0.2502 | 0.0003 | 0.6929 | 0.6935 | 0.0006 | 0.3732 | 0.4397 |
| NCAAB | total | CROSS_Q | F2 | 5736 | 0.2500 | 0.2500 | -7.000e-06 | 0.6932 | 0.6932 | -1.400e-05 | 0.9902 | 0.9944 |
| NCAAB | total | T2735U | F1 | 5762 | 0.2499 | 0.2505 | 0.0006 | 0.6929 | 0.6941 | 0.0012 | 0.2347 | 0.2651 |
| NCAAB | total | T2735U | F2 | 5736 | 0.2500 | 0.2504 | 0.0004 | 0.6932 | 0.6939 | 0.0008 | 0.2707 | 0.2796 |
| NCAAB | total | FULL | F1 | 5762 | 0.2499 | 0.2510 | 0.0012 | 0.6929 | 0.6952 | 0.0024 | 0.1312 | 0.1349 |
| NCAAB | total | FULL | F2 | 5736 | 0.2500 | 0.2506 | 0.0005 | 0.6932 | 0.6943 | 0.0011 | 0.1710 | 0.2330 |
| NFL | ml | CROSS | F1 | 570 | 0.2010 | 0.2013 | 0.0003 | 0.5892 | 0.5906 | 0.0014 | 0.9607 | 0.8307 |
| NFL | ml | CROSS | F2 | 568 | 0.2109 | 0.2137 | 0.0028 | 0.6070 | 0.6135 | 0.0065 | 0.3903 | 0.4407 |
| NFL | ml | CROSS_Q | F1 | 570 | 0.2010 | 0.2013 | 0.0003 | 0.5892 | 0.5906 | 0.0014 | 0.9531 | 0.8377 |
| NFL | ml | CROSS_Q | F2 | 568 | 0.2109 | 0.2137 | 0.0028 | 0.6070 | 0.6135 | 0.0065 | 0.3975 | 0.4079 |
| NFL | ml | T2735U | F1 | 570 | 0.2010 | 0.2021 | 0.0011 | 0.5892 | 0.5919 | 0.0027 | 0.1403 | 0.1406 |
| NFL | ml | T2735U | F2 | 568 | 0.2109 | 0.2115 | 0.0006 | 0.6070 | 0.6080 | 0.0010 | 0.6288 | 0.7863 |
| NFL | ml | FULL | F1 | 570 | 0.2010 | 0.2013 | 0.0003 | 0.5892 | 0.5906 | 0.0014 | 0.9212 | 0.8307 |
| NFL | ml | FULL | F2 | 568 | 0.2109 | 0.2137 | 0.0028 | 0.6070 | 0.6135 | 0.0065 | 0.3584 | 0.4117 |
| NFL | spread | CROSS | F1 | 281 | 0.2509 | 0.2639 | 0.0130 | 0.6950 | 0.7250 | 0.0300 | 0.2330 | 0.1552 |
| NFL | spread | CROSS | F2 | 284 | 0.2495 | 0.2553 | 0.0058 | 0.6922 | 0.7040 | 0.0118 | 0.4407 | 0.4407 |
| NFL | spread | CROSS_Q | F1 | 281 | 0.2509 | 0.2555 | 0.0046 | 0.6950 | 0.7047 | 0.0098 | 0.4564 | 0.4792 |
| NFL | spread | CROSS_Q | F2 | 284 | 0.2495 | 0.2523 | 0.0028 | 0.6922 | 0.6979 | 0.0058 | 0.6632 | 0.7187 |
| NFL | spread | T2735U | F1 | 281 | 0.2509 | 0.2620 | 0.0111 | 0.6950 | 0.7204 | 0.0255 | 0.2707 | 0.2651 |
| NFL | spread | T2735U | F2 | 284 | 0.2495 | 0.2685 | 0.0190 | 0.6922 | 0.7329 | 0.0408 | 0.0238 | 0.0156 |
| NFL | spread | FULL | F1 | 281 | 0.2509 | 0.2680 | 0.0171 | 0.6950 | 0.7357 | 0.0408 | 0.1461 | 0.1606 |
| NFL | spread | FULL | F2 | 284 | 0.2495 | 0.2676 | 0.0181 | 0.6922 | 0.7328 | 0.0406 | 0.1349 | 0.1102 |
| NFL | total | CROSS | F1 | 282 | 0.2498 | 0.2644 | 0.0146 | 0.6928 | 0.7234 | 0.0306 | 0.1406 | 0.1631 |
| NFL | total | CROSS | F2 | 285 | 0.2502 | 0.2541 | 0.0039 | 0.6936 | 0.7016 | 0.0080 | 0.5523 | 0.5127 |
| NFL | total | CROSS_Q | F1 | 282 | 0.2498 | 0.2583 | 0.0085 | 0.6928 | 0.7103 | 0.0175 | 0.2899 | 0.3645 |
| NFL | total | CROSS_Q | F2 | 285 | 0.2502 | 0.2534 | 0.0032 | 0.6936 | 0.7002 | 0.0065 | 0.6921 | 0.6049 |
| NFL | total | T2735U | F1 | 282 | 0.2498 | 0.2895 | 0.0397 | 0.6928 | 0.7826 | 0.0898 | 0.0156 | 0.0156 |
| NFL | total | T2735U | F2 | 285 | 0.2502 | 0.2488 | -0.0015 | 0.6936 | 0.6907 | -0.0029 | 0.7306 | 0.7190 |
| NFL | total | FULL | F1 | 282 | 0.2498 | 0.2898 | 0.0399 | 0.6928 | 0.7852 | 0.0924 | 0.0156 | 0.0156 |
| NFL | total | FULL | F2 | 285 | 0.2502 | 0.2543 | 0.0041 | 0.6936 | 0.7026 | 0.0090 | 0.6049 | 0.5756 |
| NHL | ml | CROSS | F1 | 2624 | 0.2331 | 0.2330 | -9.100e-05 | 0.6582 | 0.6580 | -0.0002 | 0.7426 | 0.7223 |
| NHL | ml | CROSS | F2 | 2624 | 0.2444 | 0.2449 | 0.0005 | 0.6817 | 0.6827 | 0.0011 | 0.1349 | 0.1349 |
| NHL | ml | CROSS_Q | F1 | 2624 | 0.2331 | 0.2330 | -9.100e-05 | 0.6582 | 0.6580 | -0.0002 | 0.7426 | 0.7189 |
| NHL | ml | CROSS_Q | F2 | 2624 | 0.2444 | 0.2449 | 0.0005 | 0.6817 | 0.6827 | 0.0011 | 0.1403 | 0.1406 |
| NHL | ml | T2735U | F1 | 2624 | 0.2331 | 0.2330 | -6.700e-05 | 0.6582 | 0.6581 | -0.0002 | 0.7426 | 0.7306 |
| NHL | ml | T2735U | F2 | 2624 | 0.2444 | 0.2447 | 0.0003 | 0.6817 | 0.6823 | 0.0006 | 0.2159 | 0.2347 |
| NHL | ml | FULL | F1 | 2624 | 0.2331 | 0.2330 | -9.100e-05 | 0.6582 | 0.6580 | -0.0002 | 0.7306 | 0.7205 |
| NHL | ml | FULL | F2 | 2624 | 0.2444 | 0.2449 | 0.0005 | 0.6817 | 0.6827 | 0.0011 | 0.1372 | 0.1349 |

Strict historical pass cells (same sport/market/spec/cluster beats B1 on Brier AND log-loss in BOTH F1 and F2, CI upper<0, BH q<=0.05): 0 -> []. Loose metric-specific pass cells: 0.

## 4. F3 taker arms (real Kalshi asks, exact fees, 15+ ET dates gate)

| arm | n | ET dates | games | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | BH_q_gid | BH_q_date | note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ARB_ML_SPREAD_COMBO | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |  |
| SD_GAP_ML | 280 | 16 | 165 | 0.4821 | 0.4775 | -0.0298 | [-0.0706, 0.0142] | [-0.0585, 0.0026] | 0.3355 | 0.2030 |  |
| VAR_DIVERGENCE | 19637 | 17 | 895 | 0.4940 | 0.5026 | -0.0446 | [-0.0606, -0.0278] | [-0.0604, -0.0257] | 0.0156 | 0.0156 |  |
| VAR_DIV_SPREAD | 8951 | 17 | 892 | 0.1835 | 0.1928 | -0.1128 | [-0.1676, -0.0526] | [-0.1707, -0.0428] | 0.0238 | 0.0652 |  |
| VAR_DIV_TOTAL | 10686 | 17 | 865 | 0.7540 | 0.7621 | -0.0293 | [-0.0449, -0.0132] | [-0.0443, -0.0135] | 0.0238 | 0.0156 |  |
| LEADLAG_STALE_STRICT_10M | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | strict <=10m request rule; structurally zero events |
| LEADLAG_STALE_SENS_45M | 381 | 19 | 196 | 0.4619 | 0.5019 | -0.1149 | [-0.1858, -0.0427] | [-0.1851, -0.0582] | 0.0156 | 0.0156 | clearly labeled <=45m cadence sensitivity, not the <=10m rule |
| MODEL_TRANSFER_ALL | 147 | 16 | 107 | 0.5578 | 0.5381 | 0.0037 | [-0.1433, 0.1457] | [-0.1122, 0.0922] | 0.9923 | 0.9660 |  |
| MODEL_TRANSFER_NCAAB | 108 | 16 | 80 | 0.5556 | 0.5527 | -0.0245 | [-0.1852, 0.1355] | [-0.1624, 0.0942] | 0.8307 | 0.7425 |  |
| MODEL_TRANSFER_NFL | 39 | 7 | 27 | 0.5641 | 0.4977 | 0.0896 | [-0.2406, 0.3867] | [-0.3614, 0.3289] | 0.7223 | 0.6729 |  |
| MODEL_TRANSFER_NHL | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |  |

F3 transfer-model score diagnostic: n=2719, B1_Brier=0.2083, model_Brier=0.2089, dBrier=0.0005, B1_LL=0.5939, model_LL=0.5947, dLL=0.0008.

## 5. Maker simulation and adverse selection (Guardrail 3)

- `maker_fill_simulator.py` on `shadow_sim.parquet`: total rows=9989, ET dates=10 (2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11...), game-series rows=3889; note: shadow_sim.parquet game series cover 10 ET dates (<15-date F3 gate); diagnostic Guardrail-3 fill-conditional simulation only, not used for EDGE claim.
| shadow policy | n | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | roi_fill_ceil | ROI_CI_gid | ROI_CI_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bid | 3889 | 486 | 0.1250 | 0.5140 | 0.5494 | 0.0354 | 0.0521 | [-0.0505, 0.1568] | [-0.0466, 0.1608] |
| bid1c | 3889 | 853 | 0.2193 | 0.5140 | 0.5205 | 0.0065 | 0.0102 | [-0.0590, 0.0758] | [-0.0648, 0.0786] |
- F3 real-panel maker arm (source SD_GAP_ML): {"n_trades": 280, "n_maker_rows": 280, "n_with_future": 7, "n_dates": 16, "n_games": 165, "bid": {"n": 280, "n_fill": 1, "fill_rate": 0.00357, "y_all": 0.48214, "y_fill": 1.0, "y_unfilled": 0.48029, "adverse_vs_all": 0.51786, "adverse_vs_unfilled": 0.51971, "roi_fill_ceil": 1.0, "ci_gid_adverse": [0.49273486, 0.54306526], "ci_date_adverse": [0.49630981, 0.53894285], "ci_gid_roi_fill": [1.0, 1.0], "ci_date_roi_fill": [1.0, 1.0], "p_roi_fill_le0": 0.000797}, "bid1c": {"n": 280, "n_fill": 1, "fill_rate": 0.00357, "y_all": 0.48214, "y_fill": 1.0, "y_unfilled": 0.48029, "adverse_vs_all": 0.51786, "adverse_vs_unfilled": 0.51971, "roi_fill_ceil": 1.0, "ci_gid_adverse": [0.49294769, 0.54412284], "ci_date_adverse": [0.49519226, 0.53846154], "ci_gid_roi_fill": [1.0, 1.0], "ci_date_roi_fill": [1.0, 1.0], "p_roi_fill_le0": 0.000782}, "bid_roi_boot": {"n_fill": 1, "point": 1.0, "ci_gid": [null, null], "ci_date": [null, null], "p_two_gid": 1.0, "p_two_date": 1.0}, "bid1c_roi_boot": {"n_fill": 1, "point": 1.0, "ci_gid": [null, null], "ci_date": [null, null], "p_two_gid": 1.0, "p_two_date": 1.0}, "delta_as_bid1c_minus_bid": {"point": 0.0, "ci_gid": [0.0, 0.0], "ci_date": [0.0, 0.0], "p_two_gid": 1.0, "p_two_date": 1.0}}

## 6. Multiplicity, gates and verdict

- Formal tests=250; BH q<=0.05 count=22; Holm<=0.05 count=0; B=2000 game- and ET-date-clustered bootstrap.
- Historical strict pass cells=0; F3 taker pass arms=[]; F3 maker pass arms=[]; AS-reduction pass arms=[].
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Gate definitions: EDGE=hist strict pass (F1&F2 both Brier+log-loss vs B1_market_close, clustered CI<0, BH q<=0.05) AND positive F3 net-fee taker or fill-conditional maker ROI (15+ ET dates, both clustered CI>0, BH q<=0.05); DEPLOYABLE_FIX=hist strict pass OR fill-conditional |Delta_AS| reduction with BH q<=0.05.

## 7. Frozen evaluator and blind recompute

- Primary F3 OOS prediction variant: `F3_MODEL_TRANSFER_TRADES` rows=147; frozen_evaluator status=ran; metrics={"n": 147, "brier": 0.20629636, "brier_model": 0.20629636, "brier_market": 0.20515646, "brier_skill_vs_market": -0.00555625, "log_loss": 0.59147895, "ece_10bin": 0.07475312, "roi_pre_fee": 0.0092854, "roi_post_fee": -0.02666828, "hit_rate": 0.55782313, "p_value_roi_post_fee_le0": 0.62918541}; blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 147, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-22)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 147, "claimed": 147.0, "units": "count", "recomputed": 147, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.20629636, "claimed": 0.20629636, "units": "fraction", "recomputed": 0.20629636, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.59147895, "claimed": 0.59147895, "units": "fraction", "recomputed": 0.59147895, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.02666828, "claimed": -0.02666828, "units": "fraction", "recomputed": -0.02666828, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 147, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.55782313, "hit_rate_wilson95": [0.47708054, 0.63562057], "prob_source": "p_model", "n_prob": 147, "brier": 0.20629636, "log_loss": 0.59147895, "ece_10bin": 0.07475312, "brier_model": 0.20629636, "brier_market": 0.20515646, "brier_skill_vs_market": -0.00555625, "log_loss_market": 0.58979789, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 147, "fees_total_usd": 5.43, "capital_pre_fee_usd": 147.0, "pnl_pre_fee_usd": 1.36495388, "pnl_post_fee_usd": -4.06504612, "roi_pre_fee": 0.0092854, "roi_post_fee": -0.02666828, "roi_one_contract_pre_fee": 0.03666245, "roi_one_contract_post_fee": 0.00367197, "roi_post_fee_boot95_row": [-0.17923154, 0.12783713], "p_value_roi_post_fee_le0_row": 0.6043956, "roi_post_fee_boot95_cluster": [-0.20232164, 0.12746398], "cluster_col": "gid", "n_clusters": 107, "n_effective_cluster": 92.74248927, "p_value_roi_post_fee_le0": 0.63136863, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-22 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}. Temporary prediction CSV/JSON were deleted after the run.

## 8. Limitations and guardrails

- Strict <=10m lead-lag rule has zero events because global snapshot cadence is ~20-40m; only a labeled <=45m sensitivity is estimable.
- data/odds_hist.db contains only player-prop markets (no game-level ML/spread/total, zero NCAAB); historical game prices come from real-vig closing parquets/CSV instead.
- NBA historical F1/F2 game-level priced ML/spread/total rows are unavailable in local real-vig game inputs; NBA only appears in F3 taker/maker audits and odds_hist prop audit.
- NHL historical dataset has close_p_ml and close_tot but no real spread/total prices, so NHL historical model tests are ML-only.
- shadow_sim.parquet game series cover 10 ET dates (<15-date F3 gate); Guardrail-3 maker simulation on it is diagnostic and never used for an EDGE claim.
- NCAAB F3 outcomes use `data/cbb/games.parquet` Dec-2026 scores matched by ET date + exact team name (validated 100% agreement with results.jsonl on overlapping quote-ticks); NBA/NHL/NFL outcomes use ET-date box/nfl scores.
- Guardrails: zero `translated_main_fair` rows used; ET slate_date from UTC->America/New_York everywhere (no raw UTC date slicing); full F3 15+ ET-date / 23k+ leg coverage gate passed; real Kalshi asks with spread<=0.05 and exact ceil fees; read-only SQLite only on `data/odds_hist.db`; read-only derived inputs; no live wiring/APIs/secrets/bets; no git commit or push.

## 9. Artifacts

- Script: `research/freebuff_runs/fbq487_ap20261224_1620_cross_series_noarb_leadlag_repricing.py`
- Report: `research/freebuff_runs/fbq487_ap20261224_1620_cross_series_noarb_leadlag_repricing.md`
- Metrics: `research/freebuff_runs/fbq487_ap20261224_1620_cross_series_noarb_leadlag_repricing.json`
- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`
- Shared inputs used read-only: `research/freebuff_runs/maker_fill_simulator.py`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/freebuff_runs/fs_nhl_dataset.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/games.parquet`, `data/raw/nfl_games.csv`, `research/forward_tracker/results.jsonl`, `research/model_continuous/quote_time_log/log/` snapshots.
