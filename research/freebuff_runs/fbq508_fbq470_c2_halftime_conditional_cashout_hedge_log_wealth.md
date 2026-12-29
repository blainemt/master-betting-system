# FBQ-508: Live Halftime Conditional Cash-Out & Partial-Hedge Policy on Pregame NCAAB/NBA Positions

- **Verdict:** `DEPLOYABLE FIX` | EDGE=False | DEPLOYABLE_FIX=True | F3 coverage gate=True
- **Gates:** hist F1=True F2=True matched=True (4/4 matched cells); F3 taker policy pass=False (arms=[]); F3 shadow maker pass=False; tail-bust pass=True; |Delta_AS| pass=False (0 cells)
- **Multiplicity:** tests=270 formal=270 families=15; BH q<=0.05=153; Holm q<=0.05=150
- **F3 coverage:** quote_time_log rows=2,948,350, unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled ET dates=22; full 15+ date / 23k+ leg gate=True.
- **Guardrails:** fs_parlay_legs NCAAB price_source={'book_game_contract': 68286}; translated_main_fair NCAAB rows=0; maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows=1,758, mapped=1,729, dates=10); read-only inputs; no live wiring/API/secrets/bets/git push.

## 1. Data & Fixed Split
- NCAAB historical dataset: 19,140 games with real-vig closing lines {'2023-24': 5443, '2024-25': 5761, '2025-26': 5703, '2026-27': 2233}; first-half scores merged for all rows.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded; zero gid overlap in walk-forward folds.
- NBA 2025-26 PBP training panel: 1,225 games; NBA `nba_espn_2023_2026.csv` historical closing totals used by the reusable FBQ-461 builder.
- F3 NCAAB totals mapped: 6,522 legs, 624 games, 17 ET dates, outcome agreement=0.998928; F3 NBA totals mapped: 3,013 tickers, 104 games, 16 ET dates.
- F3 real-ask live policy panel: 3,369 pregame positions (1698 event-lines, 3,201 alt) across 89 events and 15 ET slate dates; live start-2H quotes spread mean=0.01523, median=0.01; pregame spread mean=0.01472.
- NCAAB live quote coverage (diagnostic): forward period-3 TOTAL rows={'n_rows_total': 221296, 'p3_total_rows': 632, 'p3_games': 14, 'p3_pt_dates': ['2026-12-11', '2026-12-12', '2026-12-13']}; 30-min capture 2H match={'rows_total': 600569, 'unique_total_tickers': 905, 'matched_games': 242, 'matched_obs_rows': 3603, 'matched_et_dates': 11, 'dates': ['2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23'], 'note': '30-min NCAAB capture quotes aligned to first capture halftime/2H state within 20 min; <15 ET dates so NCAAB live policy is diagnostic only.'}. Only 11 ET dates matched, below the 15-date gate, so the formal F3 live policy gate uses the NBA real-ask panel (15 ET dates).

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
- OOS score tests with BH q<=0.05: 26; primary spec `HALF_REGIME_FULL` beats B1 in matched F1&F2 cells=True (cells={'brier|gid': True, 'brier|date': True, 'logloss|gid': True, 'logloss|date': True}).

## 3. Historical F1/F2 Cash-Out / Partial-Hedge Policy (simulated live market diagnostic)
- No real historical in-game Kalshi quotes exist, so F1/F2 policy economics use a simulated live market: pregame B1_CLOSING_STATIC fair and halftime B1_NAIVE (mu = 1H shock) fair, each with a fixed 2c spread, exact Kalshi ceil taker fee. This is diagnostic only; the formal F1/F2 gate is the Brier/log-loss comparison above.
### F1 (n=79223, games=5761, dates=151)
| arm | n | n_trig | trig_rate | ROI | dProfit | CI_date | p_date | ROI_CI_date | ElogW_f02 | maxDD | escape_prob |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HOLD | 79223 | 0 | 0.000 | -0.0476 | 0.0000 | - | - | - | -0.00122 | 1.0000 | 0.0000 |
| cash_full_tau02 | 79223 | 30947 | 0.391 | 0.0195 | 0.0358 | [0.0324, 0.0391] | 0.0010 | - | 0.00049 | 1.0000 | 1.0000 |
| cash_full_tau03 | 79223 | 29037 | 0.366 | 0.0180 | 0.0350 | [0.0319, 0.0382] | 0.0010 | - | 0.00045 | 1.0000 | 1.0000 |
| cash_full_tau05 | 79223 | 25157 | 0.318 | 0.0131 | 0.0324 | [0.0294, 0.0353] | 0.0010 | - | 0.00031 | 1.0000 | 1.0000 |
| hedge_kelly_tau02 | 79223 | 30947 | 0.391 | -0.0267 | 0.0098 | [0.0089, 0.0106] | 0.0010 | - | -0.00018 | 1.0000 | 0.0000 |
| hedge_kelly_tau03 | 79223 | 29037 | 0.366 | -0.0270 | 0.0097 | [0.0088, 0.0106] | 0.0010 | - | -0.00024 | 1.0000 | 0.0000 |
| hedge_kelly_tau05 | 79223 | 25157 | 0.318 | -0.0280 | 0.0092 | [0.0083, 0.0101] | 0.0010 | - | -0.00038 | 1.0000 | 0.0000 |
| hedge_fix50_tau03 | 79223 | 29037 | 0.366 | -0.0126 | 0.0175 | [0.0160, 0.0191] | 0.0010 | - | 0.00009 | 1.0000 | 0.7160 |
| cash_literal_tau05 | 79223 | 29107 | 0.367 | -0.1513 | -0.0554 | [-0.0588, -0.0521] | 0.0010 | - | -0.00344 | 1.0000 | 0.0000 |
| cash_literal_tau10 | 79223 | 18252 | 0.230 | -0.1214 | -0.0394 | [-0.0420, -0.0367] | 0.0010 | - | -0.00286 | 1.0000 | 0.0000 |
| cash_literal_tau20 | 79223 | 1434 | 0.018 | -0.0543 | -0.0036 | [-0.0042, -0.0029] | 0.0010 | - | -0.00143 | 1.0000 | 0.0000 |
### F2 (n=78390, games=5703, dates=147)
| arm | n | n_trig | trig_rate | ROI | dProfit | CI_date | p_date | ROI_CI_date | ElogW_f02 | maxDD | escape_prob |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HOLD | 78390 | 0 | 0.000 | -0.0473 | 0.0000 | - | - | - | -0.00096 | 1.0000 | 0.0000 |
| cash_full_tau02 | 78390 | 31216 | 0.398 | 0.0196 | 0.0358 | [0.0322, 0.0395] | 0.0010 | - | 0.00066 | 1.0000 | 1.0000 |
| cash_full_tau03 | 78390 | 29332 | 0.374 | 0.0179 | 0.0348 | [0.0314, 0.0382] | 0.0010 | - | 0.00062 | 1.0000 | 1.0000 |
| cash_full_tau05 | 78390 | 25661 | 0.327 | 0.0134 | 0.0324 | [0.0291, 0.0358] | 0.0010 | - | 0.00050 | 1.0000 | 1.0000 |
| hedge_kelly_tau02 | 78390 | 31216 | 0.398 | -0.0261 | 0.0100 | [0.0090, 0.0109] | 0.0010 | - | 0.00000 | 1.0000 | 0.0640 |
| hedge_kelly_tau03 | 78390 | 29332 | 0.374 | -0.0265 | 0.0098 | [0.0089, 0.0108] | 0.0010 | - | -0.00006 | 1.0000 | 0.0000 |
| hedge_kelly_tau05 | 78390 | 25661 | 0.327 | -0.0275 | 0.0094 | [0.0084, 0.0102] | 0.0010 | - | -0.00018 | 1.0000 | 0.0000 |
| hedge_fix50_tau03 | 78390 | 29332 | 0.374 | -0.0126 | 0.0174 | [0.0157, 0.0191] | 0.0010 | - | 0.00020 | 1.0000 | 1.0000 |
| cash_literal_tau05 | 78390 | 29384 | 0.375 | -0.1512 | -0.0555 | [-0.0590, -0.0520] | 0.0010 | - | -0.00329 | 1.0000 | 0.0000 |
| cash_literal_tau10 | 78390 | 19028 | 0.243 | -0.1245 | -0.0412 | [-0.0441, -0.0383] | 0.0010 | - | -0.00273 | 1.0000 | 0.0000 |
| cash_literal_tau20 | 78390 | 881 | 0.011 | -0.0523 | -0.0026 | [-0.0032, -0.0021] | 0.0010 | - | -0.00113 | 1.0000 | 0.0000 |
- Bankroll metrics use fixed-fraction staking (f=0.02 of bankroll per position): E[log(1+r)], chronological max drawdown, and $10->$1M escape probability via ET-date-block bootstrap paths (ruin <= $0.01; target $1M).

## 4. F3 Real-Ask Live Policy Panel (NBA pregame positions + real start-2H bid/ask)
- Trigger counts (all 3369 positions): {'cash_full_tau02': 991, 'cash_full_tau03': 861, 'cash_full_tau05': 649, 'hedge_kelly_tau02': 991, 'hedge_kelly_tau03': 861, 'hedge_kelly_tau05': 649, 'hedge_fix50_tau03': 861, 'cash_literal_tau05': 806, 'cash_literal_tau10': 362, 'cash_literal_tau20': 85}.
### subset `all`
| arm | n | n_trig | trig_rate | ROI | ROI_CI_gid | ROI_CI_date | p_gid | p_date | dProfit | dProfit_p_date | dLogW_f02 | ElogW_f02 | maxDD | escape_prob |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HOLD | 3369 | 0 | 0.000 | -0.0490 | - | - | - | - | 0.0000 | - | 0.00000 | -0.00088 | 0.9923 | 0.0000 |
| cash_full_tau02 | 3369 | 991 | 0.294 | -0.0611 | [-0.0968, -0.0249] | [-0.0956, -0.0263] | 0.9995 | 1.0000 | -0.0063 | 0.5197 | -0.00030 | -0.00118 | 0.9975 | 0.0000 |
| cash_full_tau03 | 3369 | 861 | 0.256 | -0.0591 | [-0.0938, -0.0235] | [-0.0902, -0.0257] | 0.9995 | 1.0000 | -0.0052 | 0.5277 | -0.00029 | -0.00116 | 0.9972 | 0.0000 |
| cash_full_tau05 | 3369 | 649 | 0.193 | -0.0588 | [-0.0896, -0.0255] | [-0.0886, -0.0288] | 0.9990 | 1.0000 | -0.0051 | 0.4998 | -0.00038 | -0.00125 | 0.9983 | 0.0000 |
| hedge_kelly_tau02 | 3369 | 991 | 0.294 | -0.0493 | [-0.0623, -0.0347] | [-0.0624, -0.0342] | 1.0000 | 1.0000 | -0.0012 | 0.7606 | -0.00074 | -0.00162 | 0.9991 | 0.0000 |
| hedge_kelly_tau03 | 3369 | 861 | 0.256 | -0.0491 | [-0.0626, -0.0346] | [-0.0620, -0.0343] | 1.0000 | 1.0000 | -0.0010 | 0.7456 | -0.00076 | -0.00164 | 0.9992 | 0.0000 |
| hedge_kelly_tau05 | 3369 | 649 | 0.193 | -0.0493 | [-0.0621, -0.0351] | [-0.0618, -0.0346] | 1.0000 | 1.0000 | -0.0010 | 0.7556 | -0.00079 | -0.00167 | 0.9993 | 0.0000 |
| hedge_fix50_tau03 | 3369 | 861 | 0.256 | -0.0502 | [-0.0665, -0.0331] | [-0.0660, -0.0335] | 1.0000 | 1.0000 | -0.0026 | 0.5667 | -0.00102 | -0.00189 | 0.9997 | 0.0000 |
| cash_literal_tau05 | 3369 | 806 | 0.239 | -0.0602 | [-0.0973, -0.0278] | [-0.0944, -0.0270] | 1.0000 | 1.0000 | -0.0058 | 0.5397 | -0.00028 | -0.00116 | 0.9917 | 0.0000 |
| cash_literal_tau10 | 3369 | 362 | 0.107 | -0.0498 | [-0.0758, -0.0278] | [-0.0729, -0.0248] | 1.0000 | 1.0000 | -0.0004 | 0.9965 | -0.00005 | -0.00093 | 0.9906 | 0.0000 |
| cash_literal_tau20 | 3369 | 85 | 0.025 | -0.0497 | [-0.0626, -0.0389] | [-0.0635, -0.0375] | 1.0000 | 1.0000 | -0.0004 | 0.9395 | -0.00001 | -0.00089 | 0.9918 | 0.0000 |
### subset `alt`
| arm | n | n_trig | trig_rate | ROI | ROI_CI_gid | ROI_CI_date | p_gid | p_date | dProfit | dProfit_p_date | dLogW_f02 | ElogW_f02 | maxDD | escape_prob |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HOLD | 3201 | 0 | 0.000 | -0.0490 | - | - | - | - | 0.0000 | - | 0.00000 | -0.00088 | 0.9923 | 0.0000 |
| cash_full_tau02 | 3201 | 932 | 0.291 | -0.0611 | [-0.0983, -0.0210] | [-0.0976, -0.0261] | 0.9985 | 0.9985 | -0.0063 | 0.5088 | -0.00031 | -0.00118 | 0.9975 | 0.0000 |
| cash_full_tau03 | 3201 | 810 | 0.253 | -0.0591 | [-0.0951, -0.0219] | [-0.0919, -0.0264] | 0.9990 | 1.0000 | -0.0052 | 0.5317 | -0.00029 | -0.00116 | 0.9972 | 0.0000 |
| cash_full_tau05 | 3201 | 607 | 0.190 | -0.0583 | [-0.0880, -0.0258] | [-0.0867, -0.0280] | 1.0000 | 1.0000 | -0.0049 | 0.5377 | -0.00038 | -0.00125 | 0.9983 | 0.0000 |
| hedge_kelly_tau02 | 3201 | 932 | 0.291 | -0.0488 | [-0.0616, -0.0342] | [-0.0609, -0.0340] | 1.0000 | 1.0000 | -0.0009 | 0.7726 | -0.00076 | -0.00162 | 0.9991 | 0.0000 |
| hedge_kelly_tau03 | 3201 | 810 | 0.253 | -0.0487 | [-0.0606, -0.0329] | [-0.0611, -0.0331] | 1.0000 | 1.0000 | -0.0008 | 0.8156 | -0.00078 | -0.00164 | 0.9992 | 0.0000 |
| hedge_kelly_tau05 | 3201 | 607 | 0.190 | -0.0488 | [-0.0614, -0.0349] | [-0.0610, -0.0340] | 1.0000 | 1.0000 | -0.0007 | 0.8256 | -0.00081 | -0.00167 | 0.9993 | 0.0000 |
| hedge_fix50_tau03 | 3201 | 810 | 0.253 | -0.0502 | [-0.0660, -0.0342] | [-0.0657, -0.0338] | 1.0000 | 1.0000 | -0.0026 | 0.5507 | -0.00105 | -0.00189 | 0.9997 | 0.0000 |
| cash_literal_tau05 | 3201 | 756 | 0.236 | -0.0599 | [-0.0953, -0.0253] | [-0.0941, -0.0232] | 1.0000 | 0.9995 | -0.0057 | 0.5527 | -0.00029 | -0.00116 | 0.9917 | 0.0000 |
| cash_literal_tau10 | 3201 | 339 | 0.106 | -0.0496 | [-0.0746, -0.0268] | [-0.0724, -0.0259] | 1.0000 | 0.9990 | -0.0003 | 0.9335 | -0.00005 | -0.00093 | 0.9906 | 0.0000 |
| cash_literal_tau20 | 3201 | 79 | 0.025 | -0.0499 | [-0.0633, -0.0393] | [-0.0630, -0.0374] | 1.0000 | 1.0000 | -0.0005 | 0.9245 | -0.00002 | -0.00089 | 0.9918 | 0.0000 |
### subset `main`
| arm | n | n_trig | trig_rate | ROI | ROI_CI_gid | ROI_CI_date | p_gid | p_date | dProfit | dProfit_p_date | dLogW_f02 | ElogW_f02 | maxDD | escape_prob |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HOLD | 168 | 0 | 0.000 | -0.0490 | - | - | - | - | 0.0000 | - | 0.00000 | -0.00088 | 0.9923 | 0.0000 |
| cash_full_tau02 | 168 | 59 | 0.351 | -0.0605 | [-0.1185, 0.0032] | [-0.1081, 0.0127] | 0.9665 | 0.9545 | -0.0060 | 0.7196 | -0.00017 | -0.00118 | 0.9975 | 0.0000 |
| cash_full_tau03 | 168 | 51 | 0.304 | -0.0592 | [-0.1169, 0.0035] | [-0.0985, 0.0009] | 0.9660 | 0.9735 | -0.0054 | 0.7426 | -0.00016 | -0.00116 | 0.9972 | 0.0000 |
| cash_full_tau05 | 168 | 42 | 0.250 | -0.0678 | [-0.1189, -0.0095] | [-0.1115, -0.0115] | 0.9855 | 0.9915 | -0.0099 | 0.4578 | -0.00033 | -0.00125 | 0.9983 | 0.0000 |
| hedge_kelly_tau02 | 168 | 59 | 0.351 | -0.0574 | [-0.0741, -0.0378] | [-0.0733, -0.0369] | 1.0000 | 0.9995 | -0.0058 | 0.2689 | -0.00043 | -0.00162 | 0.9991 | 0.0000 |
| hedge_kelly_tau03 | 168 | 51 | 0.304 | -0.0573 | [-0.0737, -0.0392] | [-0.0731, -0.0344] | 1.0000 | 1.0000 | -0.0056 | 0.2899 | -0.00043 | -0.00164 | 0.9992 | 0.0000 |
| hedge_kelly_tau05 | 168 | 42 | 0.250 | -0.0580 | [-0.0745, -0.0403] | [-0.0755, -0.0372] | 1.0000 | 1.0000 | -0.0059 | 0.2529 | -0.00045 | -0.00167 | 0.9993 | 0.0000 |
| hedge_fix50_tau03 | 168 | 51 | 0.304 | -0.0502 | [-0.0776, -0.0217] | [-0.0691, -0.0228] | 0.9990 | 0.9990 | -0.0027 | 0.6767 | -0.00031 | -0.00189 | 0.9997 | 0.0000 |
| cash_literal_tau05 | 168 | 50 | 0.298 | -0.0652 | [-0.1286, -0.0063] | [-0.1352, -0.0140] | 0.9880 | 0.9960 | -0.0085 | 0.5697 | -0.00027 | -0.00116 | 0.9917 | 0.0000 |
| cash_literal_tau10 | 168 | 23 | 0.137 | -0.0530 | [-0.0995, -0.0098] | [-0.0973, -0.0193] | 0.9910 | 0.9985 | -0.0021 | 0.8336 | -0.00006 | -0.00093 | 0.9906 | 0.0000 |
| cash_literal_tau20 | 168 | 6 | 0.036 | -0.0457 | [-0.0690, -0.0271] | [-0.0722, -0.0241] | 1.0000 | 1.0000 | 0.0017 | 0.7266 | 0.00009 | -0.00089 | 0.9918 | 0.0000 |
### subset `favorite`
| arm | n | n_trig | trig_rate | ROI | ROI_CI_gid | ROI_CI_date | p_gid | p_date | dProfit | dProfit_p_date | dLogW_f02 | ElogW_f02 | maxDD | escape_prob |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HOLD | 1674 | 0 | 0.000 | -0.0722 | - | - | - | - | 0.0000 | - | 0.00000 | -0.00088 | 0.9923 | 0.0000 |
| cash_full_tau02 | 1674 | 531 | 0.317 | -0.0707 | [-0.1301, -0.0149] | [-0.1305, -0.0062] | 0.9940 | 0.9815 | 0.0011 | 0.8836 | 0.00009 | -0.00118 | 0.9975 | 0.0000 |
| cash_full_tau03 | 1674 | 432 | 0.258 | -0.0677 | [-0.1298, -0.0109] | [-0.1318, -0.0036] | 0.9910 | 0.9810 | 0.0033 | 0.6397 | 0.00015 | -0.00116 | 0.9972 | 0.0000 |
| cash_full_tau05 | 1674 | 300 | 0.179 | -0.0669 | [-0.1283, -0.0089] | [-0.1309, 0.0001] | 0.9880 | 0.9745 | 0.0039 | 0.6357 | 0.00013 | -0.00125 | 0.9983 | 0.0000 |
| hedge_kelly_tau02 | 1674 | 531 | 0.317 | -0.0696 | [-0.1280, -0.0151] | [-0.1346, -0.0046] | 0.9930 | 0.9795 | 0.0010 | 0.7986 | -0.00001 | -0.00162 | 0.9991 | 0.0000 |
| hedge_kelly_tau03 | 1674 | 432 | 0.258 | -0.0692 | [-0.1233, -0.0150] | [-0.1328, -0.0026] | 0.9950 | 0.9785 | 0.0014 | 0.7266 | 0.00000 | -0.00164 | 0.9992 | 0.0000 |
| hedge_kelly_tau05 | 1674 | 300 | 0.179 | -0.0688 | [-0.1238, -0.0146] | [-0.1368, -0.0068] | 0.9940 | 0.9820 | 0.0018 | 0.6757 | 0.00001 | -0.00167 | 0.9993 | 0.0000 |
| hedge_fix50_tau03 | 1674 | 432 | 0.258 | -0.0678 | [-0.1230, -0.0158] | [-0.1267, -0.0052] | 0.9940 | 0.9805 | 0.0017 | 0.6457 | 0.00005 | -0.00189 | 0.9997 | 0.0000 |
| cash_literal_tau05 | 1674 | 403 | 0.241 | -0.0709 | [-0.1207, -0.0213] | [-0.1380, -0.0125] | 0.9995 | 0.9870 | 0.0010 | 0.9065 | 0.00006 | -0.00116 | 0.9917 | 0.0000 |
| cash_literal_tau10 | 1674 | 241 | 0.144 | -0.0664 | [-0.1197, -0.0152] | [-0.1348, 0.0008] | 0.9965 | 0.9735 | 0.0043 | 0.6077 | 0.00013 | -0.00093 | 0.9906 | 0.0000 |
| cash_literal_tau20 | 1674 | 57 | 0.034 | -0.0723 | [-0.1295, -0.0207] | [-0.1408, -0.0074] | 0.9960 | 0.9875 | -0.0001 | 0.9405 | 0.00001 | -0.00089 | 0.9918 | 0.0000 |
### subset `underdog`
| arm | n | n_trig | trig_rate | ROI | ROI_CI_gid | ROI_CI_date | p_gid | p_date | dProfit | dProfit_p_date | dLogW_f02 | ElogW_f02 | maxDD | escape_prob |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HOLD | 1695 | 0 | 0.000 | 0.0059 | - | - | - | - | 0.0000 | - | 0.00000 | -0.00088 | 0.9923 | 0.0000 |
| cash_full_tau02 | 1695 | 460 | 0.271 | -0.0383 | [-0.1450, 0.0725] | [-0.1807, 0.1132] | 0.7261 | 0.7211 | -0.0136 | 0.3278 | -0.00068 | -0.00118 | 0.9975 | 0.0000 |
| cash_full_tau03 | 1695 | 429 | 0.253 | -0.0386 | [-0.1482, 0.0726] | [-0.1830, 0.1003] | 0.7506 | 0.6922 | -0.0137 | 0.3069 | -0.00071 | -0.00116 | 0.9972 | 0.0000 |
| cash_full_tau05 | 1695 | 349 | 0.206 | -0.0397 | [-0.1560, 0.0725] | [-0.1839, 0.1095] | 0.7391 | 0.6767 | -0.0140 | 0.2379 | -0.00088 | -0.00125 | 0.9983 | 0.0000 |
| hedge_kelly_tau02 | 1695 | 460 | 0.271 | -0.0046 | [-0.1135, 0.1141] | [-0.1449, 0.1372] | 0.5367 | 0.4963 | -0.0034 | 0.5127 | -0.00147 | -0.00162 | 0.9991 | 0.0000 |
| hedge_kelly_tau03 | 1695 | 429 | 0.253 | -0.0048 | [-0.1125, 0.1101] | [-0.1447, 0.1357] | 0.5202 | 0.5028 | -0.0034 | 0.5197 | -0.00152 | -0.00164 | 0.9992 | 0.0000 |
| hedge_kelly_tau05 | 1695 | 349 | 0.206 | -0.0058 | [-0.1221, 0.1067] | [-0.1437, 0.1385] | 0.5387 | 0.5202 | -0.0037 | 0.4488 | -0.00158 | -0.00167 | 0.9993 | 0.0000 |
| hedge_fix50_tau03 | 1695 | 429 | 0.253 | -0.0138 | [-0.1135, 0.0840] | [-0.1343, 0.1109] | 0.6097 | 0.5722 | -0.0069 | 0.3238 | -0.00207 | -0.00189 | 0.9997 | 0.0000 |
| cash_literal_tau05 | 1695 | 403 | 0.238 | -0.0348 | [-0.1657, 0.1079] | [-0.1860, 0.1220] | 0.6922 | 0.6627 | -0.0126 | 0.0510 | -0.00062 | -0.00116 | 0.9917 | 0.0000 |
| cash_literal_tau10 | 1695 | 121 | 0.071 | -0.0103 | [-0.1468, 0.1279] | [-0.1754, 0.1553] | 0.5692 | 0.5402 | -0.0050 | 0.2839 | -0.00023 | -0.00093 | 0.9906 | 0.0000 |
| cash_literal_tau20 | 1695 | 28 | 0.017 | 0.0038 | [-0.1261, 0.1373] | [-0.1399, 0.1615] | 0.4868 | 0.4433 | -0.0006 | 0.9435 | -0.00004 | -0.00089 | 0.9918 | 0.0000 |
- Policy trigger: fee-adjusted certainty-equivalent edge on the opposite side `p_2H(opp) - live_ask(opp) - fee_taker(live_ask(opp)) >= tau`, equivalent to `live_bid(held) - fee_taker(live_bid(held)) - p_2H(held) >= tau`. `cash_literal_*` is the opposite-sign sensitivity variant.
- ROI denominator: entry capital for HOLD/CASH; entry + hedge capital for HEDGE. CIs are paired ET-date-block / gid cluster bootstrap (B=2000).

## 5. Maker Fill-Conditional Simulation & Adverse Selection (shadow_sim.parquet; diagnostic only)
| sel | policy | n | n_fill | games | dates | fill_rate | y_all | y_fill | adv_vs_all | roi_fill | CI_date | p_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all | bid | 1729 | 197 | 265 | 10 | 0.1139 | 0.5095 | 0.4721 | -0.0375 | -0.0105 | [-0.2057, 0.2560] | 1.0000 |
| all | bid1c | 1729 | 369 | 265 | 10 | 0.2134 | 0.5095 | 0.4580 | -0.0515 | -0.0333 | [-0.1788, 0.1289] | 1.0000 |
| alt | bid | 1605 | 161 | 262 | 10 | 0.1003 | 0.5103 | 0.4969 | -0.0134 | 0.0627 | [-0.1419, 0.3491] | 0.5767 |
| alt | bid1c | 1605 | 328 | 262 | 10 | 0.2044 | 0.5103 | 0.4726 | -0.0377 | 0.0091 | [-0.1310, 0.1785] | 0.8396 |
| alt_pos_ev | bid | 104 | 3 | 68 | 10 | 0.0289 | 0.6539 | 1.0000 | 0.3462 | 0.3158 | [0.2658, 0.4286] | 0.0011 |
| alt_pos_ev | bid1c | 104 | 9 | 68 | 10 | 0.0865 | 0.6539 | 0.8889 | 0.2350 | 0.1799 | [0.0204, 0.2165] | 0.0480 |
- Shadow ET dates=10 (<15), so maker cells are diagnostic only; strict min ask <= L crossing prices `E[y | ask_crosses_bid_pretip]` adverse selection.

## 6. Frozen Evaluation, Blind Recompute & Verification
- frozen_evaluator exit=0; status=ok; preds_rows=861; blind_recompute exit=0; result=PROMOTE_OK.
- Frozen metrics (primary F3 cash_full_tau03 action legs): n=861, hit_rate=0.29036, brier_model=0.18182, brier_market=0.16189, log_loss=0.54107, roi_post_fee=-0.01522, roi_one_contract_post_fee=-0.06598.
- verify_study_evidence exit=0 result=PASS.

## 7. Limitations & Next Testable Mechanism
- The formal F3 live policy panel is NBA totals at the earliest period-3 snapshot (start of 2H, 1H box complete), 89 events over 15 ET dates; NCAAB live quotes cover only 11 ET dates at 30-min cadence and period-3 forward rows cover 3 PT dates, so NCAAB live cash-out economics are not gate-eligible yet.
- Historical F1/F2 policy economics use a simulated live market proxy (B1_NAIVE + 2c spread); real in-game Kalshi quotes exist only for Dec-2026 F3.
- Next testable mechanism: build a 15+ ET-date NCAAB 2H live quote panel by aligning the 30-min NCAAB capture quotes to capture state transitions (halftime/2H start), then test whether HALF_REGIME_FULL exit edges beat the live ask on NCAAB alt totals.

## 8. Artifacts
- Script: `research/freebuff_runs/fbq508_fbq470_c2_halftime_conditional_cashout_hedge_log_wealth.py`
- JSON: `research/freebuff_runs/fbq508_fbq470_c2_halftime_conditional_cashout_hedge_log_wealth.json`
- Report: `research/freebuff_runs/fbq508_fbq470_c2_halftime_conditional_cashout_hedge_log_wealth.md`
- Temp prediction dumps deleted after frozen/blind; only compact JSON/MD/script remain.
