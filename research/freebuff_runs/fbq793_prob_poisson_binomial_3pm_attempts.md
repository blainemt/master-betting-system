# FBQ-793: Poisson-binomial three-pointers made (3PM) attempt-level make probabilities

**Generated:** 2026-12-27T08:47:21.897780+00:00 | **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research only. Read-only inputs; zero SQLite writes; zero bets/APIs/live wiring; no maker-ROI claim.

## 1. Objective & Hypothesis
- **Hypothesis:** Model 3PM as a Poisson-binomial over predicted attempts, with per-attempt make probability driven by shot diet and opponent perimeter defense, gives better 3PM rung tails than NB2 or a single-p binomial.
- **Strongest counterargument first:** attempt-level shot-diet heterogeneity may be too small to move rung probabilities, and player conversion/diet/defender information is already priced in the real-vig close (B1_market_close) and Kalshi mid. Box-score seasons 2023-24/2024-25 have no shot-level PBP, so attempt-level heterogeneity is only directly observable in 2025-26/F3 PBP. Any gain in F1/F2 can be overfitting; primary tests therefore compare PB against both single-p binomial and direct NB2, and against real-vig market close / Kalshi mid with clustered CIs and BH/Holm multiplicity.

## 2. Data & Guardrails
- **Historical panel:** `fs_nba_base.parquet` stat=tpm, real-vig `consensus_main` basis (nv_over=fair, po=ask); raw tpm rows=17255, eligible=17028, seasons={'2023-24': 5715, '2024-25': 5863, '2025-26': 5450}, dates=2023-10-24..2026-04-12; Nov28-29 excluded=182; DNP excluded=0; spread>0.05 excluded=45; translated_main_fair rows used=0.
- **Box panel:** `fbq491_work/box_all.pkl` (exported to parquet input) played player-games=89048, games=4146, seasons={'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 9943}, date=2023-10-24..2026-12-23; box feature merge hist=1.0000.
- **PBP shot detail:** 2025-26 `summary_slim` + 2026-27 `raw/summary`; files parsed=0, player-games=27225, 3PA parsed=110058.0, corner-3PA parsed=23036.0; season player-games 2025-26=21213, 2026-27=6012. PBP candidates are INCONCLUSIVE on fixed F1/F2 (no PBP before 2025-26) and are tested on a strict within-2025-26 chronological WF and F3 frozen prior-season fit.
- **F3 Dec-2026 Kalshi:** `f3_audit.parquet` KXNBA3PT joined to quote_time_log snapshots/results; eligible sides=6070, tickers=3036, ET dates=15 (gate>=15: True), games=89; dates=['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22']; player-meta match=1.000, box match=1.000, unmatched/DNP excluded=0, scalar excluded=0; results.jsonl Dec-2026 rows=0 over 0 settled dates (scalar=0).
- **Guardrails:** ET slate dates; Nov 28-29 excluded; DNP excluded; exact taker fee `ceil(7*p*(1-p))/100`; taker-only real-ask ROI in 20-85c (35-70c target band also reported); no translated_main_fair zero-vig rows; no maker-ROI claim; no SQLite opened/written; no live/model/API/secrets/bets.

## 3. Method
- **Attempts model:** K=3PA ~ NB2 with log link and offset log(prior-5-game minutes); causal features: prior 10-game 3PA/min, prior 10-game 3PA, starter rate, team pace, rest/b2b (all strictly lagged). PMF over k=0..20 mixed over rungs.
- **Per-attempt make probability:** binomial logistic regression of 3PM on 3PA (attempt-level likelihood) using empirical-Bayes prior 3P% (career and prior-10, shrunk to causal league mean), 3PA shot-diet share, prior minutes, opponent prior-10 3P% allowed (EB shrunk), team pace, rest/b2b.
- **Poisson-binomial:** attempt-level probabilities are two shot-quality types p_good/p_hard preserving the weighted mean p_att, with good-shot share q. Box-only folds use q=0.5 and fit heterogeneity delta by train-set likelihood grid; PBP folds use q=player prior-PBP good-shot share (assisted or corner) and delta from prior PBP shot-type conversion (assisted/corner vs other). For each k, the Poisson-binomial PMF is obtained by exact convolution of k Bernoulli probabilities and mixed over the NB2 attempts distribution.
- **Baselines:** `BIN_SINGLE` = same attempts distribution + single p (delta=0); `NB2_DIRECT` = direct NB2 regression on 3PM with causal features; `NB2_PARENT` = market-anchored NB2 count model (line + real-vig/Kalshi mid anchored, parent-768 style); `B1_market_close` = real-vig consensus fair; `Kalshi mid` = F3 side mid.
- **Splits:** F1 2023-24 -> 2024-25; F2 2023-24+2024-25 -> 2025-26; F3 frozen 2023-24..2025-26 -> Dec-2026 (zero refit). Secondary PBP folds: PBP_WF2526 (2025-26 train<=2026-01-31 -> test>2026-01-31) and F3_PBP (2025-26 frozen -> F3). B=2000 gid/date clustered bootstrap; BH and Holm corrections; exact ceil fees.

## 4. Fold Sizes & Fit Diagnostics
| fold | train seasons | n train box | n train prop | n test | test dates | test games | gid overlap |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | 2023-24 | 25975 | 5715 | 5863 | 160 | 434 | 0 |
| F2 | 2023-24,2024-25 | 52001 | 11578 | 5450 | 159 | 428 | 0 |
| F3 | 2023-24,2024-25,2025-26 | 78174 | 17028 | 6070 | 15 | 89 | 0 |
| PBP_WF2526 | 2025-26 | 15780 | 3415 | 2035 | 64 | 176 | 0 |
| F3_PBP | 2025-26 | 26565 | 5450 | 6070 | 15 | 89 | 0 |

| fold | model | r_attempt | mu_attempt_test | p_att_test | delta | r_nb2 | n |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | PB_ATT | 13.1639 | 4.6149 | 0.3633 | 0.7500 | n/a | 5863 |
| F1 | BIN_SINGLE | 13.1639 | 4.6149 | 0.3633 | 0.0000 | n/a | 5863 |
| F1 | NB2_DIRECT | 13.1639 | 4.6149 | n/a | n/a | 6.7718 | 5863 |
| F1 | NB2_PARENT | n/a | n/a | n/a | n/a | n/a | 5863 |
| F2 | PB_ATT | 14.0940 | 4.6252 | 0.3587 | 0.5000 | n/a | 5450 |
| F2 | BIN_SINGLE | 14.0940 | 4.6252 | 0.3587 | 0.0000 | n/a | 5450 |
| F2 | NB2_DIRECT | 14.0940 | 4.6252 | n/a | n/a | 6.7825 | 5450 |
| F2 | NB2_PARENT | n/a | n/a | n/a | n/a | n/a | 5450 |
| F3 | PB_ATT | 14.0367 | 5.2336 | 0.3618 | 0.5000 | n/a | 6070 |
| F3 | BIN_SINGLE | 14.0367 | 5.2336 | 0.3618 | 0.0000 | n/a | 6070 |
| F3 | NB2_DIRECT | 14.0367 | 5.2336 | n/a | n/a | 6.6136 | 6070 |
| F3 | NB2_PARENT | n/a | n/a | n/a | n/a | n/a | 6070 |
| PBP_WF2526 | PB_ATT | 15.5214 | 4.6268 | 0.3583 | 0.2500 | n/a | 2035 |
| PBP_WF2526 | BIN_SINGLE | 15.5214 | 4.6268 | 0.3583 | 0.0000 | n/a | 2035 |
| PBP_WF2526 | NB2_DIRECT | 15.5214 | 4.6268 | n/a | n/a | 6.6463 | 2035 |
| PBP_WF2526 | PB_PBP_SHOTDIET | 15.5214 | 4.6268 | 0.3588 | 1.0000 | n/a | 2035 |
| F3_PBP | BIN_SINGLE | 13.9222 | 5.1658 | 0.3612 | 0.0000 | n/a | 6070 |
| F3_PBP | NB2_DIRECT | 13.9222 | 5.1658 | n/a | n/a | 6.3317 | 6070 |
| F3_PBP | PB_ATT_2526 | 13.9222 | 5.1658 | 0.3612 | 0.3500 | n/a | 6070 |
| F3_PBP | PB_PBP_SHOTDIET | 13.9222 | 5.1658 | 0.3620 | 1.0000 | n/a | 6070 |

## 5. OOS Results vs Market Baselines & Structural Baselines
| fold | model | baseline | metric | n | model loss | baseline loss | delta | CI_gid delta | CI_date delta | q_BH(global) | beat |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|---|
| F1 | PB_ATT | BIN_SINGLE | brier | 5863 | 0.2471 | 0.2472 | -0.0001 | [-0.0003, 0.0001] | [-0.0003, 0.0001] | 1.0000 | False |
| F1 | PB_ATT | BIN_SINGLE | logloss | 5863 | 0.6889 | 0.6891 | -0.0002 | [-0.0006, 0.0001] | [-0.0007, 0.0002] | 1.0000 | False |
| F1 | PB_ATT | NB2_DIRECT | brier | 5863 | 0.2471 | 0.2461 | 0.0010 | [0.0006, 0.0014] | [0.0006, 0.0014] | 1.0000 | False |
| F1 | PB_ATT | NB2_DIRECT | logloss | 5863 | 0.6889 | 0.6867 | 0.0022 | [0.0014, 0.0030] | [0.0014, 0.0030] | 1.0000 | False |
| F1 | PB_ATT | B1_market_close | brier | 5863 | 0.2471 | 0.2382 | 0.0089 | [0.0065, 0.0112] | [0.0066, 0.0113] | 1.0000 | False |
| F1 | PB_ATT | B1_market_close | logloss | 5863 | 0.6889 | 0.6687 | 0.0202 | [0.0147, 0.0255] | [0.0146, 0.0257] | 1.0000 | False |
| F1 | BIN_SINGLE | B1_market_close | brier | 5863 | 0.2472 | 0.2382 | 0.0090 | [0.0065, 0.0114] | [0.0067, 0.0114] | 1.0000 | False |
| F1 | BIN_SINGLE | B1_market_close | logloss | 5863 | 0.6891 | 0.6687 | 0.0204 | [0.0153, 0.0255] | [0.0152, 0.0266] | 1.0000 | False |
| F1 | NB2_DIRECT | B1_market_close | brier | 5863 | 0.2461 | 0.2382 | 0.0079 | [0.0055, 0.0102] | [0.0056, 0.0102] | 1.0000 | False |
| F1 | NB2_DIRECT | B1_market_close | logloss | 5863 | 0.6867 | 0.6687 | 0.0180 | [0.0130, 0.0234] | [0.0125, 0.0237] | 1.0000 | False |
| F1 | NB2_PARENT | B1_market_close | brier | 5863 | 0.2382 | 0.2382 | -0.0000 | [-0.0006, 0.0006] | [-0.0006, 0.0006] | 1.0000 | False |
| F1 | NB2_PARENT | B1_market_close | logloss | 5863 | 0.6687 | 0.6687 | -0.0000 | [-0.0012, 0.0011] | [-0.0013, 0.0013] | 1.0000 | False |
| F1 | PB_ATT | NB2_PARENT | brier | 5863 | 0.2471 | 0.2382 | 0.0089 | [0.0066, 0.0111] | [0.0064, 0.0114] | 1.0000 | False |
| F1 | PB_ATT | NB2_PARENT | logloss | 5863 | 0.6889 | 0.6687 | 0.0202 | [0.0149, 0.0258] | [0.0149, 0.0262] | 1.0000 | False |
| F2 | PB_ATT | BIN_SINGLE | brier | 5450 | 0.2464 | 0.2465 | -0.0000 | [-0.0002, 0.0001] | [-0.0002, 0.0001] | 1.0000 | False |
| F2 | PB_ATT | BIN_SINGLE | logloss | 5450 | 0.6874 | 0.6874 | -0.0001 | [-0.0003, 0.0003] | [-0.0003, 0.0003] | 1.0000 | False |
| F2 | PB_ATT | NB2_DIRECT | brier | 5450 | 0.2464 | 0.2454 | 0.0010 | [0.0006, 0.0014] | [0.0006, 0.0014] | 1.0000 | False |
| F2 | PB_ATT | NB2_DIRECT | logloss | 5450 | 0.6874 | 0.6851 | 0.0023 | [0.0014, 0.0032] | [0.0013, 0.0032] | 1.0000 | False |
| F2 | PB_ATT | B1_market_close | brier | 5450 | 0.2464 | 0.2404 | 0.0060 | [0.0036, 0.0084] | [0.0033, 0.0086] | 1.0000 | False |
| F2 | PB_ATT | B1_market_close | logloss | 5450 | 0.6874 | 0.6736 | 0.0138 | [0.0090, 0.0191] | [0.0083, 0.0194] | 1.0000 | False |
| F2 | BIN_SINGLE | B1_market_close | brier | 5450 | 0.2465 | 0.2404 | 0.0061 | [0.0037, 0.0085] | [0.0035, 0.0087] | 1.0000 | False |
| F2 | BIN_SINGLE | B1_market_close | logloss | 5450 | 0.6874 | 0.6736 | 0.0138 | [0.0086, 0.0189] | [0.0084, 0.0199] | 1.0000 | False |
| F2 | NB2_DIRECT | B1_market_close | brier | 5450 | 0.2454 | 0.2404 | 0.0050 | [0.0027, 0.0074] | [0.0026, 0.0074] | 1.0000 | False |
| F2 | NB2_DIRECT | B1_market_close | logloss | 5450 | 0.6851 | 0.6736 | 0.0115 | [0.0064, 0.0163] | [0.0062, 0.0171] | 1.0000 | False |
| F2 | NB2_PARENT | B1_market_close | brier | 5450 | 0.2399 | 0.2404 | -0.0005 | [-0.0011, 0.0002] | [-0.0011, 0.0001] | 1.0000 | False |
| F2 | NB2_PARENT | B1_market_close | logloss | 5450 | 0.6727 | 0.6736 | -0.0010 | [-0.0022, 0.0003] | [-0.0022, 0.0003] | 1.0000 | False |
| F2 | PB_ATT | NB2_PARENT | brier | 5450 | 0.2464 | 0.2399 | 0.0065 | [0.0042, 0.0087] | [0.0040, 0.0090] | 1.0000 | False |
| F2 | PB_ATT | NB2_PARENT | logloss | 5450 | 0.6874 | 0.6727 | 0.0147 | [0.0097, 0.0200] | [0.0091, 0.0203] | 1.0000 | False |
| F3 | PB_ATT | BIN_SINGLE | brier | 6070 | 0.1361 | 0.1361 | 0.0000 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 1.0000 | False |
| F3 | PB_ATT | BIN_SINGLE | logloss | 6070 | 0.4353 | 0.4352 | 0.0001 | [-0.0001, 0.0003] | [-0.0001, 0.0003] | 1.0000 | False |
| F3 | PB_ATT | NB2_DIRECT | brier | 6070 | 0.1361 | 0.1360 | 0.0001 | [-0.0004, 0.0006] | [-0.0005, 0.0009] | 1.0000 | False |
| F3 | PB_ATT | NB2_DIRECT | logloss | 6070 | 0.4353 | 0.4350 | 0.0003 | [-0.0018, 0.0023] | [-0.0021, 0.0030] | 1.0000 | False |
| F3 | PB_ATT | market_mid | brier | 6070 | 0.1361 | 0.1337 | 0.0024 | [0.0008, 0.0042] | [0.0011, 0.0037] | 1.0000 | False |
| F3 | PB_ATT | market_mid | logloss | 6070 | 0.4353 | 0.4274 | 0.0079 | [0.0023, 0.0144] | [0.0032, 0.0122] | 1.0000 | False |
| F3 | BIN_SINGLE | market_mid | brier | 6070 | 0.1361 | 0.1337 | 0.0024 | [0.0007, 0.0041] | [0.0011, 0.0037] | 1.0000 | False |
| F3 | BIN_SINGLE | market_mid | logloss | 6070 | 0.4352 | 0.4274 | 0.0078 | [0.0022, 0.0133] | [0.0032, 0.0122] | 1.0000 | False |
| F3 | NB2_DIRECT | market_mid | brier | 6070 | 0.1360 | 0.1337 | 0.0023 | [0.0006, 0.0040] | [0.0011, 0.0034] | 1.0000 | False |
| F3 | NB2_DIRECT | market_mid | logloss | 6070 | 0.4350 | 0.4274 | 0.0076 | [0.0023, 0.0134] | [0.0037, 0.0114] | 1.0000 | False |
| F3 | NB2_PARENT | market_mid | brier | 6070 | 0.1343 | 0.1337 | 0.0006 | [0.0001, 0.0011] | [0.0001, 0.0011] | 1.0000 | False |
| F3 | NB2_PARENT | market_mid | logloss | 6070 | 0.4293 | 0.4274 | 0.0019 | [0.0003, 0.0035] | [0.0001, 0.0034] | 1.0000 | False |
| F3 | PB_ATT | NB2_PARENT | brier | 6070 | 0.1361 | 0.1343 | 0.0018 | [0.0001, 0.0036] | [0.0005, 0.0033] | 1.0000 | False |
| F3 | PB_ATT | NB2_PARENT | logloss | 6070 | 0.4353 | 0.4293 | 0.0060 | [0.0002, 0.0118] | [0.0018, 0.0110] | 1.0000 | False |
| PBP_WF2526 | PB_PBP_SHOTDIET | B1_market_close | brier | 2035 | 0.2484 | 0.2408 | 0.0076 | [0.0036, 0.0115] | [0.0031, 0.0117] | 1.0000 | False |
| PBP_WF2526 | PB_PBP_SHOTDIET | B1_market_close | logloss | 2035 | 0.6930 | 0.6746 | 0.0184 | [0.0090, 0.0279] | [0.0086, 0.0286] | 1.0000 | False |
| PBP_WF2526 | PB_PBP_SHOTDIET | BIN_SINGLE | brier | 2035 | 0.2484 | 0.2480 | 0.0004 | [-0.0001, 0.0008] | [-0.0001, 0.0008] | 1.0000 | False |
| PBP_WF2526 | PB_PBP_SHOTDIET | BIN_SINGLE | logloss | 2035 | 0.6930 | 0.6920 | 0.0010 | [0.0000, 0.0020] | [0.0000, 0.0020] | 1.0000 | False |
| PBP_WF2526 | PB_PBP_SHOTDIET | NB2_DIRECT | brier | 2035 | 0.2484 | 0.2473 | 0.0011 | [-0.0001, 0.0022] | [-0.0002, 0.0022] | 1.0000 | False |
| PBP_WF2526 | PB_PBP_SHOTDIET | NB2_DIRECT | logloss | 2035 | 0.6930 | 0.6904 | 0.0026 | [0.0002, 0.0050] | [0.0002, 0.0051] | 1.0000 | False |
| PBP_WF2526 | PB_PBP_SHOTDIET | PB_ATT | brier | 2035 | 0.2484 | 0.2480 | 0.0004 | [-0.0001, 0.0008] | [-0.0001, 0.0008] | 1.0000 | False |
| PBP_WF2526 | PB_PBP_SHOTDIET | PB_ATT | logloss | 2035 | 0.6930 | 0.6920 | 0.0010 | [-0.0000, 0.0020] | [0.0000, 0.0020] | 1.0000 | False |
| PBP_WF2526 | PB_ATT | B1_market_close | brier | 2035 | 0.2480 | 0.2408 | 0.0072 | [0.0031, 0.0114] | [0.0030, 0.0117] | 1.0000 | False |
| PBP_WF2526 | PB_ATT | B1_market_close | logloss | 2035 | 0.6920 | 0.6746 | 0.0174 | [0.0081, 0.0266] | [0.0080, 0.0271] | 1.0000 | False |
| PBP_WF2526 | BIN_SINGLE | B1_market_close | brier | 2035 | 0.2480 | 0.2408 | 0.0072 | [0.0031, 0.0111] | [0.0030, 0.0116] | 1.0000 | False |
| PBP_WF2526 | BIN_SINGLE | B1_market_close | logloss | 2035 | 0.6920 | 0.6746 | 0.0174 | [0.0083, 0.0265] | [0.0083, 0.0267] | 1.0000 | False |
| PBP_WF2526 | NB2_DIRECT | B1_market_close | brier | 2035 | 0.2473 | 0.2408 | 0.0065 | [0.0026, 0.0105] | [0.0023, 0.0105] | 1.0000 | False |
| PBP_WF2526 | NB2_DIRECT | B1_market_close | logloss | 2035 | 0.6904 | 0.6746 | 0.0158 | [0.0068, 0.0246] | [0.0071, 0.0249] | 1.0000 | False |
| F3_PBP | PB_PBP_SHOTDIET | market_mid | brier | 6070 | 0.1363 | 0.1337 | 0.0026 | [0.0008, 0.0043] | [0.0011, 0.0040] | 1.0000 | False |
| F3_PBP | PB_PBP_SHOTDIET | market_mid | logloss | 6070 | 0.4359 | 0.4274 | 0.0085 | [0.0028, 0.0144] | [0.0034, 0.0132] | 1.0000 | False |
| F3_PBP | PB_PBP_SHOTDIET | BIN_SINGLE | brier | 6070 | 0.1363 | 0.1360 | 0.0002 | [-0.0000, 0.0005] | [-0.0000, 0.0004] | 1.0000 | False |
| F3_PBP | PB_PBP_SHOTDIET | BIN_SINGLE | logloss | 6070 | 0.4359 | 0.4351 | 0.0008 | [-0.0000, 0.0017] | [-0.0001, 0.0016] | 1.0000 | False |
| F3_PBP | PB_PBP_SHOTDIET | NB2_DIRECT | brier | 6070 | 0.1363 | 0.1359 | 0.0003 | [-0.0004, 0.0010] | [-0.0006, 0.0014] | 1.0000 | False |
| F3_PBP | PB_PBP_SHOTDIET | NB2_DIRECT | logloss | 6070 | 0.4359 | 0.4345 | 0.0014 | [-0.0013, 0.0043] | [-0.0026, 0.0054] | 1.0000 | False |
| F3_PBP | PB_PBP_SHOTDIET | PB_ATT_2526 | brier | 6070 | 0.1363 | 0.1361 | 0.0002 | [-0.0001, 0.0004] | [-0.0001, 0.0004] | 1.0000 | False |
| F3_PBP | PB_PBP_SHOTDIET | PB_ATT_2526 | logloss | 6070 | 0.4359 | 0.4351 | 0.0008 | [-0.0001, 0.0016] | [-0.0001, 0.0014] | 1.0000 | False |
| F3_PBP | PB_ATT_2526 | market_mid | brier | 6070 | 0.1361 | 0.1337 | 0.0024 | [0.0007, 0.0041] | [0.0012, 0.0036] | 1.0000 | False |
| F3_PBP | PB_ATT_2526 | market_mid | logloss | 6070 | 0.4351 | 0.4274 | 0.0077 | [0.0020, 0.0139] | [0.0034, 0.0120] | 1.0000 | False |
| F3_PBP | BIN_SINGLE | market_mid | brier | 6070 | 0.1360 | 0.1337 | 0.0024 | [0.0006, 0.0041] | [0.0011, 0.0036] | 1.0000 | False |
| F3_PBP | BIN_SINGLE | market_mid | logloss | 6070 | 0.4351 | 0.4274 | 0.0076 | [0.0023, 0.0135] | [0.0034, 0.0117] | 1.0000 | False |
| F3_PBP | NB2_DIRECT | market_mid | brier | 6070 | 0.1359 | 0.1337 | 0.0022 | [0.0005, 0.0039] | [0.0011, 0.0034] | 1.0000 | False |
| F3_PBP | NB2_DIRECT | market_mid | logloss | 6070 | 0.4345 | 0.4274 | 0.0071 | [0.0016, 0.0126] | [0.0035, 0.0105] | 1.0000 | False |

## 6. Fee-Adjusted Taker ROI at Real Ask
| fold | model | scope | n trades | hit | avg ask | stake $ | P&L $ | ROI | CI_gid ROI | CI_date ROI | q_BH(global) | pass |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| F1 | PB_ATT | ALL | 1435 | 0.4481 | 0.5017 | 719.90 | -105.60 | -0.1467 | -0.1937, -0.0980 | -0.1964, -0.0966 | 1.0000 | False |
| F1 | PB_ATT | HL_35_70 | 1326 | 0.4600 | 0.5150 | 682.89 | -99.41 | -0.1456 | -0.1944, -0.0970 | -0.1946, -0.0978 | 1.0000 | False |
| F2 | PB_ATT | ALL | 1071 | 0.4556 | 0.5018 | 537.47 | -70.89 | -0.1319 | -0.1965, -0.0687 | -0.1944, -0.0727 | 1.0000 | False |
| F2 | PB_ATT | HL_35_70 | 1031 | 0.4646 | 0.5072 | 522.96 | -64.58 | -0.1235 | -0.1834, -0.0611 | -0.1872, -0.0603 | 1.0000 | False |
| F3 | PB_ATT | ALL | 910 | 0.5659 | 0.5816 | 529.24 | -31.07 | -0.0587 | -0.1116, -0.0013 | -0.1162, -0.0157 | 1.0000 | False |
| F3 | PB_ATT | HL_35_70 | 143 | 0.5524 | 0.6270 | 89.66 | -13.52 | -0.1508 | -0.2610, -0.0390 | -0.2538, -0.0358 | 1.0000 | False |
| F1 | BIN_SINGLE | ALL | 1449 | 0.4444 | 0.4975 | 720.84 | -105.82 | -0.1468 | -0.1961, -0.0968 | -0.1955, -0.0966 | 1.0000 | False |
| F2 | BIN_SINGLE | ALL | 1083 | 0.4515 | 0.5007 | 542.29 | -74.95 | -0.1382 | -0.1966, -0.0780 | -0.1986, -0.0774 | 1.0000 | False |
| F3 | BIN_SINGLE | ALL | 894 | 0.5604 | 0.5772 | 516.05 | -31.63 | -0.0613 | -0.1188, -0.0072 | -0.1151, -0.0202 | 1.0000 | False |
| F1 | NB2_DIRECT | ALL | 1130 | 0.4363 | 0.4850 | 548.04 | -77.64 | -0.1417 | -0.1970, -0.0878 | -0.2017, -0.0799 | 1.0000 | False |
| F2 | NB2_DIRECT | ALL | 847 | 0.4368 | 0.4935 | 418.01 | -64.95 | -0.1554 | -0.2226, -0.0847 | -0.2193, -0.0939 | 1.0000 | False |
| F3 | NB2_DIRECT | ALL | 812 | 0.5012 | 0.5162 | 419.15 | -27.56 | -0.0658 | -0.1268, -0.0059 | -0.1075, -0.0221 | 1.0000 | False |
| F1 | NB2_PARENT | ALL | 1 | 0.0000 | 0.4453 | 0.45 | -0.47 | -1.0449 | -1.0449, -1.0449 | -1.0449, -1.0449 | 1.0000 | False |
| F2 | NB2_PARENT | ALL | 0 | n/a | n/a | n/a | n/a | n/a | n/a, n/a | n/a, n/a | 1.0000 | False |
| F3 | NB2_PARENT | ALL | 196 | 0.4796 | 0.5139 | 100.72 | -10.39 | -0.1032 | -0.2379, 0.0321 | -0.2640, 0.0638 | 1.0000 | False |
| PBP_WF2526 | PB_PBP_SHOTDIET | ALL | 348 | 0.4741 | 0.5047 | 175.64 | -17.60 | -0.1002 | -0.2048, 0.0082 | -0.2144, 0.0111 | 1.0000 | False |
| F3_PBP | PB_PBP_SHOTDIET | ALL | 929 | 0.5867 | 0.6019 | 559.14 | -31.32 | -0.0560 | -0.1076, -0.0072 | -0.0960, -0.0221 | 1.0000 | False |
| PBP_WF2526 | PB_ATT | ALL | 332 | 0.4639 | 0.4980 | 165.35 | -17.99 | -0.1088 | -0.2249, 0.0034 | -0.2211, -0.0019 | 1.0000 | False |
| F3_PBP | PB_ATT_2526 | ALL | 904 | 0.5730 | 0.5880 | 531.54 | -30.25 | -0.0569 | -0.1102, -0.0030 | -0.1058, -0.0195 | 1.0000 | False |
| F1 | CAND_cr_opp_3pa_rate_allowed10 | ALL | 1759 | 0.4520 | 0.5009 | 881.10 | -121.28 | -0.1376 | -0.1786, -0.0957 | -0.1793, -0.0953 | 1.0000 | False |
| F2 | CAND_cr_opp_3pa_rate_allowed10 | ALL | 1126 | 0.4591 | 0.5039 | 567.43 | -72.95 | -0.1286 | -0.1840, -0.0677 | -0.1882, -0.0718 | 1.0000 | False |
| F3 | CAND_cr_opp_3pa_rate_allowed10 | ALL | 913 | 0.5652 | 0.5685 | 519.02 | -20.02 | -0.0386 | -0.0949, 0.0219 | -0.0797, -0.0052 | 1.0000 | False |
| F1 | CAND_cr_opp_3pa_per_game10 | ALL | 1417 | 0.4474 | 0.5001 | 708.62 | -102.96 | -0.1453 | -0.1936, -0.0940 | -0.1949, -0.0978 | 1.0000 | False |
| F2 | CAND_cr_opp_3pa_per_game10 | ALL | 1094 | 0.4589 | 0.5014 | 548.51 | -68.39 | -0.1247 | -0.1858, -0.0662 | -0.1827, -0.0683 | 1.0000 | False |
| F3 | CAND_cr_opp_3pa_per_game10 | ALL | 905 | 0.5669 | 0.5804 | 525.22 | -28.97 | -0.0552 | -0.1130, 0.0062 | -0.1052, -0.0158 | 1.0000 | False |
| F1 | CAND_cr_player_3pa_trend10 | ALL | 1395 | 0.4480 | 0.4994 | 696.73 | -99.63 | -0.1430 | -0.1950, -0.0947 | -0.1918, -0.0956 | 1.0000 | False |
| F2 | CAND_cr_player_3pa_trend10 | ALL | 1066 | 0.4503 | 0.5010 | 534.06 | -75.38 | -0.1411 | -0.2011, -0.0761 | -0.2062, -0.0793 | 1.0000 | False |
| F3 | CAND_cr_player_3pa_trend10 | ALL | 912 | 0.5746 | 0.5794 | 528.42 | -21.31 | -0.0403 | -0.0959, 0.0142 | -0.0928, -0.0047 | 1.0000 | False |
| PBP_WF2526 | CAND_cr_pbp_dist_diff10 | ALL | 356 | 0.4747 | 0.5036 | 179.29 | -17.41 | -0.0971 | -0.2033, 0.0146 | -0.2097, 0.0094 | 1.0000 | False |
| F3_PBP | CAND_cr_pbp_dist_diff10 | ALL | 926 | 0.5875 | 0.6004 | 556.00 | -29.11 | -0.0524 | -0.1028, 0.0008 | -0.1025, -0.0129 | 1.0000 | False |
| PBP_WF2526 | CAND_cr_pbp_ast_share10 | ALL | 354 | 0.4718 | 0.5046 | 178.64 | -18.72 | -0.1048 | -0.2077, 0.0018 | -0.2140, -0.0003 | 1.0000 | False |
| F3_PBP | CAND_cr_pbp_ast_share10 | ALL | 933 | 0.5863 | 0.6036 | 563.20 | -33.43 | -0.0594 | -0.1113, -0.0057 | -0.1101, -0.0174 | 1.0000 | False |
| PBP_WF2526 | CAND_cr_pbp_corner_share10 | ALL | 352 | 0.4716 | 0.5034 | 177.18 | -18.22 | -0.1028 | -0.2070, 0.0024 | -0.2168, -0.0003 | 1.0000 | False |
| F3_PBP | CAND_cr_pbp_corner_share10 | ALL | 933 | 0.5884 | 0.6047 | 564.22 | -32.43 | -0.0575 | -0.1070, -0.0085 | -0.1003, -0.0230 | 1.0000 | False |
| PBP_WF2526 | CAND_cr_pbp_good_share10 | ALL | 352 | 0.4716 | 0.5034 | 177.18 | -18.22 | -0.1028 | -0.2064, 0.0025 | -0.2150, -0.0054 | 1.0000 | False |
| F3_PBP | CAND_cr_pbp_good_share10 | ALL | 934 | 0.5889 | 0.6024 | 562.66 | -29.92 | -0.0532 | -0.1047, -0.0038 | -0.1037, -0.0137 | 1.0000 | False |
| PBP_WF2526 | CAND_cr_opp_pbp_def_3p_pct10 | ALL | 352 | 0.4716 | 0.5036 | 177.28 | -18.32 | -0.1033 | -0.2065, 0.0035 | -0.2147, 0.0097 | 1.0000 | False |
| F3_PBP | CAND_cr_opp_pbp_def_3p_pct10 | ALL | 932 | 0.5912 | 0.6039 | 562.81 | -28.99 | -0.0515 | -0.1005, -0.0008 | -0.0881, -0.0224 | 1.0000 | False |

## 7. Rung Log-Loss & Tail Calibration
| fold | rung | model | n | hit rate | mean p model | mean p market | Brier model | Brier market | LL model | LL market |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | line_0.5 | PB_ATT | 1536 | 0.4642 | 0.5238 | 0.4960 | 0.2384 | 0.2291 | 0.6698 | 0.6487 |
| F1 | line_1.5 | PB_ATT | 2779 | 0.4487 | 0.4695 | 0.4737 | 0.2491 | 0.2401 | 0.6938 | 0.6731 |
| F1 | line_2.5 | PB_ATT | 1115 | 0.4637 | 0.4209 | 0.4720 | 0.2521 | 0.2426 | 0.6993 | 0.6783 |
| F1 | line_3.5plus | PB_ATT | 433 | 0.4619 | 0.3939 | 0.4667 | 0.2519 | 0.2468 | 0.6989 | 0.6867 |
| F2 | line_0.5 | PB_ATT | 1334 | 0.4850 | 0.5269 | 0.5247 | 0.2446 | 0.2372 | 0.6838 | 0.6669 |
| F2 | line_1.5 | PB_ATT | 2653 | 0.4478 | 0.4550 | 0.4720 | 0.2464 | 0.2408 | 0.6873 | 0.6743 |
| F2 | line_2.5 | PB_ATT | 1169 | 0.4542 | 0.4341 | 0.4687 | 0.2480 | 0.2429 | 0.6907 | 0.6788 |
| F2 | line_3.5plus | PB_ATT | 294 | 0.4082 | 0.3891 | 0.4539 | 0.2484 | 0.2417 | 0.6909 | 0.6765 |
| F3 | line_0.5 | PB_ATT | 1541 | 0.5003 | 0.5002 | 0.5001 | 0.1377 | 0.1366 | 0.4415 | 0.4386 |
| F3 | line_1.5 | PB_ATT | 838 | 0.5000 | 0.5000 | 0.4999 | 0.1659 | 0.1615 | 0.5085 | 0.4958 |
| F3 | line_2.5 | PB_ATT | 1263 | 0.4996 | 0.4997 | 0.4997 | 0.1596 | 0.1555 | 0.4901 | 0.4782 |
| F3 | line_3.5plus | PB_ATT | 2428 | 0.5000 | 0.5000 | 0.4999 | 0.1126 | 0.1109 | 0.3776 | 0.3703 |

| fold | model | ECE(10-bin) | tail MAE (p<0.2 or p>=0.8) | n |
|---|---|---:|---:|---:|
| F1 | market | 0.0221 | 0.0400 | 5863 |
| F1 | PB_ATT | 0.0540 | 0.1572 | 5863 |
| F1 | BIN_SINGLE | 0.0549 | 0.1822 | 5863 |
| F1 | NB2_DIRECT | 0.0449 | 0.3039 | 5863 |
| F1 | NB2_PARENT | 0.0168 | 0.0638 | 5863 |
| F2 | market | 0.0271 | 0.0000 | 5450 |
| F2 | PB_ATT | 0.0471 | 0.2363 | 5450 |
| F2 | BIN_SINGLE | 0.0469 | 0.2487 | 5450 |
| F2 | NB2_DIRECT | 0.0428 | 0.2079 | 5450 |
| F2 | NB2_PARENT | 0.0084 | 0.1949 | 5450 |
| F3 | market | 0.0106 | 0.0097 | 6070 |
| F3 | PB_ATT | 0.0177 | 0.0055 | 6070 |
| F3 | BIN_SINGLE | 0.0189 | 0.0061 | 6070 |
| F3 | NB2_DIRECT | 0.0162 | 0.0118 | 6070 |
| F3 | NB2_PARENT | 0.0058 | 0.0043 | 6070 |

## 8. Feature Discovery (New Candidate Variables)
Candidates are added to the base PB model with strict walk-forward OOS; box candidates on F1/F2/F3, PBP candidates on within-2025-26 WF and F3 frozen prior-season fit (fixed F1/F2 INCONCLUSIVE because PBP does not exist before 2025-26). Global BH/Holm across all formal tests; target band 35-70c ledger separately below.

| candidate | fold | baseline | metric | n | delta | CI_gid | CI_date | q_BH(global) | beat |
|---|---|---|---|---:|---:|---|---|---:|---|
| cr_opp_3pa_rate_allowed10 | F1 | B1_market_close | brier | 5863 | 0.0093 | [0.0069, 0.0117] | [0.0068, 0.0116] | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F1 | B1_market_close | logloss | 5863 | 0.0208 | [0.0157, 0.0263] | [0.0156, 0.0265] | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F1 | PB_ATT | brier | 5863 | 0.0004 | [-0.0002, 0.0010] | [-0.0002, 0.0010] | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F1 | PB_ATT | logloss | 5863 | 0.0007 | [-0.0006, 0.0018] | [-0.0006, 0.0019] | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F2 | B1_market_close | brier | 5450 | 0.0056 | [0.0032, 0.0079] | [0.0031, 0.0082] | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F2 | B1_market_close | logloss | 5450 | 0.0128 | [0.0074, 0.0180] | [0.0069, 0.0188] | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F2 | PB_ATT | brier | 5450 | -0.0004 | [-0.0008, -0.0000] | [-0.0008, -0.0000] | 0.8276 | False |
| cr_opp_3pa_rate_allowed10 | F2 | PB_ATT | logloss | 5450 | -0.0010 | [-0.0018, -0.0002] | [-0.0019, -0.0002] | 0.6130 | False |
| cr_opp_3pa_rate_allowed10 | F3 | market_mid | brier | 6070 | 0.0022 | [0.0004, 0.0041] | [0.0007, 0.0038] | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F3 | market_mid | logloss | 6070 | 0.0071 | [0.0009, 0.0138] | [0.0023, 0.0122] | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F3 | PB_ATT | brier | 6070 | -0.0002 | [-0.0007, 0.0002] | [-0.0007, 0.0002] | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F3 | PB_ATT | logloss | 6070 | -0.0008 | [-0.0023, 0.0008] | [-0.0021, 0.0007] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F1 | B1_market_close | brier | 5863 | 0.0089 | [0.0066, 0.0111] | [0.0064, 0.0113] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F1 | B1_market_close | logloss | 5863 | 0.0202 | [0.0147, 0.0259] | [0.0147, 0.0262] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F1 | PB_ATT | brier | 5863 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0000] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F1 | PB_ATT | logloss | 5863 | -0.0000 | [-0.0001, 0.0001] | [-0.0002, 0.0001] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F2 | B1_market_close | brier | 5450 | 0.0057 | [0.0032, 0.0080] | [0.0032, 0.0083] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F2 | B1_market_close | logloss | 5450 | 0.0130 | [0.0077, 0.0183] | [0.0076, 0.0188] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F2 | PB_ATT | brier | 5450 | -0.0003 | [-0.0006, -0.0001] | [-0.0006, -0.0001] | 0.1839 | False |
| cr_opp_3pa_per_game10 | F2 | PB_ATT | logloss | 5450 | -0.0007 | [-0.0012, -0.0003] | [-0.0012, -0.0002] | 0.1839 | False |
| cr_opp_3pa_per_game10 | F3 | market_mid | brier | 6070 | 0.0022 | [0.0005, 0.0040] | [0.0008, 0.0037] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F3 | market_mid | logloss | 6070 | 0.0071 | [0.0010, 0.0131] | [0.0023, 0.0118] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F3 | PB_ATT | brier | 6070 | -0.0002 | [-0.0005, 0.0001] | [-0.0005, 0.0000] | 1.0000 | False |
| cr_opp_3pa_per_game10 | F3 | PB_ATT | logloss | 6070 | -0.0008 | [-0.0019, 0.0002] | [-0.0017, 0.0001] | 1.0000 | False |
| cr_player_3pa_trend10 | F1 | B1_market_close | brier | 5863 | 0.0088 | [0.0064, 0.0112] | [0.0064, 0.0112] | 1.0000 | False |
| cr_player_3pa_trend10 | F1 | B1_market_close | logloss | 5863 | 0.0201 | [0.0147, 0.0255] | [0.0147, 0.0263] | 1.0000 | False |
| cr_player_3pa_trend10 | F1 | PB_ATT | brier | 5863 | -0.0000 | [-0.0002, 0.0001] | [-0.0002, 0.0001] | 1.0000 | False |
| cr_player_3pa_trend10 | F1 | PB_ATT | logloss | 5863 | -0.0001 | [-0.0005, 0.0002] | [-0.0005, 0.0003] | 1.0000 | False |
| cr_player_3pa_trend10 | F2 | B1_market_close | brier | 5450 | 0.0059 | [0.0036, 0.0083] | [0.0035, 0.0085] | 1.0000 | False |
| cr_player_3pa_trend10 | F2 | B1_market_close | logloss | 5450 | 0.0136 | [0.0086, 0.0190] | [0.0080, 0.0195] | 1.0000 | False |
| cr_player_3pa_trend10 | F2 | PB_ATT | brier | 5450 | -0.0001 | [-0.0003, 0.0001] | [-0.0003, 0.0001] | 1.0000 | False |
| cr_player_3pa_trend10 | F2 | PB_ATT | logloss | 5450 | -0.0002 | [-0.0006, 0.0002] | [-0.0006, 0.0003] | 1.0000 | False |
| cr_player_3pa_trend10 | F3 | market_mid | brier | 6070 | 0.0023 | [0.0006, 0.0040] | [0.0010, 0.0036] | 1.0000 | False |
| cr_player_3pa_trend10 | F3 | market_mid | logloss | 6070 | 0.0073 | [0.0013, 0.0138] | [0.0029, 0.0123] | 1.0000 | False |
| cr_player_3pa_trend10 | F3 | PB_ATT | brier | 6070 | -0.0002 | [-0.0004, 0.0001] | [-0.0003, 0.0000] | 1.0000 | False |
| cr_player_3pa_trend10 | F3 | PB_ATT | logloss | 6070 | -0.0005 | [-0.0013, 0.0002] | [-0.0010, -0.0000] | 1.0000 | False |
| cr_pbp_dist_diff10 | PBP_WF2526 | B1_market_close | brier | 2035 | 0.0075 | [0.0033, 0.0117] | [0.0032, 0.0117] | 1.0000 | False |
| cr_pbp_dist_diff10 | PBP_WF2526 | B1_market_close | logloss | 2035 | 0.0182 | [0.0093, 0.0276] | [0.0087, 0.0276] | 1.0000 | False |
| cr_pbp_dist_diff10 | PBP_WF2526 | PB_ATT | brier | 2035 | 0.0003 | [-0.0002, 0.0007] | [-0.0001, 0.0007] | 1.0000 | False |
| cr_pbp_dist_diff10 | PBP_WF2526 | PB_ATT | logloss | 2035 | 0.0008 | [-0.0002, 0.0018] | [-0.0001, 0.0017] | 1.0000 | False |
| cr_pbp_dist_diff10 | F3_PBP | market_mid | brier | 6070 | 0.0024 | [0.0007, 0.0042] | [0.0011, 0.0039] | 1.0000 | False |
| cr_pbp_dist_diff10 | F3_PBP | market_mid | logloss | 6070 | 0.0080 | [0.0023, 0.0142] | [0.0032, 0.0125] | 1.0000 | False |
| cr_pbp_dist_diff10 | F3_PBP | PB_ATT_2526 | brier | 6070 | 0.0001 | [-0.0001, 0.0003] | [-0.0001, 0.0002] | 1.0000 | False |
| cr_pbp_dist_diff10 | F3_PBP | PB_ATT_2526 | logloss | 6070 | 0.0003 | [-0.0004, 0.0010] | [-0.0003, 0.0010] | 1.0000 | False |
| cr_pbp_ast_share10 | PBP_WF2526 | B1_market_close | brier | 2035 | 0.0075 | [0.0034, 0.0115] | [0.0030, 0.0118] | 1.0000 | False |
| cr_pbp_ast_share10 | PBP_WF2526 | B1_market_close | logloss | 2035 | 0.0183 | [0.0092, 0.0282] | [0.0087, 0.0283] | 1.0000 | False |
| cr_pbp_ast_share10 | PBP_WF2526 | PB_ATT | brier | 2035 | 0.0003 | [-0.0001, 0.0007] | [-0.0001, 0.0007] | 1.0000 | False |
| cr_pbp_ast_share10 | PBP_WF2526 | PB_ATT | logloss | 2035 | 0.0009 | [-0.0001, 0.0019] | [-0.0001, 0.0018] | 1.0000 | False |
| cr_pbp_ast_share10 | F3_PBP | market_mid | brier | 6070 | 0.0025 | [0.0009, 0.0044] | [0.0011, 0.0039] | 1.0000 | False |
| cr_pbp_ast_share10 | F3_PBP | market_mid | logloss | 6070 | 0.0083 | [0.0024, 0.0144] | [0.0030, 0.0131] | 1.0000 | False |
| cr_pbp_ast_share10 | F3_PBP | PB_ATT_2526 | brier | 6070 | 0.0001 | [-0.0001, 0.0004] | [-0.0001, 0.0003] | 1.0000 | False |
| cr_pbp_ast_share10 | F3_PBP | PB_ATT_2526 | logloss | 6070 | 0.0006 | [-0.0001, 0.0014] | [-0.0001, 0.0014] | 1.0000 | False |
| cr_pbp_corner_share10 | PBP_WF2526 | B1_market_close | brier | 2035 | 0.0075 | [0.0035, 0.0116] | [0.0031, 0.0119] | 1.0000 | False |
| cr_pbp_corner_share10 | PBP_WF2526 | B1_market_close | logloss | 2035 | 0.0182 | [0.0088, 0.0273] | [0.0092, 0.0286] | 1.0000 | False |
| cr_pbp_corner_share10 | PBP_WF2526 | PB_ATT | brier | 2035 | 0.0003 | [-0.0002, 0.0007] | [-0.0001, 0.0007] | 1.0000 | False |
| cr_pbp_corner_share10 | PBP_WF2526 | PB_ATT | logloss | 2035 | 0.0008 | [-0.0002, 0.0017] | [-0.0001, 0.0017] | 1.0000 | False |
| cr_pbp_corner_share10 | F3_PBP | market_mid | brier | 6070 | 0.0025 | [0.0007, 0.0042] | [0.0011, 0.0039] | 1.0000 | False |
| cr_pbp_corner_share10 | F3_PBP | market_mid | logloss | 6070 | 0.0082 | [0.0022, 0.0141] | [0.0033, 0.0127] | 1.0000 | False |
| cr_pbp_corner_share10 | F3_PBP | PB_ATT_2526 | brier | 6070 | 0.0001 | [-0.0001, 0.0003] | [-0.0001, 0.0003] | 1.0000 | False |
| cr_pbp_corner_share10 | F3_PBP | PB_ATT_2526 | logloss | 6070 | 0.0004 | [-0.0002, 0.0011] | [-0.0002, 0.0011] | 1.0000 | False |
| cr_pbp_good_share10 | PBP_WF2526 | B1_market_close | brier | 2035 | 0.0075 | [0.0033, 0.0115] | [0.0034, 0.0117] | 1.0000 | False |
| cr_pbp_good_share10 | PBP_WF2526 | B1_market_close | logloss | 2035 | 0.0182 | [0.0088, 0.0272] | [0.0086, 0.0276] | 1.0000 | False |
| cr_pbp_good_share10 | PBP_WF2526 | PB_ATT | brier | 2035 | 0.0003 | [-0.0002, 0.0007] | [-0.0001, 0.0007] | 1.0000 | False |
| cr_pbp_good_share10 | PBP_WF2526 | PB_ATT | logloss | 2035 | 0.0008 | [-0.0002, 0.0017] | [-0.0001, 0.0017] | 1.0000 | False |
| cr_pbp_good_share10 | F3_PBP | market_mid | brier | 6070 | 0.0025 | [0.0008, 0.0042] | [0.0011, 0.0038] | 1.0000 | False |
| cr_pbp_good_share10 | F3_PBP | market_mid | logloss | 6070 | 0.0082 | [0.0022, 0.0141] | [0.0034, 0.0128] | 1.0000 | False |
| cr_pbp_good_share10 | F3_PBP | PB_ATT_2526 | brier | 6070 | 0.0001 | [-0.0001, 0.0003] | [-0.0001, 0.0003] | 1.0000 | False |
| cr_pbp_good_share10 | F3_PBP | PB_ATT_2526 | logloss | 6070 | 0.0005 | [-0.0002, 0.0012] | [-0.0002, 0.0011] | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | PBP_WF2526 | B1_market_close | brier | 2035 | 0.0075 | [0.0033, 0.0114] | [0.0034, 0.0117] | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | PBP_WF2526 | B1_market_close | logloss | 2035 | 0.0183 | [0.0094, 0.0277] | [0.0089, 0.0286] | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | PBP_WF2526 | PB_ATT | brier | 2035 | 0.0003 | [-0.0002, 0.0007] | [-0.0001, 0.0007] | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | PBP_WF2526 | PB_ATT | logloss | 2035 | 0.0009 | [-0.0001, 0.0018] | [0.0000, 0.0018] | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | F3_PBP | market_mid | brier | 6070 | 0.0025 | [0.0007, 0.0043] | [0.0012, 0.0040] | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | F3_PBP | market_mid | logloss | 6070 | 0.0084 | [0.0025, 0.0145] | [0.0032, 0.0127] | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | F3_PBP | PB_ATT_2526 | brier | 6070 | 0.0002 | [-0.0001, 0.0004] | [-0.0001, 0.0003] | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | F3_PBP | PB_ATT_2526 | logloss | 6070 | 0.0007 | [-0.0002, 0.0015] | [-0.0002, 0.0013] | 1.0000 | False |

| candidate | fold | n trades | hit | average ask | stake $ | P&L $ | ROI | CI_gid | CI_date | q_BH(global) | pass |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| cr_opp_3pa_rate_allowed10 | F1 | 1759 | 0.4520 | 0.5009 | 881.10 | -121.28 | -0.1376 | -0.1786, -0.0957 | -0.1793, -0.0953 | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F2 | 1126 | 0.4591 | 0.5039 | 567.43 | -72.95 | -0.1286 | -0.1840, -0.0677 | -0.1882, -0.0718 | 1.0000 | False |
| cr_opp_3pa_rate_allowed10 | F3 | 913 | 0.5652 | 0.5685 | 519.02 | -20.02 | -0.0386 | -0.0949, 0.0219 | -0.0797, -0.0052 | 1.0000 | False |
| cr_opp_3pa_per_game10 | F1 | 1417 | 0.4474 | 0.5001 | 708.62 | -102.96 | -0.1453 | -0.1936, -0.0940 | -0.1949, -0.0978 | 1.0000 | False |
| cr_opp_3pa_per_game10 | F2 | 1094 | 0.4589 | 0.5014 | 548.51 | -68.39 | -0.1247 | -0.1858, -0.0662 | -0.1827, -0.0683 | 1.0000 | False |
| cr_opp_3pa_per_game10 | F3 | 905 | 0.5669 | 0.5804 | 525.22 | -28.97 | -0.0552 | -0.1130, 0.0062 | -0.1052, -0.0158 | 1.0000 | False |
| cr_player_3pa_trend10 | F1 | 1395 | 0.4480 | 0.4994 | 696.73 | -99.63 | -0.1430 | -0.1950, -0.0947 | -0.1918, -0.0956 | 1.0000 | False |
| cr_player_3pa_trend10 | F2 | 1066 | 0.4503 | 0.5010 | 534.06 | -75.38 | -0.1411 | -0.2011, -0.0761 | -0.2062, -0.0793 | 1.0000 | False |
| cr_player_3pa_trend10 | F3 | 912 | 0.5746 | 0.5794 | 528.42 | -21.31 | -0.0403 | -0.0959, 0.0142 | -0.0928, -0.0047 | 1.0000 | False |
| cr_pbp_dist_diff10 | PBP_WF2526 | 356 | 0.4747 | 0.5036 | 179.29 | -17.41 | -0.0971 | -0.2033, 0.0146 | -0.2097, 0.0094 | 1.0000 | False |
| cr_pbp_dist_diff10 | F3_PBP | 926 | 0.5875 | 0.6004 | 556.00 | -29.11 | -0.0524 | -0.1028, 0.0008 | -0.1025, -0.0129 | 1.0000 | False |
| cr_pbp_ast_share10 | PBP_WF2526 | 354 | 0.4718 | 0.5046 | 178.64 | -18.72 | -0.1048 | -0.2077, 0.0018 | -0.2140, -0.0003 | 1.0000 | False |
| cr_pbp_ast_share10 | F3_PBP | 933 | 0.5863 | 0.6036 | 563.20 | -33.43 | -0.0594 | -0.1113, -0.0057 | -0.1101, -0.0174 | 1.0000 | False |
| cr_pbp_corner_share10 | PBP_WF2526 | 352 | 0.4716 | 0.5034 | 177.18 | -18.22 | -0.1028 | -0.2070, 0.0024 | -0.2168, -0.0003 | 1.0000 | False |
| cr_pbp_corner_share10 | F3_PBP | 933 | 0.5884 | 0.6047 | 564.22 | -32.43 | -0.0575 | -0.1070, -0.0085 | -0.1003, -0.0230 | 1.0000 | False |
| cr_pbp_good_share10 | PBP_WF2526 | 352 | 0.4716 | 0.5034 | 177.18 | -18.22 | -0.1028 | -0.2064, 0.0025 | -0.2150, -0.0054 | 1.0000 | False |
| cr_pbp_good_share10 | F3_PBP | 934 | 0.5889 | 0.6024 | 562.66 | -29.92 | -0.0532 | -0.1047, -0.0038 | -0.1037, -0.0137 | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | PBP_WF2526 | 352 | 0.4716 | 0.5036 | 177.28 | -18.32 | -0.1033 | -0.2065, 0.0035 | -0.2147, 0.0097 | 1.0000 | False |
| cr_opp_pbp_def_3p_pct10 | F3_PBP | 932 | 0.5912 | 0.6039 | 562.81 | -28.99 | -0.0515 | -0.1005, -0.0008 | -0.0881, -0.0224 | 1.0000 | False |

## 9. Gates, Multiplicity & Ruling
- Formal score tests=146, score beats=0; candidate tests=76, candidate beats=0; ROI rows=38, ROI pass=0; global BH<=0.05 rows=0, Holm<=0.05 rows=0; coverage_ok=True.
- Cell gate summary (dual-baseline score & ROI; candidate cells require beats BOTH B1_market_close on F1/F2 and Kalshi mid on F3 on Brier+log-loss, fee-adjusted taker ROI>0 with gid+date CI lows>0, BH q<=0.05 and >=50 bets):
| model | f12_B1 | f3_mid | score_ok | roi_f3 | roi_any_f12 | deployable | edge |
|---|---|---|---|---|---|---|---|
| PB_ATT | False | False | False | False | False | False | False |
| BIN_SINGLE | False | False | False | False | False | False | False |
| NB2_DIRECT | False | False | False | False | False | False | False |
| NB2_PARENT | False | False | False | False | False | False | False |
| CAND_cr_opp_3pa_rate_allowed10 | False | False | False | False | False | False | False |
| CAND_cr_opp_3pa_per_game10 | False | False | False | False | False | False | False |
| CAND_cr_player_3pa_trend10 | False | False | False | False | False | False | False |

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 10. Frozen Evaluator & Blind Recompute
- frozen_evaluator ran=True rc=0 n=6070 brier_model=0.13610285126682928 brier_market=0.1336862191103789 brier_skill_vs_market=-0.018076898071708314 log_loss=0.43529974894801116 roi_post_fee=-0.06184911669781336; blind_recompute={'rc': 0, 'result': 'REPRO_OK_NO_EDGE', 'first_line': 'REPRO_OK_NO_EDGE  preds=/home/node/agent37-job/output/work/fbq793_f3_eval_preds.csv  claimed=/home/node/agent37-job/output/work/claims.json'}.

## 11. Limitations
- PBP shot-level detail exists only for 2025-26 and 2026-27; fixed F1/F2 PBP candidates are INCONCLUSIVE and not substituted by other seasons. Box-only F1/F2 attempt-level heterogeneity is weakly identified; delta may shrink to 0 and make PB equal single-p binomial.
- F3 KXNBA3PT has 15 ET dates / 89 games; date-cluster bootstrap has few clusters, so F3 CIs are wide. F3 uses frozen prior-season fit (no refit on 2026-27).
- No maker-ROI claim: taker-only real Kalshi asks/consensus asks with exact ceil fees; `translated_main_fair` zero-vig rows excluded; no SGP/RFQ pricing or nth-root smearing.

## 12. Artifacts & Hygiene
- Script `fbq793_prob_poisson_binomial_3pm_attempts.py`; metrics `fbq793_prob_poisson_binomial_3pm_attempts.json`; report `fbq793_prob_poisson_binomial_3pm_attempts.md`; OOS predictions `fbq793_prob_poisson_binomial_3pm_attempts_preds.csv` (primary PB_ATT; deleted after verification if verdict is not EDGE/DEPLOYABLE FIX per disk hygiene, or retained per FBQ-667 if EDGE/DEPLOYABLE FIX); intermediate evaluator temp files removed.
- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`; read-only inputs only; no SQLite writes; no bets/APIs/secrets/live wiring; no git commit/push.
