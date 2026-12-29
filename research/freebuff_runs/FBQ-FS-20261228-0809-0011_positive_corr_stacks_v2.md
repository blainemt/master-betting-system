# FBQ-FS-20261228-0809-0011 — Positive-correlation stacks II: new period, player-prop and NCAAB variants (walk-forward)
**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; research only).

Generated: 2026-12-29T02:18:24.346119+00:00; runtime 48.25s. Prior family best: MA-03 `1H total NO + 1Q total NO`. New pre-registered variants: 33 period + 10 prop + 8 NCAAB = 51. Every tested variant and fold is in `research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/multiple_testing_ledger.csv` (338 rows).

## 1. Strongest counterargument first
- **No variant survived the full gate.** Raw-gate winners with n>=50, >=15 dates, real-ask ROI>0 at both h=1 and h=0.834, date-cluster t>=3.0, global BH q<=0.05, game+date cluster CI lower>0 and Brier skill>0: **0**.
- **Independence-product pricing is not a real combo quote.** There is no real same-game 2-leg combo/RFQ quote panel for these new pairs. Instantaneous joint lift over the product of single-leg asks is a dependence diagnostic; under the conservative RFQ haircut h=0.834 the product benchmark is usually negative. Break-even h is reported for every real-ask OOS variant.
- **Post-game near-miss subsets are diagnostic, not tradable signals.** Conditioning on |actual-line|=0.5 or a 0.5 missed over uses final results; reported only because the task requested near-miss and inverse-side checks.
- **Multiple testing is large.** 338 ledger rows; 194 formal fold/OOS rows; global BH q<=0.05 passes: lift **66**, ROI **0**. Lift significance does not imply fee-/haircut-positive ROI.
- **Closest new candidate (not certified): `Q10_PRA3_UUU`** — 3-leg same-player points+rebounds+assists UNDER. Dec-2026 F3 real asks n=450 over 17 dates / 107 games: lift **1.233** (date CI [1.072, 1.442]), product-benchmark ROI **+41.25%** at h=1 (date CI [+5.56%, +70.73%]) and **+18.05%** at h=0.834, break-even h=0.705; historical F1/F2 lift 1.32/1.35. It fails the pre-registered gate: date-cluster t=1.53 (<3.0), global BH ROI q=0.609, only 17 dates, and product-of-asks is not a real combo quote. Forward-shadow candidate only; no EDGE claim.

## 2. Data, coverage and guardrails
- **Period panel (real Kalshi asks):** 61,484 tickers after spread<=0.05 over 49 ET dates (2026-11-06..2026-12-26); selected 85–95c legs per side = 9,284 (one per game x family x team x side closest to 88c). ET slate dates come from close_time UTC -> America/New_York in the loader; no raw UTC slicing; Nov 28–29 rows = 0; max date 2026-12-26 <= 2026-12-26.
- **F3 panel (Dec-2026 real Kalshi asks):** 57,566 side-rows, 28,827 tickers, 858 games, 18 ET dates (2026-12-03..2026-12-25); ET-date mismatch rows = 0; Nov 28–29 rows = 0; max spread 0.05; hits binary = True; coverage gate (>=15 dates, >=23k tickers) = **True**. Raw quote_time_log snapshots=593, results.jsonl binary rows=33,925.
- **F3 NBA prop join:** selected 8,175 legs (one per game x player x market x side closest to 0.5 ask, ask in [0.20,0.80]) over 17 dates; actuals joined from box for 7,917 legs for near-miss audit.
- **Historical NBA prop panel:** 73,109 player-game-market rows, seasons ['2024-25', '2023-24', '2025-26'], dates 2023-10-24..2026-04-12; real-vig consensus main only; `translated_main_fair` used=0.
- **NCAAB F3 panel:** 643 games with favorite spread rungs, 1281 total legs, 744 moneyline legs over 17 ET dates (2026-12-03..2026-12-23).
- **Guardrails:** zero bets/orders/APIs; zero SQLite opened; real Kalshi asks only; exact taker fee; no synthetic asks; no maker-priced ROI/EDGE claim (maker simulator run once as single-leg diagnostic only). Split audits: period chronological clean / no shared gids = True / True; NCAAB chronological clean / no shared gids = True / True.

## 3. Period-market variants — pooled walk-forward OOS (real asks, 85–95c legs)
OOS = last 60% of the 49 period date blocks (3 expanding folds F1/F2/F3 inside it); train = earlier dates. ROI columns use the independence-product benchmark (not a real combo quote); ROI h=.834 is the conservative RFQ retention stress. `q_lift` = BH q across all formal rows; `q_roi` = BH q across formal real-ask rows.

| variant | k | n | dates | games | mean q prod | joint | lift realized | lift vs q prod | lift vs ask prod | ROI h=1 | ROI h=.834 | break-even h | date t | date p | q lift | q ROI | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P32_MA03_1H1Q_BAND80_90_NO | 2 | 176 | 27 | 176 | 0.700 | 0.795 | 1.096 | 1.137 | 1.110 | +8.21% | -8.86% | 0.919 | 1.21 | 0.119 | 0.003 | 0.609 | 0.028 |
| P17_1H1Q2Q_3LEG_YES | 3 | 147 | 25 | 147 | 0.663 | 0.769 | 1.129 | 1.159 | 1.113 | +8.17% | -8.90% | 0.917 | 0.76 | 0.229 | 0.003 | 1.000 | 0.018 |
| P18_1H1Q2Q_3LEG_NO | 3 | 158 | 27 | 158 | 0.658 | 0.747 | 1.113 | 1.134 | 1.089 | +6.20% | -10.56% | 0.936 | 0.31 | 0.378 | 0.003 | 1.000 | 0.019 |
| P07_2H4Q_TOT_YES | 2 | 121 | 22 | 121 | 0.760 | 0.843 | 1.068 | 1.110 | 1.074 | +5.19% | -16.19% | 0.950 | -0.09 | 0.537 | 0.018 | 1.000 | n/a |
| P19_1HTEAM1H_YES | 2 | 303 | 26 | 157 | 0.760 | 0.838 | 1.048 | 1.104 | 1.073 | +5.17% | -12.07% | 0.951 | 0.82 | 0.211 | 0.003 | 1.000 | 0.016 |
| P21_1HTEAM1Q_YES | 2 | 295 | 25 | 153 | 0.762 | 0.834 | 1.034 | 1.094 | 1.066 | +4.60% | -12.88% | 0.956 | 0.24 | 0.407 | 0.003 | 1.000 | 0.020 |
| P20_1HTEAM1H_NO | 2 | 311 | 27 | 164 | 0.750 | 0.814 | 1.075 | 1.085 | 1.054 | +3.31% | -13.61% | 0.968 | 1.87 | 0.037 | 0.003 | 1.000 | 0.008 |
| P06_2H3Q_TOT_NO | 2 | 136 | 26 | 136 | 0.747 | 0.809 | 1.066 | 1.083 | 1.046 | +2.55% | -15.07% | 0.975 | 0.32 | 0.377 | 0.014 | 1.000 | -0.094 |
| P05_2H3Q_TOT_YES | 2 | 121 | 20 | 121 | 0.756 | 0.810 | 1.045 | 1.071 | 1.037 | +1.52% | -19.31% | 0.985 | 0.06 | 0.475 | 0.041 | 1.000 | n/a |
| P33_MA03_1H1Q_BAND90_97_NO | 2 | 177 | 27 | 177 | 0.852 | 0.887 | 1.046 | 1.041 | 1.013 | +0.10% | -98.29% | 0.999 | 1.45 | 0.080 | 0.003 | 1.000 | -0.005 |
| P16_1H2H_TOT_MIXED_NY | 2 | 115 | 21 | 115 | 0.755 | 0.791 | 0.996 | 1.048 | 1.018 | -0.17% | -16.75% | 1.002 | 0.20 | 0.420 | 0.330 | 1.000 | n/a |
| P30_NHL2P3P_YES | 2 | 164 | 26 | 164 | 0.810 | 0.841 | 1.007 | 1.039 | 1.012 | -0.70% | -56.58% | 1.007 | 0.93 | 0.181 | 0.429 | 1.000 | -0.076 |
| P11_2Q4Q_TOT_YES | 2 | 120 | 25 | 120 | 0.758 | 0.792 | 1.005 | 1.045 | 1.012 | -0.82% | -20.47% | 1.008 | 0.25 | 0.402 | 0.586 | 1.000 | 0.006 |
| P26_1HSPREAD1H_NO | 2 | 183 | 28 | 183 | 0.754 | 0.781 | 1.016 | 1.036 | 1.011 | -0.99% | -16.61% | 1.010 | 0.24 | 0.407 | 0.167 | 1.000 | -0.003 |
| P23_1HTEAM1H_MIXED_YN | 2 | 300 | 26 | 156 | 0.756 | 0.783 | 0.985 | 1.036 | 1.008 | -1.19% | -17.75% | 1.012 | -0.34 | 0.632 | 0.003 | 1.000 | -0.010 |
| P22_1HTEAM1Q_NO | 2 | 303 | 26 | 161 | 0.753 | 0.779 | 1.058 | 1.034 | 1.006 | -1.28% | -18.46% | 1.013 | 0.28 | 0.389 | 0.003 | 1.000 | -0.005 |
| P09_1Q3Q_TOT_YES | 2 | 143 | 26 | 143 | 0.759 | 0.783 | 1.025 | 1.032 | 1.002 | -1.60% | -19.15% | 1.016 | 0.11 | 0.458 | 0.116 | 1.000 | -0.008 |
| P27_1QSPREAD1Q_YES | 2 | 185 | 27 | 185 | 0.761 | 0.778 | 1.021 | 1.023 | 0.999 | -2.00% | -17.98% | 1.020 | -0.93 | 0.819 | 1.000 | 1.000 | 0.001 |
| P08_2H4Q_TOT_NO | 2 | 142 | 27 | 142 | 0.749 | 0.775 | 1.051 | 1.034 | 0.998 | -2.13% | -19.62% | 1.022 | -0.39 | 0.651 | 0.008 | 1.000 | -0.010 |
| P12_2Q4Q_TOT_NO | 2 | 136 | 26 | 136 | 0.757 | 0.779 | 1.002 | 1.030 | 0.997 | -2.16% | -22.55% | 1.022 | 1.03 | 0.155 | 0.661 | 1.000 | -0.134 |
| P03_3Q4Q_TOT_YES | 2 | 139 | 28 | 139 | 0.757 | 0.777 | 0.992 | 1.027 | 0.994 | -2.81% | -18.82% | 1.029 | -0.58 | 0.717 | 1.000 | 1.000 | -0.003 |
| P01_1Q2Q_TOT_YES | 2 | 148 | 25 | 148 | 0.761 | 0.770 | 0.983 | 1.012 | 0.984 | -3.40% | -19.94% | 1.036 | -1.04 | 0.845 | 1.000 | 1.000 | -0.001 |
| P15_1H2H_TOT_MIXED_YN | 2 | 131 | 27 | 131 | 0.753 | 0.763 | 0.999 | 1.013 | 0.982 | -3.70% | -20.37% | 1.038 | 0.05 | 0.479 | 0.699 | 1.000 | -0.023 |
| P24_1HTEAM1Q_MIXED_YN | 2 | 294 | 25 | 152 | 0.760 | 0.765 | 0.983 | 1.006 | 0.981 | -3.88% | -20.70% | 1.041 | -0.68 | 0.750 | 0.003 | 1.000 | -0.054 |
| P10_1Q3Q_TOT_NO | 2 | 144 | 26 | 144 | 0.752 | 0.757 | 1.005 | 1.006 | 0.978 | -4.04% | -21.21% | 1.043 | -0.52 | 0.696 | 0.610 | 1.000 | -0.004 |
| P14_1H1Q_TOT_MIXED_NY | 2 | 175 | 27 | 175 | 0.757 | 0.760 | 0.981 | 1.003 | 0.978 | -4.04% | -20.29% | 1.043 | -1.25 | 0.888 | 0.003 | 1.000 | 0.002 |
| P02_1Q2Q_TOT_NO | 2 | 158 | 27 | 158 | 0.759 | 0.759 | 0.996 | 1.000 | 0.973 | -4.25% | -22.43% | 1.045 | -0.88 | 0.807 | 0.897 | 1.000 | -0.002 |
| P25_1HSPREAD1H_YES | 2 | 186 | 28 | 186 | 0.757 | 0.758 | 0.993 | 1.001 | 0.976 | -4.38% | -19.46% | 1.046 | -0.03 | 0.513 | 0.432 | 1.000 | -0.005 |
| P31_NHL1P2P3P_3LEG_YES | 3 | 108 | 25 | 108 | 0.693 | 0.704 | 1.053 | 1.016 | 0.976 | -4.85% | -19.86% | 1.056 | -0.17 | 0.567 | 0.075 | 1.000 | -0.067 |
| P28_1QSPREAD1Q_NO | 2 | 187 | 27 | 187 | 0.758 | 0.743 | 0.990 | 0.981 | 0.958 | -6.06% | -20.88% | 1.067 | -0.34 | 0.631 | 1.000 | 1.000 | -0.021 |
| P29_NHL1P3P_YES | 2 | 111 | 25 | 111 | 0.772 | 0.757 | 1.029 | 0.980 | 0.955 | -6.47% | -22.11% | 1.069 | -0.91 | 0.815 | 0.205 | 1.000 | -0.040 |
| P13_1H1Q_TOT_MIXED_YN | 2 | 178 | 27 | 178 | 0.758 | 0.742 | 0.978 | 0.978 | 0.954 | -6.64% | -21.91% | 1.074 | -1.13 | 0.865 | 0.003 | 1.000 | -0.022 |
| P04_3Q4Q_TOT_NO | 2 | 148 | 28 | 148 | 0.749 | 0.716 | 0.996 | 0.957 | 0.925 | -9.33% | -26.25% | 1.112 | -1.41 | 0.916 | 0.893 | 1.000 | 0.014 |

- Per-fold (F1/F2/F3/OOS) metrics for every variant are in `results.json` (`period_variants`) and the ledger CSV.

## 4. NBA same-player cross-stat stacks (new pairs + 3-leg PRA)
Historical F1/F2 use real-vig consensus quotes (no real asks; dependence & calibration only, no ROI claim). F3 uses Dec-2026 real Kalshi asks (ask band 0.20-0.80, one rung per game x player x market x side closest to 0.5). Mixed cells (OU/UO) are negative-direction controls.

| variant | fold | n | dates | games | joint | lift realized | lift CI date | p lift | Brier skill | ROI h=1 | ROI h=.834 | q lift panel | q ROI panel |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Q01_TPM_REB_OO | F1 | 5788 | 160 | 433 | 0.235 | 1.067 | [1.037,1.102] | 0.0005 | 0.000 | n/a | n/a | 0.001 | nan |
| Q01_TPM_REB_OO | F2 | 5396 | 159 | 425 | 0.233 | 1.069 | [1.035,1.101] | 0.0005 | 0.000 | n/a | n/a | 0.001 | nan |
| Q01_TPM_REB_OO | F3 | 784 | 17 | 109 | 0.173 | 1.089 | [1.011,1.154] | 0.0145 | -0.000 | -7.87% | -23.03% | 0.024 | 1.000 |
| Q02_TPM_REB_UU | F1 | 5788 | 160 | 433 | 0.296 | 1.053 | [1.028,1.077] | 0.0005 | 0.003 | n/a | n/a | 0.001 | nan |
| Q02_TPM_REB_UU | F2 | 5396 | 159 | 425 | 0.300 | 1.053 | [1.029,1.078] | 0.0005 | 0.007 | n/a | n/a | 0.001 | nan |
| Q02_TPM_REB_UU | F3 | 745 | 17 | 109 | 0.309 | 1.035 | [1.000,1.069] | 0.0245 | 0.005 | +8.08% | -9.59% | 0.035 | 0.680 |
| Q03_TPM_REB_OU | F1 | 5788 | 160 | 433 | 0.222 | 0.937 | [0.907,0.968] | 0.0005 | 0.002 | n/a | n/a | 0.001 | nan |
| Q03_TPM_REB_OU | F2 | 5396 | 159 | 425 | 0.224 | 0.937 | [0.907,0.966] | 0.0005 | 0.002 | n/a | n/a | 0.001 | nan |
| Q03_TPM_REB_OU | F3 | 769 | 17 | 109 | 0.216 | 0.944 | [0.881,1.012] | 0.0490 | -0.003 | -15.34% | -29.23% | 0.057 | 1.000 |
| Q04_TPM_REB_UO | F1 | 5788 | 160 | 433 | 0.247 | 0.943 | [0.916,0.970] | 0.0005 | -0.002 | n/a | n/a | 0.001 | nan |
| Q04_TPM_REB_UO | F2 | 5396 | 159 | 425 | 0.243 | 0.942 | [0.915,0.968] | 0.0005 | -0.000 | n/a | n/a | 0.001 | nan |
| Q04_TPM_REB_UO | F3 | 756 | 17 | 109 | 0.192 | 0.928 | [0.877,0.980] | 0.0050 | 0.013 | -29.11% | -40.73% | 0.017 | 1.000 |
| Q05_TPM_AST_OO | F1 | 5688 | 160 | 433 | 0.233 | 1.056 | [1.028,1.084] | 0.0010 | 0.000 | n/a | n/a | 0.001 | nan |
| Q05_TPM_AST_OO | F2 | 5106 | 159 | 425 | 0.232 | 1.063 | [1.032,1.092] | 0.0005 | 0.000 | n/a | n/a | 0.001 | nan |
| Q05_TPM_AST_OO | F3 | 556 | 17 | 109 | 0.198 | 1.103 | [0.984,1.218] | 0.0515 | -0.007 | -5.35% | -20.91% | 0.057 | 1.000 |
| Q06_TPM_AST_UU | F1 | 5688 | 160 | 433 | 0.294 | 1.044 | [1.021,1.065] | 0.0005 | 0.005 | n/a | n/a | 0.001 | nan |
| Q06_TPM_AST_UU | F2 | 5106 | 159 | 425 | 0.297 | 1.048 | [1.026,1.072] | 0.0005 | 0.006 | n/a | n/a | 0.001 | nan |
| Q06_TPM_AST_UU | F3 | 512 | 17 | 109 | 0.289 | 1.071 | [1.013,1.121] | 0.0080 | -0.003 | -2.86% | -18.74% | 0.018 | 1.000 |
| Q07_TPM_AST_OU | F1 | 5688 | 160 | 433 | 0.225 | 0.948 | [0.922,0.974] | 0.0005 | 0.001 | n/a | n/a | 0.001 | nan |
| Q07_TPM_AST_OU | F2 | 5106 | 159 | 425 | 0.224 | 0.943 | [0.915,0.969] | 0.0005 | 0.002 | n/a | n/a | 0.001 | nan |
| Q07_TPM_AST_OU | F3 | 535 | 17 | 109 | 0.185 | 0.879 | [0.794,0.982] | 0.0090 | 0.005 | -29.77% | -41.30% | 0.018 | 1.000 |
| Q08_TPM_AST_UO | F1 | 5688 | 160 | 433 | 0.248 | 0.952 | [0.929,0.977] | 0.0005 | 0.000 | n/a | n/a | 0.001 | nan |
| Q08_TPM_AST_UO | F2 | 5106 | 159 | 425 | 0.246 | 0.948 | [0.923,0.972] | 0.0005 | 0.000 | n/a | n/a | 0.001 | nan |
| Q08_TPM_AST_UO | F3 | 534 | 17 | 109 | 0.217 | 0.945 | [0.877,1.011] | 0.0630 | 0.003 | -14.59% | -28.58% | 0.063 | 1.000 |
| Q09_PRA3_OOO | F1 | 6191 | 160 | 433 | 0.146 | 1.289 | [1.220,1.353] | 0.0005 | 0.003 | n/a | n/a | 0.001 | nan |
| Q09_PRA3_OOO | F2 | 5589 | 159 | 425 | 0.149 | 1.328 | [1.266,1.392] | 0.0005 | 0.006 | n/a | n/a | 0.001 | nan |
| Q09_PRA3_OOO | F3 | 489 | 17 | 108 | 0.084 | 1.291 | [1.124,1.517] | 0.0005 | 0.000 | -10.52% | -25.33% | 0.005 | 1.000 |
| Q10_PRA3_UUU | F1 | 6191 | 160 | 433 | 0.181 | 1.318 | [1.266,1.375] | 0.0005 | 0.018 | n/a | n/a | 0.001 | nan |
| Q10_PRA3_UUU | F2 | 5589 | 159 | 425 | 0.186 | 1.345 | [1.290,1.402] | 0.0005 | 0.023 | n/a | n/a | 0.001 | nan |
| Q10_PRA3_UUU | F3 | 450 | 17 | 107 | 0.204 | 1.233 | [1.072,1.442] | 0.0025 | 0.017 | +41.25% | +18.05% | 0.012 | 0.135 |

- Prior work already found strong positive dependence for pts+tpm (OO lift ~1.56) and same-player pairs; these new pairs confirm whether the dependence extends to tpm+reb, tpm+ast and 3-leg PRA. Dependence is expected from shared minutes/usage; it is not by itself a mispricing edge.

## 5. NCAAB same-game favorite-spread / moneyline + total stacks (Dec-2026 real asks)
| variant | fold | n | dates | games | joint | lift realized | ROI h=1 | ROI h=.834 | break-even h | date t | p lift | q lift panel | q ROI panel | Brier skill |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| N01_FAVSPREAD_TOT_YY | F1 | 153 | 4 | 153 | 0.209 | 1.055 | +27.06% | +6.21% | 0.784 | 0.97 | 0.1679 | 0.934 | 1.000 | -0.007 |
| N01_FAVSPREAD_TOT_YY | F2 | 119 | 4 | 119 | 0.193 | 0.864 | -36.13% | -46.58% | n/a | -1.02 | 0.9380 | 0.938 | 1.000 | -0.002 |
| N01_FAVSPREAD_TOT_YY | F3 | 124 | 3 | 124 | 0.177 | 0.994 | -20.08% | -33.19% | 1.255 | 0.54 | 0.6987 | 0.934 | 1.000 | 0.006 |
| N01_FAVSPREAD_TOT_YY | OOS | 396 | 11 | 396 | 0.194 | 0.974 | -6.67% | -21.96% | 1.072 | 0.78 | 0.6362 | 0.934 | 1.000 | -0.001 |
| N02_FAVSPREAD_TOT_YN | F1 | 153 | 4 | 153 | 0.163 | 1.047 | -10.68% | -25.40% | 1.121 | -0.40 | 0.7091 | 0.934 | 1.000 | 0.000 |
| N02_FAVSPREAD_TOT_YN | F2 | 119 | 4 | 119 | 0.168 | 1.229 | -0.76% | -17.03% | 1.008 | -0.26 | 0.9370 | 0.938 | 1.000 | 0.000 |
| N02_FAVSPREAD_TOT_YN | F3 | 124 | 3 | 124 | 0.169 | 1.015 | -15.35% | -29.27% | 1.184 | -1.43 | 0.6042 | 0.934 | 1.000 | 0.003 |
| N02_FAVSPREAD_TOT_YN | OOS | 396 | 11 | 396 | 0.167 | 1.084 | -9.16% | -24.10% | 1.102 | -1.29 | 0.8976 | 0.938 | 1.000 | 0.001 |
| N03_FAVSPREAD_TOT_NY | F1 | 153 | 4 | 153 | 0.307 | 0.956 | -21.85% | -34.55% | 1.286 | -1.79 | 0.0525 | 0.934 | 1.000 | -0.006 |
| N03_FAVSPREAD_TOT_NY | F2 | 118 | 4 | 118 | 0.407 | 1.078 | +10.10% | -7.73% | 0.906 | 0.34 | 0.8251 | 0.938 | 1.000 | -0.045 |
| N03_FAVSPREAD_TOT_NY | F3 | 124 | 3 | 124 | 0.315 | 1.016 | -13.68% | -27.68% | 1.162 | -0.42 | 0.6952 | 0.934 | 1.000 | -0.001 |
| N03_FAVSPREAD_TOT_NY | OOS | 395 | 11 | 395 | 0.339 | 1.015 | -9.74% | -24.38% | 1.110 | -0.92 | 0.6307 | 0.934 | 1.000 | -0.025 |
| N04_FAVSPREAD_TOT_NN | F1 | 153 | 4 | 153 | 0.248 | 0.982 | -26.76% | -38.68% | 1.374 | -4.32 | 0.6897 | 0.934 | 1.000 | -0.018 |
| N04_FAVSPREAD_TOT_NN | F2 | 118 | 4 | 118 | 0.203 | 0.870 | -28.51% | -40.17% | 1.405 | -3.96 | 0.9155 | 0.938 | 1.000 | -0.004 |
| N04_FAVSPREAD_TOT_NN | F3 | 124 | 3 | 124 | 0.282 | 0.976 | -5.16% | -20.60% | 1.055 | 0.39 | 0.7091 | 0.934 | 1.000 | -0.001 |
| N04_FAVSPREAD_TOT_NN | OOS | 395 | 11 | 395 | 0.246 | 0.950 | -20.50% | -33.45% | 1.263 | -2.61 | 0.8631 | 0.938 | 1.000 | -0.019 |
| N05_ML_TOT_YY | F1 | 97 | 4 | 97 | 0.443 | 0.978 | -10.29% | -24.73% | 1.118 | -1.04 | 0.7091 | 0.934 | 1.000 | -0.013 |
| N05_ML_TOT_YY | F2 | 69 | 4 | 69 | 0.507 | 0.998 | +2.49% | -13.98% | 0.975 | 0.54 | 0.5687 | 0.934 | 1.000 | -0.005 |
| N05_ML_TOT_YY | F3 | 58 | 3 | 58 | 0.397 | 1.006 | -17.94% | -31.09% | 1.225 | -0.41 | 0.2954 | 0.934 | 1.000 | 0.001 |
| N05_ML_TOT_YY | OOS | 224 | 11 | 224 | 0.451 | 0.989 | -8.34% | -23.07% | 1.093 | -0.60 | 0.6712 | 0.934 | 1.000 | -0.006 |
| N06_ML_TOT_YN | F1 | 97 | 4 | 97 | 0.330 | 1.034 | -18.62% | -31.84% | 1.234 | -2.56 | 0.7576 | 0.934 | 1.000 | 0.002 |
| N06_ML_TOT_YN | F2 | 69 | 4 | 69 | 0.333 | 0.996 | -9.79% | -24.44% | 1.112 | -1.97 | 0.4273 | 0.934 | 1.000 | 0.005 |
| N06_ML_TOT_YN | F3 | 58 | 3 | 58 | 0.431 | 0.980 | +25.54% | +5.29% | 0.791 | 6.04 | 0.2834 | 0.934 | 0.016 | -0.011 |
| N06_ML_TOT_YN | OOS | 224 | 11 | 224 | 0.357 | 1.009 | -4.47% | -19.96% | 1.048 | -0.80 | 0.6317 | 0.934 | 1.000 | 0.000 |
| N07_ML_TOT_NY | F1 | 97 | 4 | 97 | 0.113 | 1.098 | -40.46% | -50.28% | n/a | -3.15 | 0.6982 | 0.934 | 1.000 | -0.060 |
| N07_ML_TOT_NY | F2 | 69 | 4 | 69 | 0.087 | 1.010 | -57.89% | -64.87% | n/a | -2.82 | 0.5912 | 0.934 | 1.000 | -0.025 |
| N07_ML_TOT_NY | F3 | 58 | 3 | 58 | 0.052 | 0.956 | -28.01% | -39.89% | 1.391 | -0.65 | 0.2387 | 0.934 | 1.000 | 0.055 |
| N07_ML_TOT_NY | OOS | 224 | 11 | 224 | 0.089 | 1.058 | -42.60% | -52.09% | n/a | -2.98 | 0.6627 | 0.934 | 1.000 | -0.025 |
| N08_ML_TOT_NN | F1 | 97 | 4 | 97 | 0.062 | 0.851 | -68.42% | -73.64% | n/a | -2.55 | 0.7591 | 0.934 | 1.000 | -0.072 |
| N08_ML_TOT_NN | F2 | 69 | 4 | 69 | 0.058 | 1.022 | -31.70% | -43.00% | 1.466 | -1.64 | 0.4333 | 0.934 | 1.000 | -0.024 |
| N08_ML_TOT_NN | F3 | 58 | 3 | 58 | 0.069 | 1.143 | -64.40% | -70.27% | n/a | -4.56 | 0.2714 | 0.934 | 1.000 | -0.001 |
| N08_ML_TOT_NN | OOS | 224 | 11 | 224 | 0.062 | 0.953 | -56.06% | -63.32% | n/a | -4.42 | 0.6367 | 0.934 | 1.000 | -0.069 |

## 6. Calibration
Joint calibration compares the independence baseline (`p_ind` = product of chosen-side market mids/quotes) with the train-fold constant log-lift model (`p_dep = sigmoid(logit(p_ind)+c)`). `brier_skill_vs_market` uses `p_dep` vs the market baseline (product of asks for real-ask panels; product of consensus quotes for historical folds). ΔBrier = Brier(ind) − Brier(dep); positive means the dependence model helps.

| panel | fold | variant | n train | n test | c log-lift | Brier ind | Brier dep | Brier mkt | ΔBrier | p(ΔBrier>0) | q calib |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| period | OOS | P32_MA03_1H1Q_BAND80_90_NO | 128 | 176 | 0.750 | 0.1708 | 0.1631 | 0.1678 | 0.0077 | 0.1349 | 0.891 |
| period | OOS | P18_1H1Q2Q_3LEG_NO | 102 | 158 | 0.589 | 0.1996 | 0.1920 | 0.1957 | 0.0077 | 0.1939 | 1.000 |
| period | OOS | P17_1H1Q2Q_3LEG_YES | 60 | 147 | 0.217 | 0.1876 | 0.1801 | 0.1833 | 0.0076 | 0.0190 | 0.456 |
| period | OOS | P19_1HTEAM1H_YES | 47 | 303 | 0.649 | 0.1413 | 0.1356 | 0.1378 | 0.0057 | 0.1469 | 0.891 |
| period | OOS | P21_1HTEAM1Q_YES | 47 | 295 | 0.332 | 0.1445 | 0.1394 | 0.1422 | 0.0051 | 0.0360 | 0.576 |
| period | OOS | P20_1HTEAM1H_NO | 106 | 311 | 0.340 | 0.1561 | 0.1519 | 0.1532 | 0.0042 | 0.0595 | 0.714 |
| props_f3 | F3 | Q10_PRA3_UUU | 17641 | 450 | 0.454 | 0.1497 | 0.1465 | 0.1489 | 0.0032 | 0.1249 | 0.891 |
| props_f3 | F3 | Q02_TPM_REB_UU | 16834 | 745 | 0.208 | 0.1840 | 0.1826 | 0.1836 | 0.0014 | 0.1484 | 0.891 |
| period | OOS | P04_3Q4Q_TOT_NO | 75 | 148 | -0.197 | 0.2041 | 0.2031 | 0.2060 | 0.0010 | 0.3393 | 1.000 |
| props_f3 | F3 | Q04_TPM_REB_UO | 16834 | 756 | -0.095 | 0.1310 | 0.1300 | 0.1318 | 0.0010 | 0.0015 | 0.072 |
| period | OOS | P11_2Q4Q_TOT_YES | 25 | 120 | 0.118 | 0.1637 | 0.1628 | 0.1638 | 0.0009 | 0.2799 | 1.000 |
| period | OOS | P26_1HSPREAD1H_NO | 137 | 183 | 0.157 | 0.1711 | 0.1704 | 0.1699 | 0.0007 | 0.3283 | 1.000 |
| period | OOS | P33_MA03_1H1Q_BAND90_97_NO | 117 | 177 | 0.582 | 0.1007 | 0.1003 | 0.0998 | 0.0004 | 0.4363 | 1.000 |
| props_f3 | F3 | Q07_TPM_AST_OU | 16081 | 535 | -0.095 | 0.1274 | 0.1273 | 0.1279 | 0.0002 | 0.3378 | 1.000 |
| props_f3 | F3 | Q09_PRA3_OOO | 17641 | 489 | 0.228 | 0.0696 | 0.0695 | 0.0695 | 0.0001 | 0.4173 | 1.000 |
| props_f3 | F3 | Q08_TPM_AST_UO | 16081 | 534 | -0.040 | 0.1483 | 0.1482 | 0.1487 | 0.0001 | 0.2319 | 1.000 |
| ncaab | OOS | N02_FAVSPREAD_TOT_YN | 240 | 396 | 0.019 | 0.1289 | 0.1289 | 0.1290 | 0.0000 | 0.4183 | 1.000 |
| period | OOS | P14_1H1Q_TOT_MIXED_NY | 133 | 175 | 0.013 | 0.1832 | 0.1832 | 0.1836 | 0.0000 | 0.4518 | 1.000 |
| props_f3 | F3 | Q01_TPM_REB_OO | 16834 | 784 | -0.016 | 0.1278 | 0.1278 | 0.1278 | -0.0000 | 0.4858 | 1.000 |
| ncaab | OOS | N06_ML_TOT_YN | 145 | 224 | -0.034 | 0.2147 | 0.2147 | 0.2147 | -0.0000 | 0.4788 | 1.000 |
| period | OOS | P22_1HTEAM1Q_NO | 100 | 303 | 0.328 | 0.1740 | 0.1740 | 0.1732 | -0.0000 | 0.4923 | 1.000 |
| ncaab | OOS | N01_FAVSPREAD_TOT_YY | 240 | 396 | -0.081 | 0.1403 | 0.1404 | 0.1403 | -0.0001 | 0.5742 | 1.000 |
| period | OOS | P10_1Q3Q_TOT_NO | 87 | 144 | 0.133 | 0.1848 | 0.1851 | 0.1844 | -0.0003 | 0.5517 | 1.000 |
| period | OOS | P03_3Q4Q_TOT_YES | 32 | 139 | 0.223 | 0.1700 | 0.1703 | 0.1698 | -0.0003 | 0.5302 | 1.000 |
| props_f3 | F3 | Q06_TPM_AST_UU | 16081 | 512 | 0.157 | 0.1710 | 0.1713 | 0.1708 | -0.0003 | 0.6157 | 1.000 |

- Full calibration summary (`research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/calibration_summary.csv`) and reliability bins (`research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/calibration_bins.csv`). Marginal market prices are near-calibrated on these cells; the dependence model's gain is largest where joint lift is largest, but a positive Brier skill vs the product-of-asks baseline does not survive fees/haircut when the product already embeds vig.

## 7. Near-miss lines and inverse side (post-game diagnostics only)
`near_miss_any`: at least one leg landed exactly 0.5 from its line. `near_miss_missed_over`: at least one leg's over missed by 0.5 (actual = line − 0.5). Each row tests the stack side and its inverse side (flip every leg's side using opposite-side prices). These subsets use final results and are not pregame strategies; no ROI/EDGE claim is made from them.

| panel | fold | subset | variant | leg set | n | joint | lift | p two-sided | q near-miss | ROI h=1 |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
| period | OOS | near_miss_any | P01_1Q2Q_TOT_YES|inv | inv | 17 | 0.000 | 0.000 | 0.0010 | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P01_1Q2Q_TOT_YES|inv | inv | 8 | 0.000 | 0.000 | 0.0010 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P01_1Q2Q_TOT_YES|side | side | 17 | 0.529 | 0.905 | 0.0280 | 1.000 | -33.01% |
| period | OOS | near_miss_missed_over | P01_1Q2Q_TOT_YES|side | side | 8 | 0.000 | 0.000 | 0.0010 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P02_1Q2Q_TOT_NO|inv | inv | 19 | 0.053 | 0.792 | 0.6891 | 1.000 | +136.48% |
| period | OOS | near_miss_missed_over | P02_1Q2Q_TOT_NO|inv | inv | 10 | 0.000 | nan | nan | 1.000 | -100.00% |
| period | OOS | near_miss_any | P02_1Q2Q_TOT_NO|side | side | 19 | 0.526 | 0.974 | 0.7516 | 1.000 | -33.63% |
| period | OOS | near_miss_missed_over | P02_1Q2Q_TOT_NO|side | side | 10 | 1.000 | 1.000 | 1.0000 | 1.000 | +26.10% |
| period | OOS | near_miss_any | P13_1H1Q_TOT_MIXED_YN|inv | inv | 16 | 0.000 | 0.000 | 0.0010 | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P13_1H1Q_TOT_MIXED_YN|inv | inv | 8 | 0.000 | nan | nan | 1.000 | -100.00% |
| period | OOS | near_miss_any | P13_1H1Q_TOT_MIXED_YN|side | side | 16 | 0.438 | 0.848 | 0.0860 | 1.000 | -44.85% |
| period | OOS | near_miss_missed_over | P13_1H1Q_TOT_MIXED_YN|side | side | 8 | 0.500 | 1.000 | 1.0000 | 1.000 | -36.84% |
| period | OOS | near_miss_any | P14_1H1Q_TOT_MIXED_NY|inv | inv | 17 | 0.000 | 0.000 | 0.0015 | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P14_1H1Q_TOT_MIXED_NY|inv | inv | 9 | 0.000 | nan | nan | 1.000 | -100.00% |
| period | OOS | near_miss_any | P14_1H1Q_TOT_MIXED_NY|side | side | 17 | 0.588 | 0.966 | 0.6837 | 1.000 | -25.71% |
| period | OOS | near_miss_missed_over | P14_1H1Q_TOT_MIXED_NY|side | side | 9 | 0.333 | 1.000 | 1.0000 | 1.000 | -58.70% |
| period | OOS | near_miss_any | P15_1H2H_TOT_MIXED_YN|inv | inv | 13 | 0.077 | 0.650 | 0.2652 | 1.000 | +268.67% |
| period | OOS | near_miss_missed_over | P15_1H2H_TOT_MIXED_YN|inv | inv | 6 | 0.000 | nan | nan | 1.000 | -100.00% |
| period | OOS | near_miss_any | P15_1H2H_TOT_MIXED_YN|side | side | 13 | 0.385 | 0.903 | 0.3308 | 1.000 | -51.39% |
| period | OOS | near_miss_missed_over | P15_1H2H_TOT_MIXED_YN|side | side | 6 | 0.333 | 1.000 | 1.0000 | 1.000 | -57.31% |
| period | OOS | near_miss_any | P16_1H2H_TOT_MIXED_NY|inv | inv | 5 | 0.000 | nan | nan | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P16_1H2H_TOT_MIXED_NY|inv | inv | 4 | 0.000 | nan | nan | 1.000 | -100.00% |
| period | OOS | near_miss_any | P16_1H2H_TOT_MIXED_NY|side | side | 5 | 0.400 | 1.000 | 1.0000 | 1.000 | -47.89% |
| period | OOS | near_miss_missed_over | P16_1H2H_TOT_MIXED_NY|side | side | 4 | 0.250 | 1.000 | 1.0000 | 1.000 | -67.24% |
| period | OOS | near_miss_any | P17_1H1Q2Q_3LEG_YES|inv | inv | 21 | 0.000 | 0.000 | 0.0010 | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P17_1H1Q2Q_3LEG_YES|inv | inv | 11 | 0.000 | 0.000 | 0.0010 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P17_1H1Q2Q_3LEG_YES|side | side | 21 | 0.429 | 1.107 | 0.3778 | 1.000 | -38.56% |
| period | OOS | near_miss_missed_over | P17_1H1Q2Q_3LEG_YES|side | side | 11 | 0.000 | 0.000 | 0.0010 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P18_1H1Q2Q_3LEG_NO|inv | inv | 22 | 0.045 | 4.033 | 0.6708 | 1.000 | +1261.57% |
| period | OOS | near_miss_missed_over | P18_1H1Q2Q_3LEG_NO|inv | inv | 12 | 0.000 | nan | nan | 1.000 | -100.00% |
| period | OOS | near_miss_any | P18_1H1Q2Q_3LEG_NO|side | side | 22 | 0.455 | 0.989 | 0.8856 | 1.000 | -35.04% |
| period | OOS | near_miss_missed_over | P18_1H1Q2Q_3LEG_NO|side | side | 12 | 0.833 | 0.992 | 1.0000 | 1.000 | +19.09% |
| props_f3 | F3 | near_miss_any | Q01_TPM_REB_OO|inv | inv | 488 | 0.363 | 1.010 | 0.6777 | 1.000 | +18.03% |
| props_f3 | F3 | near_miss_missed_over | Q01_TPM_REB_OO|inv | inv | 314 | 0.564 | 0.927 | 0.0010 | 0.003 | +83.53% |
| props_f3 | F3 | near_miss_any | Q01_TPM_REB_OO|side | side | 488 | 0.164 | 1.023 | 0.6817 | 1.000 | -0.74% |
| props_f3 | F3 | near_miss_missed_over | Q01_TPM_REB_OO|side | side | 314 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q02_TPM_REB_UU|inv | inv | 463 | 0.188 | 0.980 | 0.7196 | 1.000 | -19.64% |
| props_f3 | F3 | near_miss_missed_over | Q02_TPM_REB_UU|inv | inv | 293 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q02_TPM_REB_UU|side | side | 463 | 0.311 | 0.988 | 0.7366 | 1.000 | +25.73% |
| props_f3 | F3 | near_miss_missed_over | Q02_TPM_REB_UU|side | side | 293 | 0.491 | 0.888 | 0.0010 | 0.003 | +98.81% |
| props_f3 | F3 | near_miss_any | Q03_TPM_REB_OU|inv | inv | 477 | 0.252 | 1.011 | 0.8216 | 1.000 | -12.93% |
| props_f3 | F3 | near_miss_missed_over | Q03_TPM_REB_OU|inv | inv | 306 | 0.314 | 1.200 | 0.0010 | 0.003 | +14.13% |
| props_f3 | F3 | near_miss_any | Q03_TPM_REB_OU|side | side | 477 | 0.241 | 1.011 | 0.8036 | 1.000 | +3.30% |
| props_f3 | F3 | near_miss_missed_over | Q03_TPM_REB_OU|side | side | 306 | 0.167 | 1.457 | 0.0010 | 0.003 | -19.35% |
| props_f3 | F3 | near_miss_any | Q04_TPM_REB_UO|inv | inv | 477 | 0.285 | 0.979 | 0.4528 | 0.763 | +0.90% |
| props_f3 | F3 | near_miss_missed_over | Q04_TPM_REB_UO|inv | inv | 300 | 0.197 | 1.364 | 0.0010 | 0.003 | -24.83% |
| props_f3 | F3 | near_miss_any | Q04_TPM_REB_UO|side | side | 477 | 0.195 | 0.970 | 0.5137 | 0.850 | -16.61% |
| props_f3 | F3 | near_miss_missed_over | Q04_TPM_REB_UO|side | side | 300 | 0.267 | 1.245 | 0.0010 | 0.003 | +18.56% |
| props_f3 | F3 | near_miss_any | Q05_TPM_AST_OO|inv | inv | 349 | 0.309 | 1.050 | 0.2849 | 0.506 | +1.14% |
| props_f3 | F3 | near_miss_missed_over | Q05_TPM_AST_OO|inv | inv | 195 | 0.554 | 0.923 | 0.0010 | 0.003 | +81.23% |
| props_f3 | F3 | near_miss_any | Q05_TPM_AST_OO|side | side | 349 | 0.223 | 1.071 | 0.2839 | 0.506 | +6.58% |
| props_f3 | F3 | near_miss_missed_over | Q05_TPM_AST_OO|side | side | 195 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q06_TPM_AST_UU|inv | inv | 330 | 0.273 | 1.072 | 0.0550 | 0.116 | +1.19% |
| props_f3 | F3 | near_miss_missed_over | Q06_TPM_AST_UU|inv | inv | 177 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q06_TPM_AST_UU|side | side | 330 | 0.264 | 1.075 | 0.0530 | 0.116 | -0.02% |
| props_f3 | F3 | near_miss_missed_over | Q06_TPM_AST_UU|side | side | 177 | 0.492 | 0.890 | 0.0010 | 0.003 | +86.68% |
| props_f3 | F3 | near_miss_any | Q07_TPM_AST_OU|inv | inv | 341 | 0.261 | 0.913 | 0.0440 | 0.101 | -5.21% |
| props_f3 | F3 | near_miss_missed_over | Q07_TPM_AST_OU|inv | inv | 192 | 0.302 | 1.200 | 0.0010 | 0.003 | +13.07% |
| props_f3 | F3 | near_miss_any | Q07_TPM_AST_OU|side | side | 341 | 0.191 | 0.885 | 0.0440 | 0.101 | -19.57% |
| props_f3 | F3 | near_miss_missed_over | Q07_TPM_AST_OU|side | side | 192 | 0.167 | 1.433 | 0.0010 | 0.003 | -24.45% |

- All near-miss rows (including inverse-side rows) are in the ledger CSV. Rows with n<30 are underpowered and get p=1.0 in near-miss BH. Period near-miss actual join coverage and prop near-miss coverage are in `results.json` under `coverage`. Period near-miss subsets are small (n≈4-21), so they are descriptive only.

## 8. Multiple-testing ledger and frozen evaluator
- **Ledger:** `research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/multiple_testing_ledger.csv` has **338 rows**: 194 formal fold/OOS variant rows, 96 near-miss/inverse rows, 48 calibration rows. Global BH q<=0.05 over formal rows: lift **66**, ROI **0**; min q lift = 0.0030, min q ROI = 0.0870.
- **Per-panel BH:** period: formal rows 132, lift sig 40, ROI sig 0; props_hist: formal rows 20, lift sig 20, ROI sig 0; props_f3: formal rows 10, lift sig 7, ROI sig 0; ncaab: formal rows 32, lift sig 0, ROI sig 1.
- **frozen_evaluator:** 51 primary OOS variants logged to the append-only experiment log (study `FBQ-FS-20261228-0809-0011`, family `positive_correlation_stacks`); compact evals in `research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/evals/`. Label sanity failures: 0.
- **blind_recompute:** not run because no variant passed the pre-registered raw gate (n>=50, dates>=15, ROI>0 at h=1 and h=.834, date t>=3, global BH q<=0.05, cluster CI lower>0, Brier skill>0).
- **CoS-064 maker diagnostic (single-leg shadow panel only):** shadow rows=9989, maker rows=9989, fill_rate=0.2510761838021824, y_fill=0.5103668261562998, roi_fill_ceil=-0.017817406117155973, adverse_vs_all=0.004710604312271327. No same-game pair tickets exist in shadow_sim; no maker-priced ROI/EDGE claim.

## 9. Interpretation, limitations and next branch
- **What the data show:** new same-game positive-correlation stacks show the expected positive dependence (lift > 1) in several same-side quarter/half totals and same-player cross-stat pairs (tpm+reb, tpm+ast, 3-leg PRA), and negative dependence in mixed-side controls; NCAAB favorite-spread/moneyline+total mixes are weak/mixed (0 of 32 formal rows significant after BH). With real Kalshi asks, the independence-product benchmark plus exact taker fee removes the apparent return for nearly all cells; only `Q10_PRA3_UUU` remains positive at h=0.834 (+18.1%) but fails the gate (date t=1.53, global BH q=0.61, 17 dates) and is not a real combo quote.
- **Near-miss / inverse side:** the near-miss subsets mostly shrink lift toward 1 (or mechanically zero out the same-side joint when an over misses by 0.5); inverse-side cells are post-game selected and should not be read as tradable inverse signals. Pregame-observable inverse sides are already represented by the opposite-side variants.
- **Why no EDGE claim:** (1) no real combo/RFQ quote panel for the new pairs, so product-of-asks is only a benchmark; (2) RFQ haircut can exceed the small dependence lift; (3) multiplicity across 51 pre-registered variants; (4) single 2026-27 season for period/NCAAB evaluation.
- **Next branch:** (a) collect real same-game combo/RFQ quotes for these new pair cells across 15+ ET dates and test whether the market's combo ask already embeds the dependence; (b) freeze the pre-registered best period/quarter families for forward shadow after 2026-12-26 without touching holdout; (c) combine dependence lift with a calibrated joint model only if real combo quotes show mispricing, and then add the mandatory fill-conditional maker simulation before any maker claim.

## 10. Files
- Report: `research/freebuff_runs/FBQ-FS-20261228-0809-0011_positive_corr_stacks_v2.md`
- Script: `research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_study.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/results.json`
- Ledger CSV: `research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/multiple_testing_ledger.csv`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/calibration_summary.csv`
- Calibration bins: `research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/calibration_bins.csv`
- Frozen-evaluator evals: `research/freebuff_runs/fbq_fs_20261228_0809_0011_v2_work/evals/eval_*.json`
- Temp prediction CSVs deleted after frozen_evaluator/blind checks (disk hygiene); shared input parquet files were not modified.
