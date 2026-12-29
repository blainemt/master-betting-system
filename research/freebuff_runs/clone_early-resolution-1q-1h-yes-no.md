# CLONE-20261228-EARLY-RES-1Q1H — Early-resolution 1Q/1H YES & NO across sports
**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; research only).
Generated: 2026-12-28T16:24:40.285485+00:00 UTC; runtime 2.67s; pre-registered cells=12; B=5000; BH q across 12 cells; train cutoff 2026-12-02; eval window 2026-12-03..2026-12-26 ET.

## 1. Strongest counterargument first
- **Pre-registered early-resolution cells did not clear the full real-fee wall.** Cells passing raw gate (n>=50, dates>=15, real-fee ROI>0, date-cluster t>=3.0, BH q<=0.05, game+date bootstrap CI lower>0, Brier skill>0): **0 / 12**; after `blind_recompute.py` PROMOTE_OK: **0 / 12**.
- **Primary cell `C01_F3_NBA_PROP_YES_80_97`:** n=2268, dates=17, mean ask=0.8720458553791888, hit=0.8668430335097002, ROI post-fee=-0.019779908629150175, date t=-2.0171661421235867, BH q=0.9909804679751703, Brier skill=-0.008340788839392488, blind=REPRO_OK_NO_EDGE.
- **BH q<=0.05 count is 1 (C05_F3_NHL_PROP_YES_80_97), but none passes the n>=50 & dates>=15 gate (underpowered cell; e.g. NHL PROP YES n=5, dates=4). Those are not actionable.**
- **Q4 blowout risk is excluded, not ignored.** F3 legs in games with pregame favorite de-vig moneyline probability >= 0.75 are excluded; early-period cells are 1Q/1H/1P only (no 2H/4Q legs).
- **Four of six sports still lack real early-period quotes.** NBA/NHL have Kalshi 1Q/1H/1P quotes; NCAAB 1H has only 18 events / 27 settled rows; NFL/NCAAF/MLB have no local early-period prices, so those cells are DATA_GATE (team/player scaling diagnostics only).

## 2. Data, coverage, split and guardrail audit
- **Period real-ask panel:** 29185 early rows / 3293 events / 663 games / 48 ET dates (2026-11-06..2026-12-26); NBA 1Q/1H + NHL 1P, spread<=5c, both sides, 80-97c chosen-side ask; train dates=24, test dates=24.
- **F3 Dec-2026 real-ask panel:** `research/freebuff_runs/_fbq711_work/f3_panel.parquet` 57566 side-rows, 28827 tickers, 858 games, 18 ET dates (2026-12-03..2026-12-25); coverage gate (>=15 dates, >=23k legs) = **True**; ET slate-date mismatch=0; Nov 28-29 rows=0; max spread=0.05.
- **Raw quote-log audit:** 1351021 legs, 30952 tickers, 20 ET dates (2026-12-03..2026-12-25), gate=True; results.jsonl binary tickers=33925.
- **Q4 blowout exclusion rule:** exclude F3 legs in games where pregame favorite de-vig moneyline prob >= 0.75 (T-60 nearest pregame); F3 legs in blowout-risk games=17765 of 57566 (moneyline games matched 779/858).
- **Other sports:** NCAAB 1H Kalshi = 18 events / 180 markets (DATA_GATE); NFL early markets=[]; NCAAF early markets=[]; MLB sample game odds files=1320 (no early outcomes/prices).
- **Compute offload (CoS-108):** heavy B=5000 cluster bootstrap + scaling/bootstrap sweep ran on Agent37 Tier 2 sandbox (offload used=True); local box only ran lightweight finalize, frozen_evaluator logging and blind check.
- **Guardrails:** zero bets/RFQs/API calls; zero SQLite opened; real Kalshi asks only; no `translated_main_fair`/synthetic asks; exact taker fee ceil(0.07*p*(1-p)*100)/100; no maker-priced ROI/EDGE claim (maker simulator run as diagnostic only); Dec 27+ and Dec 28-Feb 25 holdout sealed; no git commit/push.

## 3. Pre-registered cells (<=12)
| cell | source | sport | market | period | side | ask band | primary |
|---|---|---|---|---|---|---|---|
| C01_F3_NBA_PROP_YES_80_97 | F3 | NBA | PROP | FULL | YES | 80-97 | YES |
| C02_F3_NBA_PROP_NO_80_97 | F3 | NBA | PROP | FULL | NO | 80-97 |  |
| C03_F3_NCAAB_TEAM_YES_80_97 | F3 | NCAAB | TEAM | FULL | YES | 80-97 |  |
| C04_F3_NCAAB_TEAM_NO_80_97 | F3 | NCAAB | TEAM | FULL | NO | 80-97 |  |
| C05_F3_NHL_PROP_YES_80_97 | F3 | NHL | PROP | FULL | YES | 80-97 |  |
| C06_F3_NHL_PROP_NO_80_97 | F3 | NHL | PROP | FULL | NO | 80-97 |  |
| C07_NBA_1Q_TOTAL_YES_80_97 | PERIOD | NBA | TOTAL | 1Q | YES | 80-97 |  |
| C08_NBA_1Q_TOTAL_NO_80_97 | PERIOD | NBA | TOTAL | 1Q | NO | 80-97 |  |
| C09_NBA_1H_TEAMTOTAL_YES_80_97 | PERIOD | NBA | TEAMTOTAL | 1H | YES | 80-97 |  |
| C10_NBA_1H_TEAMTOTAL_NO_80_97 | PERIOD | NBA | TEAMTOTAL | 1H | NO | 80-97 |  |
| C11_NHL_1P_TOTAL_YES_80_97 | PERIOD | NHL | TOTAL | 1P | YES | 80-97 |  |
| C12_NHL_1P_SPREAD_NO_80_97 | PERIOD | NHL | SPREAD | 1P | NO | 80-97 |  |

## 4. Formal OOS results (real Kalshi asks, exact taker fee)
| cell | n | dates | games | mean ask | hit | ROI post-fee | ROI slip2c | date t | date p | BH q | CI date lo | CI game lo | Brier skill | raw gate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C01_F3_NBA_PROP_YES_80_97 | 2268 | 17 | 82 | 0.872 | 0.867 | -1.98% | -4.05% | -2.0172 | 0.9696 | 0.9910 | -3.95% | -3.75% | -0.0083 | no |
| C02_F3_NBA_PROP_NO_80_97 | 4292 | 17 | 82 | 0.884 | 0.872 | -2.65% | -4.70% | -2.6343 | 0.9910 | 0.9910 | -4.11% | -3.99% | -0.0152 | no |
| C03_F3_NCAAB_TEAM_YES_80_97 | 1389 | 17 | 368 | 0.894 | 0.878 | -2.96% | -5.01% | -0.6528 | 0.7384 | 0.9910 | -5.71% | -6.27% | 0.0022 | no |
| C04_F3_NCAAB_TEAM_NO_80_97 | 2552 | 17 | 367 | 0.896 | 0.894 | -1.45% | -3.53% | -2.0951 | 0.9738 | 0.9910 | -4.17% | -3.48% | -0.0010 | no |
| C05_F3_NHL_PROP_YES_80_97 | 5 | 4 | 4 | 0.822 | 1.000 | +19.59% | +16.75% | 20.3518 | 0.0001 | 0.0016 | +18.48% | +18.48% | -0.0561 | no |
| C06_F3_NHL_PROP_NO_80_97 | 1371 | 14 | 96 | 0.880 | 0.888 | -0.26% | -2.37% | -0.8502 | 0.7947 | 0.9910 | -2.51% | -2.90% | -0.0012 | no |
| C07_NBA_1Q_TOTAL_YES_80_97 | 454 | 22 | 144 | 0.890 | 0.877 | -2.71% | -4.75% | -2.0444 | 0.9732 | 0.9910 | -8.68% | -8.69% | 0.0020 | no |
| C08_NBA_1Q_TOTAL_NO_80_97 | 463 | 22 | 144 | 0.884 | 0.873 | -2.57% | -4.61% | 0.2738 | 0.3934 | 0.9910 | -7.30% | -8.38% | -0.0222 | no |
| C09_NBA_1H_TEAMTOTAL_YES_80_97 | 646 | 23 | 143 | 0.870 | 0.885 | +0.34% | -1.78% | -0.5822 | 0.7168 | 0.9910 | -2.56% | -3.55% | 0.0022 | no |
| C10_NBA_1H_TEAMTOTAL_NO_80_97 | 627 | 23 | 141 | 0.867 | 0.850 | -3.32% | -5.38% | 0.7526 | 0.2298 | 0.9910 | -7.08% | -8.19% | -0.0094 | no |
| C11_NHL_1P_TOTAL_YES_80_97 | 164 | 21 | 164 | 0.850 | 0.841 | -2.55% | -4.34% | -0.4903 | 0.6854 | 0.9910 | -8.11% | -9.48% | -0.0062 | no |
| C12_NHL_1P_SPREAD_NO_80_97 | 323 | 21 | 163 | 0.900 | 0.876 | -3.83% | -5.87% | -2.1147 | 0.9764 | 0.9910 | -7.45% | -7.69% | 0.0015 | no |
- BH q<=0.05 cells: 1 (C05_F3_NHL_PROP_YES_80_97); underpowered cells (n<50 or dates<15) fail the gate even if their p-value is small. Raw-gate certified cells: 0.
- Primary cell model: hist_logistic_mid_calibrated_side_market; train n=147179, train max date=2026-04-12. F3 NCAAB/NHL cells use de-vig mid as a neutral OOS probability (no local pre-cutoff quote history for those series); period cells use logistic calibration fitted only on train dates <= 2026-12-02.

### Band breakdown (formal rows)
| cell | band | n | dates | mean ask | hit | ROI post-fee | date t |
|---|---|---|---|---|---|---|---|
| C01_F3_NBA_PROP_YES_80_97 | 80-85 | 737 | 17 | 0.821 | 0.809 | -3.41% | -2.05 |
| C01_F3_NBA_PROP_YES_80_97 | 85-90 | 735 | 17 | 0.870 | 0.872 | -1.02% | -0.35 |
| C01_F3_NBA_PROP_YES_80_97 | 90-95 | 696 | 17 | 0.916 | 0.911 | -1.57% | -1.01 |
| C01_F3_NBA_PROP_YES_80_97 | 95-97 | 100 | 17 | 0.953 | 0.950 | -1.27% | 0.22 |
| C02_F3_NBA_PROP_NO_80_97 | 80-85 | 1033 | 17 | 0.821 | 0.790 | -5.68% | -3.05 |
| C02_F3_NBA_PROP_NO_80_97 | 85-90 | 1385 | 17 | 0.870 | 0.869 | -1.31% | -0.98 |
| C02_F3_NBA_PROP_NO_80_97 | 90-95 | 1414 | 17 | 0.920 | 0.915 | -1.53% | -1.09 |
| C02_F3_NBA_PROP_NO_80_97 | 95-97 | 460 | 17 | 0.955 | 0.933 | -3.29% | -2.06 |
| C03_F3_NCAAB_TEAM_YES_80_97 | 80-85 | 261 | 17 | 0.819 | 0.808 | -3.25% | -0.65 |
| C03_F3_NCAAB_TEAM_YES_80_97 | 85-90 | 359 | 17 | 0.869 | 0.841 | -4.37% | -0.69 |
| C03_F3_NCAAB_TEAM_YES_80_97 | 90-95 | 583 | 17 | 0.923 | 0.911 | -2.30% | -0.74 |
| C03_F3_NCAAB_TEAM_YES_80_97 | 95-97 | 186 | 16 | 0.955 | 0.946 | -1.91% | -0.07 |
| C04_F3_NCAAB_TEAM_NO_80_97 | 80-85 | 431 | 17 | 0.823 | 0.821 | -2.13% | -2.08 |
| C04_F3_NCAAB_TEAM_NO_80_97 | 85-90 | 729 | 17 | 0.872 | 0.882 | -0.01% | -0.76 |
| C04_F3_NCAAB_TEAM_NO_80_97 | 90-95 | 933 | 17 | 0.920 | 0.914 | -1.66% | -1.79 |
| C04_F3_NCAAB_TEAM_NO_80_97 | 95-97 | 459 | 17 | 0.955 | 0.939 | -2.67% | -2.30 |
| C05_F3_NHL_PROP_YES_80_97 | 80-85 | 4 | 4 | 0.812 | 1.000 | +20.69% | 18.64 |
| C05_F3_NHL_PROP_YES_80_97 | 85-90 | 1 | 1 | 0.860 | 1.000 | +15.13% | 0.00 |
| C06_F3_NHL_PROP_NO_80_97 | 80-85 | 340 | 14 | 0.822 | 0.868 | +3.50% | 0.42 |
| C06_F3_NHL_PROP_NO_80_97 | 85-90 | 458 | 14 | 0.870 | 0.878 | -0.30% | -0.25 |
| C06_F3_NHL_PROP_NO_80_97 | 90-95 | 499 | 14 | 0.919 | 0.910 | -1.97% | -1.50 |
| C06_F3_NHL_PROP_NO_80_97 | 95-97 | 74 | 13 | 0.953 | 0.905 | -5.92% | -1.52 |
| C07_NBA_1Q_TOTAL_YES_80_97 | 80-85 | 97 | 22 | 0.821 | 0.804 | -4.07% | -2.12 |
| C07_NBA_1Q_TOTAL_YES_80_97 | 85-90 | 123 | 21 | 0.870 | 0.886 | +0.61% | -0.87 |
| C07_NBA_1Q_TOTAL_YES_80_97 | 90-95 | 179 | 22 | 0.921 | 0.894 | -3.94% | -1.90 |
| C07_NBA_1Q_TOTAL_YES_80_97 | 95-97 | 55 | 19 | 0.954 | 0.927 | -3.73% | -1.51 |
| C08_NBA_1Q_TOTAL_NO_80_97 | 80-85 | 118 | 22 | 0.823 | 0.831 | -0.99% | 0.13 |
| C08_NBA_1Q_TOTAL_NO_80_97 | 85-90 | 130 | 22 | 0.871 | 0.838 | -4.90% | 0.39 |
| C08_NBA_1Q_TOTAL_NO_80_97 | 90-95 | 181 | 22 | 0.921 | 0.912 | -1.98% | 0.85 |
| C08_NBA_1Q_TOTAL_NO_80_97 | 95-97 | 34 | 19 | 0.954 | 0.941 | -2.29% | -0.62 |
| C09_NBA_1H_TEAMTOTAL_YES_80_97 | 80-85 | 201 | 23 | 0.822 | 0.816 | -2.64% | -0.76 |
| C09_NBA_1H_TEAMTOTAL_YES_80_97 | 85-90 | 244 | 22 | 0.872 | 0.898 | +1.77% | -0.11 |
| C09_NBA_1H_TEAMTOTAL_YES_80_97 | 90-95 | 198 | 22 | 0.916 | 0.939 | +1.56% | -0.59 |
| C09_NBA_1H_TEAMTOTAL_YES_80_97 | 95-97 | 3 | 3 | 0.953 | 1.000 | +3.86% | 10.66 |
| C10_NBA_1H_TEAMTOTAL_NO_80_97 | 80-85 | 200 | 22 | 0.819 | 0.780 | -6.59% | 0.29 |
| C10_NBA_1H_TEAMTOTAL_NO_80_97 | 85-90 | 251 | 23 | 0.871 | 0.857 | -2.75% | 1.31 |
| C10_NBA_1H_TEAMTOTAL_NO_80_97 | 90-95 | 173 | 22 | 0.914 | 0.919 | -0.43% | 0.65 |
| C10_NBA_1H_TEAMTOTAL_NO_80_97 | 95-97 | 3 | 3 | 0.957 | 1.000 | +3.50% | 9.66 |
| C11_NHL_1P_TOTAL_YES_80_97 | 80-85 | 54 | 18 | 0.833 | 0.926 | +9.09% | 2.39 |
| C11_NHL_1P_TOTAL_YES_80_97 | 85-90 | 110 | 21 | 0.859 | 0.800 | -8.30% | -1.33 |
| C12_NHL_1P_SPREAD_NO_80_97 | 80-85 | 25 | 17 | 0.825 | 0.680 | -19.32% | -1.80 |
| C12_NHL_1P_SPREAD_NO_80_97 | 85-90 | 103 | 21 | 0.875 | 0.874 | -1.23% | -1.21 |
| C12_NHL_1P_SPREAD_NO_80_97 | 90-95 | 177 | 21 | 0.920 | 0.898 | -3.32% | -1.80 |
| C12_NHL_1P_SPREAD_NO_80_97 | 95-97 | 18 | 14 | 0.954 | 0.944 | -1.99% | -0.50 |

### Q4 blowout-inclusion sensitivity (F3 cells; formal excludes blowout-risk games)
| cell | n (incl blowout) | dates | mean ask | hit | ROI post-fee | date t |
|---|---|---|---|---|---|---|
| C01_F3_NBA_PROP_YES_80_97 | 2977 | 17 | 0.873 | 0.868 | -1.91% | -2.20 |
| C02_F3_NBA_PROP_NO_80_97 | 5689 | 17 | 0.884 | 0.875 | -2.28% | -3.40 |
| C03_F3_NCAAB_TEAM_YES_80_97 | 2666 | 17 | 0.892 | 0.874 | -3.32% | -1.77 |
| C04_F3_NCAAB_TEAM_NO_80_97 | 4247 | 17 | 0.897 | 0.887 | -2.20% | -2.47 |
| C05_F3_NHL_PROP_YES_80_97 | 5 | 4 | 0.822 | 1.000 | +19.59% | 20.35 |
| C06_F3_NHL_PROP_NO_80_97 | 1408 | 14 | 0.880 | 0.887 | -0.40% | -0.74 |

## 5. Walk-forward OOS fold stability
| cell | fold | n | dates | window | ROI post-fee | date t |
|---|---|---|---|---|---|---|
| C01_F3_NBA_PROP_YES_80_97 | 1 | 391 | 6 | 2026-12-03..2026-12-08 | -1.83% | -1.00 |
| C01_F3_NBA_PROP_YES_80_97 | 2 | 1028 | 6 | 2026-12-10..2026-12-17 | -2.40% | -2.52 |
| C01_F3_NBA_PROP_YES_80_97 | 3 | 849 | 5 | 2026-12-18..2026-12-25 | -1.54% | -0.36 |
| C02_F3_NBA_PROP_NO_80_97 | 1 | 795 | 6 | 2026-12-03..2026-12-08 | -1.74% | -0.76 |
| C02_F3_NBA_PROP_NO_80_97 | 2 | 1938 | 6 | 2026-12-10..2026-12-17 | -3.15% | -1.98 |
| C02_F3_NBA_PROP_NO_80_97 | 3 | 1559 | 5 | 2026-12-18..2026-12-25 | -2.50% | -2.28 |
| C03_F3_NCAAB_TEAM_YES_80_97 | 1 | 534 | 6 | 2026-12-03..2026-12-08 | -3.44% | -0.62 |
| C03_F3_NCAAB_TEAM_YES_80_97 | 2 | 449 | 6 | 2026-12-09..2026-12-16 | -1.66% | 0.33 |
| C03_F3_NCAAB_TEAM_YES_80_97 | 3 | 406 | 5 | 2026-12-17..2026-12-23 | -3.79% | -0.68 |
| C04_F3_NCAAB_TEAM_NO_80_97 | 1 | 1053 | 6 | 2026-12-03..2026-12-08 | -0.18% | -0.65 |
| C04_F3_NCAAB_TEAM_NO_80_97 | 2 | 827 | 6 | 2026-12-09..2026-12-16 | -2.93% | -1.97 |
| C04_F3_NCAAB_TEAM_NO_80_97 | 3 | 672 | 5 | 2026-12-17..2026-12-23 | -1.61% | -1.62 |
| C05_F3_NHL_PROP_YES_80_97 | 1 | 3 | 2 | 2026-12-03..2026-12-06 | +18.61% | 50.16 |
| C05_F3_NHL_PROP_YES_80_97 | 2 | 1 | 1 | 2026-12-10..2026-12-10 | +19.56% | 0.00 |
| C05_F3_NHL_PROP_YES_80_97 | 3 | 1 | 1 | 2026-12-17..2026-12-17 | +22.55% | 0.00 |
| C06_F3_NHL_PROP_NO_80_97 | 1 | 525 | 5 | 2026-12-03..2026-12-07 | -0.61% | -0.58 |
| C06_F3_NHL_PROP_NO_80_97 | 2 | 560 | 5 | 2026-12-08..2026-12-12 | -1.21% | -1.36 |
| C06_F3_NHL_PROP_NO_80_97 | 3 | 286 | 4 | 2026-12-16..2026-12-21 | +2.23% | 0.18 |
| C07_NBA_1Q_TOTAL_YES_80_97 | 1 | 102 | 8 | 2026-12-03..2026-12-11 | -6.33% | -1.60 |
| C07_NBA_1Q_TOTAL_YES_80_97 | 2 | 177 | 7 | 2026-12-12..2026-12-18 | -1.65% | -1.13 |
| C07_NBA_1Q_TOTAL_YES_80_97 | 3 | 175 | 7 | 2026-12-19..2026-12-26 | -1.67% | -0.68 |
| C08_NBA_1Q_TOTAL_NO_80_97 | 1 | 109 | 8 | 2026-12-03..2026-12-11 | -2.53% | 1.11 |
| C08_NBA_1Q_TOTAL_NO_80_97 | 2 | 176 | 7 | 2026-12-12..2026-12-18 | -1.10% | -0.27 |
| C08_NBA_1Q_TOTAL_NO_80_97 | 3 | 178 | 7 | 2026-12-19..2026-12-26 | -4.04% | -0.46 |
| C09_NBA_1H_TEAMTOTAL_YES_80_97 | 1 | 156 | 8 | 2026-12-03..2026-12-11 | -0.96% | -1.04 |
| C09_NBA_1H_TEAMTOTAL_YES_80_97 | 2 | 260 | 8 | 2026-12-12..2026-12-19 | +1.89% | 1.70 |
| C09_NBA_1H_TEAMTOTAL_YES_80_97 | 3 | 230 | 7 | 2026-12-20..2026-12-26 | -0.54% | -0.86 |
| C10_NBA_1H_TEAMTOTAL_NO_80_97 | 1 | 158 | 8 | 2026-12-03..2026-12-11 | -0.48% | 0.71 |
| C10_NBA_1H_TEAMTOTAL_NO_80_97 | 2 | 246 | 8 | 2026-12-12..2026-12-19 | -3.45% | 0.44 |
| C10_NBA_1H_TEAMTOTAL_NO_80_97 | 3 | 223 | 7 | 2026-12-20..2026-12-26 | -5.17% | 0.11 |
| C11_NHL_1P_TOTAL_YES_80_97 | 1 | 51 | 7 | 2026-12-03..2026-12-09 | -2.74% | -0.74 |
| C11_NHL_1P_TOTAL_YES_80_97 | 2 | 52 | 7 | 2026-12-10..2026-12-16 | +0.18% | 1.14 |
| C11_NHL_1P_TOTAL_YES_80_97 | 3 | 61 | 7 | 2026-12-17..2026-12-26 | -4.72% | -1.28 |
| C12_NHL_1P_SPREAD_NO_80_97 | 1 | 100 | 7 | 2026-12-03..2026-12-09 | -7.38% | -1.74 |
| C12_NHL_1P_SPREAD_NO_80_97 | 2 | 102 | 7 | 2026-12-10..2026-12-16 | -1.23% | -0.85 |
| C12_NHL_1P_SPREAD_NO_80_97 | 3 | 121 | 7 | 2026-12-17..2026-12-26 | -3.08% | -0.98 |

## 6. Compressed-time distributions vs 0.25x/0.50x linear scaling
- Empirical early-period distributions come from settled team/player outcomes; linear scaling predicts early = t x full-game with t=0.25 (1Q) or t=0.50 (1H). Positive tail error means the empirical over-probability is higher than linear scaling.
| dataset | n | mean early | mean full | mean ratio | SD ratio | SD/t ratio | SD/sqrt(t) ratio |
|---|---|---|---|---|---|---|---|
| NBA_Q1_total | 344 | 56.17 | 226.12 | 0.248 | 0.441 | 1.765 | 0.883 |
| NBA_H1_total | 344 | 112.94 | 226.12 | 0.499 | 0.628 | 1.256 | 0.888 |
| NCAAB_H1_total | 27688 | 68.95 | 146.54 | 0.471 | 0.585 | 1.17 | 0.827 |
| NCAAF_Q1_total | 261 | 10.69 | 52.0 | 0.206 | 0.426 | 1.704 | 0.852 |
| NCAAF_H1_total | 261 | 26.79 | 52.0 | 0.515 | 0.701 | 1.402 | 0.992 |
| dataset | line | emp P(over) | lin-emp P(over) | lin-norm P(over) | sqrt-t norm P(over) | lin-emp err pp | lin-norm err pp | sqrt-t err pp |
|---|---|---|---|---|---|---|---|---|
| NBA_Q1_total | 40.5 | 0.974 | 1.000 | 1.000 | 0.959 | -2.6 | -2.6 | +1.5 |
| NBA_Q1_total | 45.5 | 0.916 | 0.991 | 0.992 | 0.884 | -7.6 | -7.6 | +3.1 |
| NBA_Q1_total | 50.5 | 0.759 | 0.901 | 0.905 | 0.744 | -14.2 | -14.6 | +1.5 |
| NBA_Q1_total | 55.5 | 0.494 | 0.584 | 0.588 | 0.545 | -9.0 | -9.4 | -5.0 |
| NBA_Q1_total | 60.5 | 0.291 | 0.186 | 0.194 | 0.333 | +10.5 | +9.6 | -4.3 |
| NBA_Q1_total | 65.5 | 0.137 | 0.026 | 0.026 | 0.165 | +11.0 | +11.1 | -2.9 |
| NBA_H1_total | 90.5 | 0.977 | 0.991 | 0.993 | 0.958 | -1.5 | -1.6 | +1.8 |
| NBA_H1_total | 100.5 | 0.860 | 0.913 | 0.914 | 0.832 | -5.2 | -5.3 | +2.8 |
| NBA_H1_total | 110.5 | 0.581 | 0.605 | 0.609 | 0.578 | -2.3 | -2.8 | +0.3 |
| NBA_H1_total | 115.5 | 0.413 | 0.384 | 0.396 | 0.426 | +2.9 | +1.7 | -1.3 |
| NBA_H1_total | 120.5 | 0.256 | 0.201 | 0.210 | 0.284 | +5.5 | +4.6 | -2.8 |
| NCAAB_H1_total | 55.5 | 0.889 | 0.975 | 0.968 | 0.905 | -8.6 | -7.9 | -1.6 |
| NCAAB_H1_total | 60.5 | 0.773 | 0.912 | 0.909 | 0.827 | -13.9 | -13.6 | -5.4 |
| NCAAB_H1_total | 65.5 | 0.612 | 0.781 | 0.791 | 0.717 | -16.9 | -18.0 | -10.5 |
| NCAAB_H1_total | 70.5 | 0.431 | 0.589 | 0.614 | 0.581 | -15.8 | -18.3 | -15.0 |
| NCAAB_H1_total | 75.5 | 0.270 | 0.381 | 0.408 | 0.435 | -11.1 | -13.7 | -16.4 |
| NCAAB_H1_total | 80.5 | 0.149 | 0.210 | 0.225 | 0.297 | -6.1 | -7.6 | -14.8 |
| NCAAF_Q1_total | 3.5 | 0.812 | 1.000 | 0.987 | 0.868 | -18.8 | -17.5 | -5.5 |
| NCAAF_Q1_total | 7.5 | 0.571 | 0.897 | 0.902 | 0.741 | -32.6 | -33.1 | -17.0 |
| NCAAF_Q1_total | 10.5 | 0.395 | 0.674 | 0.722 | 0.615 | -28.0 | -32.7 | -22.1 |
| NCAAF_Q1_total | 14.5 | 0.211 | 0.337 | 0.362 | 0.430 | -12.6 | -15.2 | -21.9 |
| NCAAF_Q1_total | 17.5 | 0.153 | 0.146 | 0.145 | 0.299 | +0.8 | +0.8 | -14.5 |
| NCAAF_H1_total | 14.5 | 0.839 | 0.920 | 0.912 | 0.830 | -8.0 | -7.2 | +0.9 |
| NCAAF_H1_total | 20.5 | 0.655 | 0.693 | 0.741 | 0.676 | -3.8 | -8.6 | -2.1 |
| NCAAF_H1_total | 24.5 | 0.517 | 0.548 | 0.570 | 0.550 | -3.1 | -5.3 | -3.2 |
| NCAAF_H1_total | 28.5 | 0.406 | 0.356 | 0.385 | 0.418 | +5.0 | +2.1 | -1.2 |
| NCAAF_H1_total | 34.5 | 0.222 | 0.149 | 0.159 | 0.240 | +7.3 | +6.3 | -1.8 |

**NBA 2026-27 locked starters (starter & >=20 min, player-games=3190):** mean ratio Q1/full pts=0.260, H1/full pts=0.508; SD ratio Q1=0.395, H1=0.584 (vs 0.25 linear / 0.50 linear).
| 1Q/1H template | Q1 emp | Q1 lin | Q1 err pp | H1 emp | H1 lin | H1 err pp |
|---|---|---|---|---|---|---|
| 1+ PTS | 0.830 | 0.957 | -12.7 | 0.953 | 0.990 | -3.7 |
| 2+ PTS | 0.816 | 0.840 | -2.4 | 0.948 | 0.957 | -0.9 |
| 4+ PTS | 0.512 | 0.487 | +2.4 | 0.829 | 0.840 | -1.1 |
| 8+ PTS | 0.160 | 0.050 | +11.0 | 0.511 | 0.487 | +2.4 |
| 15+ PTS | 0.011 | 0.000 | +1.1 | 0.118 | 0.073 | +4.5 |
| 1+ REB | 0.744 | 0.694 | +5.0 | 0.907 | 0.924 | -1.7 |
| 2+ REB | 0.430 | 0.264 | +16.6 | 0.721 | 0.694 | +2.7 |
| 4+ REB | 0.097 | 0.012 | +8.6 | 0.332 | 0.264 | +6.8 |
| 1+ AST | 0.595 | 0.450 | +14.5 | 0.785 | 0.776 | +0.9 |
| 2+ AST | 0.283 | 0.108 | +17.6 | 0.532 | 0.450 | +8.2 |
| 4+ AST | 0.043 | 0.002 | +4.1 | 0.176 | 0.108 | +6.8 |

**NHL 1P total ladder (settled periods) vs 0.25x/0.50x linear full-game totals** (full-game mean=6.38, SD=2.35, games=335):
| strike | games | emp P(over) | 0.25x norm | 0.50x norm | 0.25x err pp |
|---|---|---|---|---|---|
| 0.5 | 335 | 0.827 | 0.969 | 0.989 | -14.2 |
| 1.5 | 335 | 0.582 | 0.565 | 0.925 | +1.7 |
| 2.5 | 335 | 0.301 | 0.062 | 0.722 | +23.9 |

**Tail-error bootstrap 95% CIs (B=2000, row bootstrap on Agent37):**
| check | n | tail err pp | 95% CI pp |
|---|---|---|---|
| NBA_Q1_55.5 | 344 | -9.0 | [-14.8, -3.2] |
| NBA_H1_110.5 | 344 | -2.3 | [-7.6, +2.6] |
| NCAAB_H1_70.5 | 27688 | -15.8 | [-16.3, -15.2] |
| NCAAF_Q1_10.5 | 261 | -28.0 | [-34.9, -21.1] |
| NCAAF_H1_24.5 | 261 | -3.1 | [-8.8, +1.9] |

## 7. Blind recompute gate
- `C01_F3_NBA_PROP_YES_80_97`: result **REPRO_OK_NO_EDGE**, returncode 0, reproduction_ok=True, promotion_edge=FAIL, brier_skill_vs_market=-0.008340788839392488, split={'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-25)', 'train rows precede predictions: train_max 2026-04-12 00:00:00+00:00 < test_min 2026-12-03 00:00:00+00:00']}.

## 8. Maker diagnostic (CoS-064 guardrail 3)
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (cache rows=9989, maker rows=9989, arm=bid1c passive bid+1c capped at ask-1c): fill_rate=0.2510761838021824, y_fill=0.5103668261562998, y_all=0.5056562218440285, adverse_vs_all=0.004710604312271327, roi_fill_ceil=-0.017817406117155973, roi_uncond_ceil=-0.011569199940510212.
- Diagnostic only, single-leg shadow panel; fill-conditional adverse selection is priced in (strict min ask <= L pre-tip). No maker-priced ROI/EDGE claim.

## 9. Verdict & gate
- **Verdict: NO EDGE.** EDGE=False; final winners=[]; raw-gate winners=[].
- PASS requires every pre-registered gate plus `blind_recompute.py` PROMOTE_OK; zero false positives: no promotion without Maya's 6-gate audit and real Blaine's explicit approval. Dec 27+ and Dec 28-Feb 25 holdout remain sealed. Raw prediction dumps deleted after evaluator/blind.

## 10. Red-team checklist
- [x] Chronological split clean; train <= 2026-12-02, OOS 2026-12-03..2026-12-26 ET; no post-tip or holdout leakage.
- [x] Exact Kalshi fee ceil(0.07*p*(1-p)*100)/100; real top-of-book asks; no synthetic fair==ask rows.
- [x] Multiplicity: 12 pre-registered cells, BH q across all 12; every variant logged in frozen_evaluator ledger.
- [x] frozen_evaluator.py and blind_recompute.py rerun; raw prediction dumps deleted.
- [x] Research only: no bets, APIs, DB writes, live wiring, tracked report overwrite, commits or pushes.

## 11. Files
- `research/freebuff_runs/clone_early-resolution-1q-1h-yes-no.py`
- `research/freebuff_runs/clone_early-resolution-1q-1h-yes-no.json`
- `research/freebuff_runs/clone_early-resolution-1q-1h-yes-no.md`
