# FBQ-FS-20261228-1901-0035 — Positive-correlation stacks III: new period winner/spread/total and player-prop triple/4-leg variants (walk-forward)
**Verdict: CANDIDATE EDGE — NOT PROMOTED (requires Maya 6-gate audit + real Blaine approval)** (`EDGE=True`, `DEPLOYABLE_FIX=False`; research only).

Generated: 2026-12-29T08:18:51.582862+00:00; runtime 12.22s. Prior family best: MA-03 `1H total NO + 1Q total NO`. New pre-registered variants: 28 period + 8 prop = 36. Every tested variant and fold is in `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/multiple_testing_ledger.csv` (300 rows).

## 1. Strongest counterargument first
- **Raw-gate pass is not deployable edge.** Pre-registered raw gate (n>=50, dates>=15, real-ask ROI>0 at h=1 and h=0.834, date-cluster t>=3.0, global BH q<=0.05, game+date cluster CI lower>0, Brier skill>0): **2 / 36** primary OOS variants passed: `Q12_PRT3_UUU, Q18_PRAT4_UUUU`. After `blind_recompute.py`: **2** reached PROMOTE_OK: `Q12_PRT3_UUU, Q18_PRAT4_UUUU`. This is a candidate edge only, NOT promoted and NOT deployable; it needs Maya 6-gate audit, real Blaine approval, and a real same-game combo/RFQ quote test.
- **Both winners are same-player all-UNDER stacks in F3 only (17 dates).** Q12 is pts+reb+tpm under; Q18 is pts+reb+ast+tpm under. Historical F1/F2 use real-vig consensus quotes (no real asks), so they confirm dependence/calibration but not real-ask profitability. The all-OVER counterparts have high lift too, but Q11 has date-cluster t=2.59 and Q17 t=1.38, so only the under side cleared the t>=3 gate; 17 dates can be dominated by a few slates.
- **Independence-product pricing is not a real combo quote.** There is no real same-game 2-4 leg combo/RFQ quote panel for these new pairs. Instantaneous joint lift over the product of single-leg asks is a dependence diagnostic; under the conservative RFQ haircut h=0.834 the product benchmark is usually negative for period variants, though both prop winners remain strongly positive (Q12 +53.0%, Q18 +114.2%) because their product-of-three/four cost is tiny. Break-even h is reported for every real-ask OOS variant.
- **Post-game near-miss subsets are diagnostic, not tradable signals.** Conditioning on |actual-line|=0.5 or a 0.5 missed over uses final results; reported only because the task requested near-miss and inverse-side checks.
- **Multiple testing is large.** 300 ledger rows; 136 formal fold/OOS rows; global BH q<=0.05 passes: lift **38**, ROI **4**. Lift significance does not imply fee-/haircut-positive ROI.
- **Closest period variant (not certified): `P61_1Q1H2Q_WIN_3LEG_NO`** — OOS n=81 over 24 dates / 81 games: lift **1.453**, product-benchmark ROI **+10.20%** at h=1 and **-7.64%** at h=0.834, break-even h=0.905, date-cluster t=1.76. No period variant passed; no period EDGE claim.
- **CANDIDATE (blind PASS, not promoted): `Q18_PRAT4_UUUU`** — F3 real asks n=342 over 17 dates / 106 games: joint 0.173 vs product-of-asks mean 0.0861; lift **1.813** (date CI [1.545, 2.164], p=0.0010); product-benchmark ROI **+156.62%** at h=1 and **+114.23%** at h=0.834, break-even h=0.386, date-cluster t=3.09, Brier skill 0.060, global q_lift=0.0024, q_roi=0.0200.
- **CANDIDATE (blind PASS, not promoted): `Q12_PRT3_UUU`** — F3 real asks n=614 over 17 dates / 109 games: joint 0.238 vs product-of-asks mean 0.1457; lift **1.514** (date CI [1.350, 1.689], p=0.0010); product-benchmark ROI **+83.03%** at h=1 and **+53.00%** at h=0.834, break-even h=0.542, date-cluster t=3.55, Brier skill 0.051, global q_lift=0.0024, q_roi=0.0200.
- **not certified: `Q11_PRT3_OOO`** — F3 real asks n=650 over 17 dates / 109 games: joint 0.132 vs product-of-asks mean 0.0807; lift **1.904** (date CI [1.577, 2.297], p=0.0010); product-benchmark ROI **+85.96%** at h=1 and **+55.22%** at h=0.834, break-even h=0.536, date-cluster t=2.59, Brier skill 0.024, global q_lift=0.0024, q_roi=0.0200.
- **not certified: `Q17_PRAT4_OOOO`** — F3 real asks n=387 over 17 dates / 106 games: joint 0.067 vs product-of-asks mean 0.0332; lift **2.722** (date CI [1.806, 3.659], p=0.0010); product-benchmark ROI **+82.60%** at h=1 and **+52.32%** at h=0.834, break-even h=0.547, date-cluster t=1.38, Brier skill 0.029, global q_lift=0.0024, q_roi=0.4369.

## 2. Data, coverage and guardrails
- **Period panel (real Kalshi asks):** 61,484 tickers after spread<=0.05 over 49 ET dates (2026-11-06..2026-12-26); selected legs: main 85–95c = 9,267 (one per game x family x team x side closest to 88c); winner 60–95c = 3,079 (3-way winner quotes sit near 50c; wider band pre-registered, target 85c, TIE excluded). ET slate dates come from close_time UTC -> America/New_York in the loader; no raw UTC slicing; Nov 28–29 rows = 0; max date 2026-12-26 <= 2026-12-26. actual period map entries loaded from _panel_2026.pkl = 466.
- **F3 panel (Dec-2026 real Kalshi asks):** 57,566 side-rows, 28,827 tickers, 858 games, 18 ET dates (2026-12-03..2026-12-25); ET-date mismatch rows = 0; Nov 28–29 rows = 0; max spread 0.05; hits binary = True; coverage gate (>=15 dates, >=23k tickers) = **True**. Raw quote_time_log snapshots=600, results.jsonl binary rows=33,925.
- **F3 NBA prop join:** selected 8,175 legs (one per game x player x market x side closest to 0.5 ask, ask in [0.20,0.80]) over 17 dates; actuals joined from box for 7,917 legs for near-miss audit.
- **Historical NBA prop panel:** 73,109 player-game-market rows, seasons ['2024-25', '2023-24', '2025-26'], dates 2023-10-24..2026-04-12; real-vig consensus main only; `translated_main_fair` used=0.
- **Compute offload (CoS-108):** heavy joins/walk-forward/cluster bootstraps ran on Agent37 Tier 2 sandbox (`agent37_env=True`); local box only ran lightweight frozen_evaluator logging, blind check (if needed), maker diagnostic and report formatting.
- **Guardrails:** zero bets/orders/APIs; zero SQLite opened; real Kalshi asks only; exact taker fee; no synthetic asks; no maker-priced ROI/EDGE claim (maker simulator run once as single-leg diagnostic only). Split audits: period chronological clean / no shared gids = True / True; hist train before test / F3 after history = True / True.

## 3. Period-market variants — pooled walk-forward OOS (real asks)
OOS = last 60% of the 49 period date blocks (3 expanding folds F1/F2/F3 inside it); train = earlier dates. Main-leg variants use 85–95c legs; WIN variants use the wider 60–95c band. ROI columns use the independence-product benchmark (not a real combo quote); ROI h=.834 is the conservative RFQ retention stress. `q_lift` = BH q across all formal rows; `q_roi` = BH q across formal real-ask rows.

| variant | k | n | dates | games | mean q prod | joint | lift realized | lift vs q prod | lift vs ask prod | ROI h=1 | ROI h=.834 | break-even h | date t | date p | q lift | q ROI | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P61_1Q1H2Q_WIN_3LEG_NO | 3 | 81 | 24 | 81 | 0.284 | 0.333 | 1.453 | 1.173 | 1.131 | +10.20% | -7.64% | 0.905 | 1.76 | 0.046 | 0.005 | 1.000 | -0.007 |
| P52_1Q1H_WIN_SAME_NO | 2 | 94 | 25 | 94 | 0.447 | 0.489 | 1.289 | 1.095 | 1.074 | +4.90% | -11.93% | 0.952 | 1.04 | 0.155 | 0.002 | 1.000 | 0.000 |
| P46_1HTEAM2Q_TOT_YES | 2 | 268 | 24 | 138 | 0.758 | 0.825 | 1.016 | 1.088 | 1.055 | +3.68% | -13.76% | 0.964 | 1.36 | 0.093 | 0.065 | 0.829 | 0.018 |
| P34_1H2Q_TOT_YES | 2 | 154 | 26 | 154 | 0.758 | 0.825 | 1.073 | 1.088 | 1.056 | +3.59% | -14.63% | 0.965 | 1.47 | 0.077 | 0.002 | 1.000 | 0.010 |
| P48_1Q1H_SPREAD_SAME_NO | 2 | 354 | 27 | 180 | 0.756 | 0.799 | 1.060 | 1.057 | 1.033 | +1.36% | -14.63% | 0.987 | 0.86 | 0.198 | 0.002 | 1.000 | 0.002 |
| P38_2Q2H_TOT_YES | 2 | 110 | 19 | 110 | 0.759 | 0.809 | 1.009 | 1.066 | 1.032 | +1.32% | -18.15% | 0.987 | 1.99 | 0.031 | 0.468 | 1.000 | n/a |
| P35_1H2Q_TOT_NO | 2 | 165 | 28 | 165 | 0.755 | 0.800 | 1.015 | 1.059 | 1.028 | +1.06% | -17.21% | 0.989 | -0.15 | 0.557 | 0.451 | 1.000 | 0.006 |
| P60_NHL1P2P3P_WIN_3LEG_NO | 3 | 267 | 26 | 176 | 0.311 | 0.341 | 1.152 | 1.095 | 1.050 | +0.01% | -16.21% | 1.000 | -0.02 | 0.509 | 0.022 | 1.000 | -0.001 |
| P41_1H3Q_TOT_NO | 2 | 150 | 27 | 150 | 0.749 | 0.787 | 1.016 | 1.050 | 1.019 | -0.16% | -16.56% | 1.002 | 0.44 | 0.334 | 0.180 | 1.000 | -0.011 |
| P57_NHL1P2P_WIN_SAME_NO | 2 | 360 | 26 | 210 | 0.456 | 0.483 | 1.048 | 1.061 | 1.033 | -0.62% | -16.58% | 1.007 | -0.47 | 0.680 | 0.077 | 1.000 | -0.004 |
| P37_1Q2H_TOT_NO | 2 | 125 | 26 | 125 | 0.752 | 0.784 | 1.003 | 1.042 | 1.013 | -0.72% | -16.38% | 1.007 | 0.32 | 0.378 | 0.687 | 1.000 | -0.022 |
| P50_2Q1H_SPREAD_SAME_NO | 2 | 313 | 27 | 165 | 0.756 | 0.786 | 1.037 | 1.039 | 1.013 | -0.77% | -17.36% | 1.008 | -0.53 | 0.698 | 0.006 | 1.000 | -0.001 |
| P39_2Q2H_TOT_NO | 2 | 124 | 25 | 124 | 0.749 | 0.782 | 0.985 | 1.044 | 1.009 | -0.89% | -18.08% | 1.009 | 0.79 | 0.219 | 1.000 | 1.000 | -0.199 |
| P47_1HTEAM2Q_TOT_NO | 2 | 289 | 26 | 150 | 0.752 | 0.779 | 1.016 | 1.036 | 1.003 | -1.56% | -18.08% | 1.016 | -0.21 | 0.581 | 0.180 | 1.000 | 0.002 |
| P36_1Q2H_TOT_YES | 2 | 110 | 19 | 110 | 0.761 | 0.782 | 0.995 | 1.027 | 0.998 | -2.01% | -18.35% | 1.021 | 0.60 | 0.279 | 1.000 | 1.000 | n/a |
| P44_2Q3Q_TOT_YES | 2 | 132 | 26 | 132 | 0.757 | 0.780 | 1.019 | 1.031 | 0.998 | -2.16% | -21.27% | 1.022 | 0.46 | 0.324 | 0.245 | 1.000 | -0.004 |
| P43_1H4Q_TOT_NO | 2 | 146 | 28 | 146 | 0.753 | 0.774 | 1.008 | 1.028 | 0.997 | -2.26% | -18.33% | 1.023 | -0.05 | 0.518 | 0.543 | 1.000 | -0.032 |
| P40_1H3Q_TOT_YES | 2 | 149 | 27 | 149 | 0.757 | 0.765 | 1.029 | 1.011 | 0.981 | -3.81% | -20.27% | 1.040 | 0.20 | 0.421 | 0.110 | 1.000 | -0.005 |
| P45_2Q3Q_TOT_NO | 2 | 136 | 24 | 136 | 0.752 | 0.757 | 0.990 | 1.008 | 0.975 | -4.19% | -21.42% | 1.045 | -0.29 | 0.615 | 1.000 | 1.000 | -0.014 |
| P42_1H4Q_TOT_YES | 2 | 136 | 27 | 136 | 0.758 | 0.765 | 0.990 | 1.009 | 0.979 | -4.23% | -23.64% | 1.045 | -0.43 | 0.664 | 1.000 | 1.000 | -0.009 |
| P59_NHL2P3P_WIN_SAME_NO | 2 | 269 | 26 | 177 | 0.449 | 0.454 | 1.060 | 1.011 | 0.979 | -6.13% | -21.22% | 1.067 | -0.72 | 0.760 | 0.080 | 1.000 | -0.001 |
| P49_1Q2Q_SPREAD_SAME_NO | 2 | 297 | 26 | 158 | 0.758 | 0.741 | 0.978 | 0.977 | 0.952 | -6.68% | -22.06% | 1.075 | -0.92 | 0.817 | 1.000 | 1.000 | 0.002 |
| P58_NHL1P3P_WIN_SAME_NO | 2 | 269 | 26 | 177 | 0.456 | 0.454 | 1.032 | 0.995 | 0.968 | -6.90% | -21.87% | 1.076 | -0.74 | 0.767 | 0.355 | 1.000 | -0.001 |
| P55_1H2H_WIN_SAME_YES | 2 | 42 | 14 | 42 | 0.429 | 0.405 | 1.097 | 0.943 | 0.919 | -10.93% | -25.18% | 1.126 | -0.24 | 0.594 | 0.200 | 1.000 | n/a |
| P54_1Q2Q_WIN_SAME_NO | 2 | 81 | 24 | 81 | 0.410 | 0.333 | 0.951 | 0.813 | 0.791 | -23.81% | -35.97% | 1.319 | 0.13 | 0.449 | 1.000 | 1.000 | 0.022 |
| P51_1Q1H_WIN_SAME_YES | 2 | 47 | 18 | 47 | 0.437 | 0.362 | 1.158 | 0.828 | 0.812 | -24.84% | -36.86% | 1.337 | -0.70 | 0.752 | 0.180 | 1.000 | -0.091 |
| P53_1Q2Q_WIN_SAME_YES | 2 | 25 | 14 | 25 | 0.397 | 0.320 | 0.855 | 0.807 | 0.785 | -26.40% | -38.17% | 1.369 | -1.49 | 0.920 | 1.000 | 1.000 | -0.018 |
| P56_1H2H_WIN_SAME_NO | 2 | 77 | 25 | 77 | 0.438 | 0.325 | 0.886 | 0.741 | 0.720 | -30.93% | -41.97% | 1.462 | -3.61 | 0.999 | 1.000 | 1.000 | n/a |

- Per-fold (F1/F2/F3/OOS) metrics for every variant are in `results.json` (`period_variants`) and the ledger CSV.

## 4. NBA same-player cross-stat triples and 4-leg stacks (new)
Historical F1/F2 use real-vig consensus quotes (no real asks; dependence & calibration only, no ROI claim). F3 uses Dec-2026 real Kalshi asks (ask band 0.20-0.80, one rung per game x player x market x side closest to 0.5). Markets: pts/reb/ast/tpm; O=yes over side, U=no under side.

| variant | fold | n | dates | games | joint | lift realized | lift CI date | p lift | Brier skill | ROI h=1 | ROI h=.834 | q lift panel | q ROI panel |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Q11_PRT3_OOO | F1 | 5777 | 160 | 433 | 0.188 | 1.764 | [1.692,1.838] | 0.0005 | 0.032 | n/a | n/a | 0.000 | n/a |
| Q11_PRT3_OOO | F2 | 5393 | 159 | 425 | 0.190 | 1.794 | [1.725,1.869] | 0.0005 | 0.032 | n/a | n/a | 0.000 | n/a |
| Q11_PRT3_OOO | F3 | 650 | 17 | 109 | 0.132 | 1.904 | [1.577,2.297] | 0.0005 | 0.024 | +85.96% | +55.22% | 0.001 | 0.001 |
| Q12_PRT3_UUU | F1 | 5777 | 160 | 433 | 0.235 | 1.620 | [1.567,1.679] | 0.0005 | 0.054 | n/a | n/a | 0.000 | n/a |
| Q12_PRT3_UUU | F2 | 5393 | 159 | 425 | 0.243 | 1.663 | [1.610,1.716] | 0.0005 | 0.065 | n/a | n/a | 0.000 | n/a |
| Q12_PRT3_UUU | F3 | 614 | 17 | 109 | 0.238 | 1.514 | [1.350,1.689] | 0.0005 | 0.051 | +83.03% | +53.00% | 0.001 | 0.001 |
| Q13_PAT3_OOO | F1 | 5682 | 160 | 433 | 0.177 | 1.665 | [1.592,1.737] | 0.0005 | 0.023 | n/a | n/a | 0.000 | n/a |
| Q13_PAT3_OOO | F2 | 5105 | 159 | 425 | 0.182 | 1.720 | [1.639,1.798] | 0.0005 | 0.026 | n/a | n/a | 0.000 | n/a |
| Q13_PAT3_OOO | F3 | 489 | 17 | 109 | 0.135 | 1.843 | [1.515,2.126] | 0.0005 | 0.039 | +68.07% | +40.29% | 0.001 | 0.017 |
| Q14_PAT3_UUU | F1 | 5682 | 160 | 433 | 0.225 | 1.545 | [1.494,1.599] | 0.0005 | 0.048 | n/a | n/a | 0.000 | n/a |
| Q14_PAT3_UUU | F2 | 5105 | 159 | 425 | 0.232 | 1.592 | [1.536,1.652] | 0.0005 | 0.056 | n/a | n/a | 0.000 | n/a |
| Q14_PAT3_UUU | F3 | 447 | 17 | 108 | 0.224 | 1.501 | [1.380,1.665] | 0.0005 | 0.016 | +75.76% | +46.92% | 0.001 | 0.002 |
| Q15_RAT3_OOO | F1 | 5657 | 160 | 433 | 0.128 | 1.203 | [1.141,1.262] | 0.0005 | 0.001 | n/a | n/a | 0.000 | n/a |
| Q15_RAT3_OOO | F2 | 5084 | 159 | 425 | 0.126 | 1.207 | [1.134,1.279] | 0.0005 | 0.000 | n/a | n/a | 0.000 | n/a |
| Q15_RAT3_OOO | F3 | 437 | 17 | 108 | 0.087 | 1.397 | [1.164,1.637] | 0.0005 | 0.001 | -5.34% | -21.00% | 0.001 | 0.618 |
| Q16_RAT3_UUU | F1 | 5657 | 160 | 433 | 0.175 | 1.204 | [1.152,1.260] | 0.0005 | 0.012 | n/a | n/a | 0.000 | n/a |
| Q16_RAT3_UUU | F2 | 5084 | 159 | 425 | 0.182 | 1.231 | [1.179,1.287] | 0.0005 | 0.017 | n/a | n/a | 0.000 | n/a |
| Q16_RAT3_UUU | F3 | 392 | 17 | 109 | 0.202 | 1.206 | [1.074,1.315] | 0.0015 | 0.016 | +34.30% | +12.23% | 0.001 | 0.038 |
| Q17_PRAT4_OOOO | F1 | 5655 | 160 | 433 | 0.100 | 1.949 | [1.818,2.087] | 0.0005 | 0.018 | n/a | n/a | 0.000 | n/a |
| Q17_PRAT4_OOOO | F2 | 5083 | 159 | 425 | 0.103 | 2.018 | [1.869,2.171] | 0.0005 | 0.020 | n/a | n/a | 0.000 | n/a |
| Q17_PRAT4_OOOO | F3 | 387 | 17 | 106 | 0.067 | 2.722 | [1.806,3.659] | 0.0005 | 0.029 | +82.60% | +52.32% | 0.001 | 0.034 |
| Q18_PRAT4_UUUU | F1 | 5655 | 160 | 433 | 0.143 | 1.897 | [1.792,2.003] | 0.0005 | 0.044 | n/a | n/a | 0.000 | n/a |
| Q18_PRAT4_UUUU | F2 | 5083 | 159 | 425 | 0.152 | 2.005 | [1.905,2.115] | 0.0005 | 0.056 | n/a | n/a | 0.000 | n/a |
| Q18_PRAT4_UUUU | F3 | 342 | 17 | 106 | 0.173 | 1.813 | [1.545,2.164] | 0.0005 | 0.060 | +156.62% | +114.23% | 0.001 | 0.001 |

- These extend same-player dependence to 3-leg triples containing tpm and to 4-leg PRA+tpm stacks. Dependence is expected from shared minutes/usage; it is not by itself a mispricing edge.

## 5. Calibration
Joint calibration compares the independence baseline (`p_ind` = product of chosen-side market mids/quotes) with the train-fold constant log-lift model (`p_dep = sigmoid(logit(p_ind)+c)`). `brier_skill_vs_market` uses `p_dep` vs the market baseline (product of asks for real-ask panels; product of consensus quotes for historical folds). ΔBrier = Brier(ind) − Brier(dep); positive means the dependence model helps.

| panel | fold | variant | n train | n test | c log-lift | Brier ind | Brier dep | Brier mkt | ΔBrier | p(ΔBrier>0) | q calib |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| props_f3 | F3 | Q12_PRT3_UUU | 16755 | 614 | 0.766 | 0.1714 | 0.1615 | 0.1702 | 0.0099 | 0.0050 | 0.080 |
| props_f3 | F3 | Q18_PRAT4_UUUU | 15980 | 342 | 0.909 | 0.1387 | 0.1295 | 0.1377 | 0.0092 | 0.0380 | 0.211 |
| period | OOS | P46_1HTEAM2Q_TOT_YES | 26 | 268 | 0.406 | 0.1508 | 0.1459 | 0.1485 | 0.0049 | 0.0395 | 0.211 |
| props_f3 | F3 | Q13_PAT3_OOO | 16034 | 489 | 0.480 | 0.1059 | 0.1011 | 0.1052 | 0.0049 | 0.0020 | 0.064 |
| period | OOS | P34_1H2Q_TOT_YES | 61 | 154 | 0.237 | 0.1485 | 0.1447 | 0.1462 | 0.0038 | 0.0645 | 0.258 |
| props_f3 | F3 | Q14_PAT3_UUU | 16034 | 447 | 0.672 | 0.1605 | 0.1569 | 0.1595 | 0.0036 | 0.2019 | 0.538 |
| props_f3 | F3 | Q11_PRT3_OOO | 16755 | 650 | 0.550 | 0.1104 | 0.1072 | 0.1099 | 0.0031 | 0.0825 | 0.265 |
| props_f3 | F3 | Q16_RAT3_UUU | 15998 | 392 | 0.367 | 0.1440 | 0.1409 | 0.1432 | 0.0031 | 0.0505 | 0.231 |
| period | OOS | P54_1Q2Q_WIN_SAME_NO | 71 | 81 | -0.067 | 0.2269 | 0.2246 | 0.2296 | 0.0022 | 0.1224 | 0.356 |
| period | OOS | P35_1H2Q_TOT_NO | 111 | 165 | 0.388 | 0.1643 | 0.1622 | 0.1632 | 0.0022 | 0.3283 | 0.700 |
| props_f3 | F3 | Q17_PRAT4_OOOO | 15980 | 387 | 0.609 | 0.0605 | 0.0585 | 0.0602 | 0.0020 | 0.0830 | 0.265 |
| period | OOS | P48_1Q1H_SPREAD_SAME_NO | 264 | 354 | 0.141 | 0.1628 | 0.1612 | 0.1616 | 0.0016 | 0.0375 | 0.211 |
| period | OOS | P50_2Q1H_SPREAD_SAME_NO | 135 | 313 | 0.122 | 0.1681 | 0.1673 | 0.1671 | 0.0008 | 0.2359 | 0.581 |
| period | OOS | P47_1HTEAM2Q_TOT_NO | 84 | 289 | 0.206 | 0.1739 | 0.1731 | 0.1735 | 0.0008 | 0.3553 | 0.711 |
| period | OOS | P60_NHL1P2P3P_WIN_3LEG_NO | 165 | 267 | 0.078 | 0.2208 | 0.2201 | 0.2199 | 0.0007 | 0.2849 | 0.651 |
| period | OOS | P52_1Q1H_WIN_SAME_NO | 94 | 94 | 0.299 | 0.2529 | 0.2524 | 0.2525 | 0.0005 | 0.4753 | 0.872 |
| props_f3 | F3 | Q15_RAT3_OOO | 15998 | 437 | 0.097 | 0.0716 | 0.0712 | 0.0713 | 0.0004 | 0.0205 | 0.211 |
| period | OOS | P41_1H3Q_TOT_NO | 97 | 150 | -0.011 | 0.1689 | 0.1690 | 0.1672 | -0.0002 | 0.8951 | 0.974 |
| period | OOS | P59_NHL2P3P_WIN_SAME_NO | 168 | 269 | 0.090 | 0.2433 | 0.2436 | 0.2434 | -0.0003 | 0.6072 | 0.872 |
| period | OOS | P58_NHL1P3P_WIN_SAME_NO | 165 | 269 | -0.106 | 0.2446 | 0.2452 | 0.2448 | -0.0005 | 0.6267 | 0.872 |
| period | OOS | P57_NHL1P2P_WIN_SAME_NO | 219 | 360 | -0.035 | 0.2469 | 0.2475 | 0.2464 | -0.0005 | 0.9105 | 0.974 |
| period | OOS | P49_1Q2Q_SPREAD_SAME_NO | 133 | 297 | -0.245 | 0.1918 | 0.1924 | 0.1928 | -0.0006 | 0.5732 | 0.872 |
| period | OOS | P44_2Q3Q_TOT_YES | 34 | 132 | 0.349 | 0.1707 | 0.1714 | 0.1708 | -0.0007 | 0.5627 | 0.872 |
| period | OOS | P40_1H3Q_TOT_YES | 61 | 149 | 0.225 | 0.1797 | 0.1805 | 0.1795 | -0.0008 | 0.6107 | 0.872 |
| period | OOS | P61_1Q1H2Q_WIN_3LEG_NO | 71 | 81 | 0.478 | 0.2232 | 0.2246 | 0.2231 | -0.0014 | 0.5327 | 0.872 |

- Full calibration summary (`research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/calibration_summary.csv`) and reliability bins (`research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/calibration_bins.csv`).

## 6. Near-miss lines and inverse side (post-game diagnostics only)
`near_miss_any`: at least one leg landed exactly 0.5 from its line. `near_miss_missed_over`: at least one leg's over missed by 0.5 (actual = line − 0.5). Each row tests the stack side and its inverse side (flip every leg's side using opposite-side prices). These subsets use final results and are not pregame strategies; no ROI/EDGE claim is made from them. Winner-market variants have no numerical line and are excluded from near-miss evaluation.

| panel | fold | subset | variant | leg set | n | joint | lift | p two-sided | q near-miss | ROI h=1 |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
| period | OOS | near_miss_any | P34_1H2Q_TOT_YES|inv | inv | 15 | 0.133 | 1.200 | 0.8448 | 1.000 | +566.37% |
| period | OOS | near_miss_missed_over | P34_1H2Q_TOT_YES|inv | inv | 8 | 0.250 | 0.640 | 0.0730 | 1.000 | +1149.44% |
| period | OOS | near_miss_any | P34_1H2Q_TOT_YES|side | side | 15 | 0.467 | 1.050 | 0.7946 | 1.000 | -40.96% |
| period | OOS | near_miss_missed_over | P34_1H2Q_TOT_YES|side | side | 8 | 0.000 | 0.000 | 0.0010 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P35_1H2Q_TOT_NO|inv | inv | 13 | 0.077 | 0.867 | 0.8201 | 1.000 | +268.67% |
| period | OOS | near_miss_missed_over | P35_1H2Q_TOT_NO|inv | inv | 8 | 0.000 | 0.000 | 0.0025 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P35_1H2Q_TOT_NO|side | side | 13 | 0.462 | 0.975 | 0.8396 | 1.000 | -41.54% |
| period | OOS | near_miss_missed_over | P35_1H2Q_TOT_NO|side | side | 8 | 0.750 | 0.980 | 1.0000 | 1.000 | -5.00% |
| period | OOS | near_miss_any | P36_1Q2H_TOT_YES|inv | inv | 10 | 0.000 | 0.000 | 0.0011 | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P36_1Q2H_TOT_YES|inv | inv | 5 | 0.000 | 0.000 | 0.0011 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P36_1Q2H_TOT_YES|side | side | 10 | 0.500 | 0.893 | 0.2519 | 1.000 | -36.51% |
| period | OOS | near_miss_missed_over | P36_1Q2H_TOT_YES|side | side | 5 | 0.000 | 0.000 | 0.0011 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P37_1Q2H_TOT_NO|inv | inv | 11 | 0.000 | 0.000 | 0.0012 | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P37_1Q2H_TOT_NO|inv | inv | 4 | 0.000 | n/a | n/a | 1.000 | -100.00% |
| period | OOS | near_miss_any | P37_1Q2H_TOT_NO|side | side | 11 | 0.364 | 0.815 | 0.2009 | 1.000 | -53.54% |
| period | OOS | near_miss_missed_over | P37_1Q2H_TOT_NO|side | side | 4 | 1.000 | 1.000 | 1.0000 | 1.000 | +27.77% |
| period | OOS | near_miss_any | P38_2Q2H_TOT_YES|inv | inv | 9 | 0.111 | 0.750 | 0.7823 | 1.000 | +514.45% |
| period | OOS | near_miss_missed_over | P38_2Q2H_TOT_YES|inv | inv | 5 | 0.200 | 0.556 | 0.2042 | 1.000 | +1006.01% |
| period | OOS | near_miss_any | P38_2Q2H_TOT_YES|side | side | 9 | 0.333 | 0.900 | 0.7476 | 1.000 | -59.33% |
| period | OOS | near_miss_missed_over | P38_2Q2H_TOT_YES|side | side | 5 | 0.000 | 0.000 | 0.0011 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P39_2Q2H_TOT_NO|inv | inv | 11 | 0.000 | 0.000 | 0.0011 | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P39_2Q2H_TOT_NO|inv | inv | 5 | 0.000 | n/a | n/a | 1.000 | -100.00% |
| period | OOS | near_miss_any | P39_2Q2H_TOT_NO|side | side | 11 | 0.455 | 0.859 | 0.2649 | 1.000 | -43.22% |
| period | OOS | near_miss_missed_over | P39_2Q2H_TOT_NO|side | side | 5 | 1.000 | 1.000 | 1.0000 | 1.000 | +24.91% |
| period | OOS | near_miss_any | P40_1H3Q_TOT_YES|inv | inv | 12 | 0.083 | 0.750 | 0.6728 | 1.000 | +274.43% |
| period | OOS | near_miss_missed_over | P40_1H3Q_TOT_YES|inv | inv | 6 | 0.167 | 0.500 | 0.1684 | 1.000 | +648.86% |
| period | OOS | near_miss_any | P40_1H3Q_TOT_YES|side | side | 12 | 0.417 | 0.938 | 0.7136 | 1.000 | -47.11% |
| period | OOS | near_miss_missed_over | P40_1H3Q_TOT_YES|side | side | 6 | 0.000 | 0.000 | 0.0011 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P41_1H3Q_TOT_NO|inv | inv | 8 | 0.000 | n/a | n/a | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P41_1H3Q_TOT_NO|inv | inv | 5 | 0.000 | n/a | n/a | 1.000 | -100.00% |
| period | OOS | near_miss_any | P41_1H3Q_TOT_NO|side | side | 8 | 0.500 | 1.000 | 1.0000 | 1.000 | -36.85% |
| period | OOS | near_miss_missed_over | P41_1H3Q_TOT_NO|side | side | 5 | 0.800 | 1.000 | 1.0000 | 1.000 | +1.05% |
| period | OOS | near_miss_any | P42_1H4Q_TOT_YES|inv | inv | 10 | 0.100 | 1.250 | 0.8209 | 1.000 | +266.50% |
| period | OOS | near_miss_missed_over | P42_1H4Q_TOT_YES|inv | inv | 5 | 0.200 | 0.625 | 0.5720 | 1.000 | +633.00% |
| period | OOS | near_miss_any | P42_1H4Q_TOT_YES|side | side | 10 | 0.500 | 1.042 | 1.0000 | 1.000 | -39.50% |
| period | OOS | near_miss_missed_over | P42_1H4Q_TOT_YES|side | side | 5 | 0.000 | 0.000 | 0.0016 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P43_1H4Q_TOT_NO|inv | inv | 9 | 0.111 | 1.125 | 0.9153 | 1.000 | +361.52% |
| period | OOS | near_miss_missed_over | P43_1H4Q_TOT_NO|inv | inv | 5 | 0.000 | n/a | n/a | 1.000 | -100.00% |
| period | OOS | near_miss_any | P43_1H4Q_TOT_NO|side | side | 9 | 0.444 | 1.029 | 1.0000 | 1.000 | -43.40% |
| period | OOS | near_miss_missed_over | P43_1H4Q_TOT_NO|side | side | 5 | 0.800 | 1.000 | 1.0000 | 1.000 | +1.89% |
| period | OOS | near_miss_any | P44_2Q3Q_TOT_YES|inv | inv | 11 | 0.091 | 0.917 | 0.8543 | 1.000 | +672.38% |
| period | OOS | near_miss_missed_over | P44_2Q3Q_TOT_YES|inv | inv | 5 | 0.200 | 0.556 | 0.2344 | 1.000 | +1599.24% |
| period | OOS | near_miss_any | P44_2Q3Q_TOT_YES|side | side | 11 | 0.455 | 0.982 | 0.8930 | 1.000 | -42.52% |
| period | OOS | near_miss_missed_over | P44_2Q3Q_TOT_YES|side | side | 5 | 0.000 | 0.000 | 0.0012 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P45_2Q3Q_TOT_NO|inv | inv | 15 | 0.000 | 0.000 | 0.0011 | 1.000 | -100.00% |
| period | OOS | near_miss_missed_over | P45_2Q3Q_TOT_NO|inv | inv | 9 | 0.000 | n/a | n/a | 1.000 | -100.00% |
| period | OOS | near_miss_any | P45_2Q3Q_TOT_NO|side | side | 15 | 0.400 | 0.833 | 0.2129 | 1.000 | -49.61% |
| period | OOS | near_miss_missed_over | P45_2Q3Q_TOT_NO|side | side | 9 | 0.667 | 1.000 | 1.0000 | 1.000 | -16.02% |
| period | OOS | near_miss_any | P46_1HTEAM2Q_TOT_YES|inv | inv | 22 | 0.045 | 0.917 | 0.8205 | 1.000 | +116.74% |
| period | OOS | near_miss_missed_over | P46_1HTEAM2Q_TOT_YES|inv | inv | 8 | 0.125 | 0.400 | 0.0011 | 1.000 | +496.03% |
| period | OOS | near_miss_any | P46_1HTEAM2Q_TOT_YES|side | side | 22 | 0.591 | 0.993 | 0.9825 | 1.000 | -26.30% |
| period | OOS | near_miss_missed_over | P46_1HTEAM2Q_TOT_YES|side | side | 8 | 0.000 | 0.000 | 0.0011 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P47_1HTEAM2Q_TOT_NO|inv | inv | 33 | 0.061 | 0.667 | 0.2175 | 0.456 | +171.02% |
| period | OOS | near_miss_missed_over | P47_1HTEAM2Q_TOT_NO|inv | inv | 18 | 0.000 | 0.000 | 0.0018 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P47_1HTEAM2Q_TOT_NO|side | side | 33 | 0.455 | 0.938 | 0.2429 | 0.493 | -43.07% |
| period | OOS | near_miss_missed_over | P47_1HTEAM2Q_TOT_NO|side | side | 18 | 0.833 | 0.993 | 0.8226 | 1.000 | +4.37% |
| period | OOS | near_miss_any | P48_1Q1H_SPREAD_SAME_NO|inv | inv | 31 | 0.129 | 0.886 | 0.6987 | 1.000 | +541.10% |
| period | OOS | near_miss_missed_over | P48_1Q1H_SPREAD_SAME_NO|inv | inv | 17 | 0.000 | 0.000 | 0.0011 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P48_1Q1H_SPREAD_SAME_NO|side | side | 31 | 0.355 | 0.955 | 0.6687 | 1.000 | -55.01% |
| period | OOS | near_miss_missed_over | P48_1Q1H_SPREAD_SAME_NO|side | side | 17 | 0.647 | 0.959 | 0.2329 | 1.000 | -17.96% |
| period | OOS | near_miss_any | P49_1Q2Q_SPREAD_SAME_NO|inv | inv | 31 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| period | OOS | near_miss_missed_over | P49_1Q2Q_SPREAD_SAME_NO|inv | inv | 17 | 0.000 | n/a | n/a | 1.000 | -100.00% |
| period | OOS | near_miss_any | P49_1Q2Q_SPREAD_SAME_NO|side | side | 31 | 0.548 | 0.917 | 0.0190 | 0.046 | -30.82% |
| period | OOS | near_miss_missed_over | P49_1Q2Q_SPREAD_SAME_NO|side | side | 17 | 1.000 | 1.000 | 1.0000 | 1.000 | +26.14% |
| period | OOS | near_miss_any | P50_2Q1H_SPREAD_SAME_NO|inv | inv | 27 | 0.148 | 1.403 | 0.3210 | 1.000 | +577.60% |
| period | OOS | near_miss_missed_over | P50_2Q1H_SPREAD_SAME_NO|inv | inv | 16 | 0.000 | 0.000 | 0.0017 | 1.000 | -100.00% |
| period | OOS | near_miss_any | P50_2Q1H_SPREAD_SAME_NO|side | side | 27 | 0.481 | 1.097 | 0.2929 | 1.000 | -39.48% |
| period | OOS | near_miss_missed_over | P50_2Q1H_SPREAD_SAME_NO|side | side | 16 | 0.812 | 0.990 | 0.8426 | 1.000 | +2.12% |
| props_f3 | F3 | near_miss_any | Q11_PRT3_OOO|inv | inv | 426 | 0.258 | 1.296 | 0.0010 | 0.003 | +68.71% |
| props_f3 | F3 | near_miss_missed_over | Q11_PRT3_OOO|inv | inv | 277 | 0.397 | 1.060 | 0.2119 | 0.451 | +159.45% |
| props_f3 | F3 | near_miss_any | Q11_PRT3_OOO|side | side | 426 | 0.122 | 1.710 | 0.0010 | 0.003 | +99.08% |
| props_f3 | F3 | near_miss_missed_over | Q11_PRT3_OOO|side | side | 277 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q12_PRT3_UUU|inv | inv | 407 | 0.135 | 1.556 | 0.0010 | 0.003 | +36.86% |
| props_f3 | F3 | near_miss_missed_over | Q12_PRT3_UUU|inv | inv | 267 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q12_PRT3_UUU|side | side | 407 | 0.231 | 1.349 | 0.0010 | 0.003 | +112.78% |
| props_f3 | F3 | near_miss_missed_over | Q12_PRT3_UUU|side | side | 267 | 0.352 | 1.063 | 0.2499 | 0.500 | +224.43% |
| props_f3 | F3 | near_miss_any | Q13_PAT3_OOO|inv | inv | 324 | 0.222 | 1.328 | 0.0050 | 0.012 | +49.32% |
| props_f3 | F3 | near_miss_missed_over | Q13_PAT3_OOO|inv | inv | 189 | 0.381 | 1.051 | 0.2809 | 0.553 | +156.05% |
| props_f3 | F3 | near_miss_any | Q13_PAT3_OOO|side | side | 324 | 0.142 | 1.579 | 0.0010 | 0.003 | +85.95% |
| props_f3 | F3 | near_miss_missed_over | Q13_PAT3_OOO|side | side | 189 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q14_PAT3_UUU|inv | inv | 300 | 0.167 | 1.437 | 0.0030 | 0.008 | +50.70% |
| props_f3 | F3 | near_miss_missed_over | Q14_PAT3_UUU|inv | inv | 172 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q14_PAT3_UUU|side | side | 300 | 0.193 | 1.440 | 0.0010 | 0.003 | +79.62% |
| props_f3 | F3 | near_miss_missed_over | Q14_PAT3_UUU|side | side | 172 | 0.337 | 1.071 | 0.1679 | 0.369 | +213.41% |
| props_f3 | F3 | near_miss_any | Q15_RAT3_OOO|inv | inv | 332 | 0.220 | 1.076 | 0.3398 | 0.660 | +23.54% |
| props_f3 | F3 | near_miss_missed_over | Q15_RAT3_OOO|inv | inv | 210 | 0.348 | 0.925 | 0.1199 | 0.268 | +95.38% |
| props_f3 | F3 | near_miss_any | Q15_RAT3_OOO|side | side | 332 | 0.084 | 1.244 | 0.0250 | 0.058 | -20.51% |
| props_f3 | F3 | near_miss_missed_over | Q15_RAT3_OOO|side | side | 210 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q16_RAT3_UUU|inv | inv | 303 | 0.106 | 1.178 | 0.2349 | 0.484 | -13.11% |
| props_f3 | F3 | near_miss_missed_over | Q16_RAT3_UUU|inv | inv | 190 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q16_RAT3_UUU|side | side | 303 | 0.191 | 1.175 | 0.0240 | 0.057 | +42.95% |
| props_f3 | F3 | near_miss_missed_over | Q16_RAT3_UUU|side | side | 190 | 0.305 | 0.929 | 0.1799 | 0.389 | +128.13% |
| props_f3 | F3 | near_miss_any | Q17_PRAT4_OOOO|inv | inv | 301 | 0.176 | 1.483 | 0.0040 | 0.010 | +90.47% |
| props_f3 | F3 | near_miss_missed_over | Q17_PRAT4_OOOO|inv | inv | 195 | 0.272 | 1.174 | 0.1059 | 0.241 | +193.97% |
| props_f3 | F3 | near_miss_any | Q17_PRAT4_OOOO|side | side | 301 | 0.063 | 2.222 | 0.0020 | 0.005 | +94.63% |
| props_f3 | F3 | near_miss_missed_over | Q17_PRAT4_OOOO|side | side | 195 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q18_PRAT4_UUUU|inv | inv | 270 | 0.078 | 1.975 | 0.0020 | 0.005 | +98.59% |
| props_f3 | F3 | near_miss_missed_over | Q18_PRAT4_UUUU|inv | inv | 176 | 0.000 | 0.000 | 0.0010 | 0.003 | -100.00% |
| props_f3 | F3 | near_miss_any | Q18_PRAT4_UUUU|side | side | 270 | 0.163 | 1.782 | 0.0010 | 0.003 | +161.83% |
| props_f3 | F3 | near_miss_missed_over | Q18_PRAT4_UUUU|side | side | 176 | 0.250 | 1.286 | 0.0140 | 0.034 | +301.72% |
| props_hist_F2 | F2 | near_miss_any | Q11_PRT3_OOO|inv | inv | 3978 | 0.232 | 1.493 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q11_PRT3_OOO|inv | inv | 2613 | 0.353 | 1.081 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q11_PRT3_OOO|side | side | 3978 | 0.162 | 1.647 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q11_PRT3_OOO|side | side | 2613 | 0.000 | 0.000 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q12_PRT3_UUU|inv | inv | 3978 | 0.162 | 1.647 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q12_PRT3_UUU|inv | inv | 2613 | 0.000 | 0.000 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q12_PRT3_UUU|side | side | 3978 | 0.232 | 1.493 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q12_PRT3_UUU|side | side | 2613 | 0.353 | 1.081 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q13_PAT3_OOO|inv | inv | 3951 | 0.228 | 1.471 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q13_PAT3_OOO|inv | inv | 2647 | 0.340 | 1.071 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q13_PAT3_OOO|side | side | 3951 | 0.159 | 1.608 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q13_PAT3_OOO|side | side | 2647 | 0.000 | 0.000 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q14_PAT3_UUU|inv | inv | 3951 | 0.159 | 1.608 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q14_PAT3_UUU|inv | inv | 2647 | 0.000 | 0.000 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q14_PAT3_UUU|side | side | 3951 | 0.228 | 1.471 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q14_PAT3_UUU|side | side | 2647 | 0.340 | 1.071 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q15_RAT3_OOO|inv | inv | 4253 | 0.181 | 1.193 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q15_RAT3_OOO|inv | inv | 2954 | 0.261 | 0.946 | 0.0020 | 0.005 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q15_RAT3_OOO|side | side | 4253 | 0.119 | 1.175 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q15_RAT3_OOO|side | side | 2954 | 0.000 | 0.000 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q16_RAT3_UUU|inv | inv | 4253 | 0.119 | 1.175 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q16_RAT3_UUU|inv | inv | 2954 | 0.000 | 0.000 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q16_RAT3_UUU|side | side | 4253 | 0.181 | 1.193 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q16_RAT3_UUU|side | side | 2954 | 0.261 | 0.946 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q17_PRAT4_OOOO|inv | inv | 4331 | 0.148 | 1.884 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q17_PRAT4_OOOO|inv | inv | 3088 | 0.207 | 1.339 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q17_PRAT4_OOOO|side | side | 4331 | 0.093 | 1.899 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q17_PRAT4_OOOO|side | side | 3088 | 0.000 | 0.000 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q18_PRAT4_UUUU|inv | inv | 4331 | 0.093 | 1.899 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q18_PRAT4_UUUU|inv | inv | 3088 | 0.000 | 0.000 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_any | Q18_PRAT4_UUUU|side | side | 4331 | 0.148 | 1.884 | 0.0010 | 0.003 | n/a |
| props_hist_F2 | F2 | near_miss_missed_over | Q18_PRAT4_UUUU|side | side | 3088 | 0.207 | 1.339 | 0.0010 | 0.003 | n/a |

- Full near-miss rows for all period variants (line-free winner variants excluded) and all prop variants, including inverse-side rows, are shown above and in the ledger CSV. Rows with n<30 are underpowered and get p=1.0 in near-miss BH. Many tiny-n period inverse rows have huge product-benchmark ROI because opposite-side asks are tiny; they are post-game selected diagnostics, not signals. For props, `near_miss_any` is a broad subset (407/614 = 66% of Q12 stacks, 270/342 = 79% of Q18 stacks) because player lines sit near integers; near-miss lift for Q12/Q18 stays high (1.35/1.78), so it is not a separate signal. Period and prop near-miss actual-join coverage is in `results.json` under `coverage`.

## 7. Multiple-testing ledger and frozen evaluator
- **Ledger:** `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/multiple_testing_ledger.csv` has **300 rows**: 136 formal fold/OOS variant rows, 132 near-miss/inverse rows, 32 calibration rows. Global BH q<=0.05 over formal rows: lift **38**, ROI **4**; min q lift = 0.0024, min q ROI = 0.0200.
- **Per-panel BH:** period: formal rows 112, lift sig 9, ROI sig 0; props_hist: formal rows 16, lift sig 16, ROI sig 0; props_f3: formal rows 8, lift sig 8, ROI sig 7.
- **frozen_evaluator:** 36 primary OOS variants logged to the append-only experiment log (study `FBQ-FS-20261228-1901-0035`, family `positive_correlation_stacks`); compact evals in `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/evals/`. Label sanity failures: 0.
- **blind_recompute:** run on raw-gate winners ['Q12_PRT3_UUU', 'Q18_PRAT4_UUUU']; results in `evals/blind_*.json`. final candidate winners (blind PROMOTE_OK; NOT promoted/deployable): ['Q12_PRT3_UUU', 'Q18_PRAT4_UUUU'].
  - `Q12_PRT3_UUU`: result=PROMOTE_OK, reproduction_ok=True, promotion_edge=PASS, strict_units=None, split=CLEAN, blocks=[].
  - `Q18_PRAT4_UUUU`: result=PROMOTE_OK, reproduction_ok=True, promotion_edge=PASS, strict_units=True, split=CLEAN, blocks=[].
  - `Q18_PRAT4_UUUU` first blind attempt (without `--strict-units`) returned PROMOTE_BLOCKED with block: ['mismatch roi_post_fee (roi_post_fee): claimed 0.015662 vs recomputed 1.566170, diff +1.550508 (tol 0.0050)']. That block was the blind tool's automatic percent heuristic treating fraction 1.566 (>1.5) as 1.566%; the recomputed ROI in that same run was 1.566170 and it matched the study claim. The rerun with `--strict-units` declares all claims as fractions and returned PROMOTE_OK. The original block is preserved in `evals/blind_Q18_PRAT4_UUUU_prior_unit_block.json`.
- **CoS-064 maker diagnostic (single-leg shadow panel only):** shadow rows=9989, maker rows=9989, fill_rate=0.251, y_fill=0.510, roi_fill_ceil=-1.78%, adverse_vs_all=0.0047. No same-game pair tickets exist in shadow_sim; no maker-priced ROI/EDGE claim.

## 8. Interpretation, limitations and next branch
- **What the data show:** new same-game period stacks (new total pairs, same-team spread-NO pairs, same-team period WINNER stacks) show only modest positive dependence (lift mostly 1.0-1.45). Every period variant has negative product-benchmark ROI at h=0.834, so no period variant passed the gate. The new same-player prop stacks show strong dependence (lift 1.5-2.7) in both historical consensus quotes and F3 real asks. In F3, the product-of-asks benchmark gives huge apparent ROI because product-of-three/four cost is tiny (0.086-0.146 mean) while all-under joint hits are 0.17-0.24; two F3 all-under cells (Q12, Q18) pass the raw gate and blind recompute.
- **Why this is candidate edge only, not deployment:** (1) there is no real same-game combo/RFQ quote panel for these stacks, so product-of-asks is only a benchmark; the real RFQ payout would price shared minutes/usage correlation; (2) F3 covers only 17 dates (2026-12-03..2026-12-25) and historical F1/F2 confirm dependence on consensus quotes, not real-ask ROI; (3) 36 new variants were tested (family ledger now includes far more), and the all-OVER counterparts have high lift but date-cluster t<3 (Q11 t=2.59, Q17 t=1.38), so the under-side gate pass could be sensitive to a few slates; (4) 4-leg product cost is very small, which mechanically magnifies ROI and variance; break-even h is 0.386 (Q18) and 0.542 (Q12), so the candidate survives only if a real combo quote retains at least that fraction of the independence-product payout; (5) no DEPLOYABLE_FIX and no bets/orders; requires Maya 6-gate audit, real Blaine approval, and a real RFQ/quote confirmation test.
- **Near-miss / inverse side:** near-miss subsets are post-game selected; period near-miss rows are tiny-n, same-side missed-over cells often zero out, and period inverse rows can show huge product-benchmark ROI from tiny asks. Prop near-miss subsets are broad (66-79% of Q12/Q18 stacks) and keep high lift, so they are not a separate signal. Pregame-observable inverse sides are already represented by the opposite-side variants (Q11/Q17 etc.).
- **Nested pairs avoided:** same-team NCAAB spread+ML pairs were not added because cover implies win (mechanical product-benchmark lift); all non-nested NCAAB pairs were already tested in prior study 0011.
- **Next branch:** test real same-game combo/RFQ quotes (or a realistic correlated-leg fee/haircut model) for Q12/Q18 and the all-over counterparts; collect more F3 dates; check whether actual Kalshi combo pricing removes the product-benchmark ROI.

## 9. Files
- Report: `research/freebuff_runs/FBQ-FS-20261228-1901-0035_positive_corr_stacks_v3.md`
- Study script: `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_study.py`
- Finalize script: `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_finalize.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/results.json`
- Ledger CSV: `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/multiple_testing_ledger.csv`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/calibration_summary.csv`
- Calibration bins: `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/calibration_bins.csv`
- Frozen-evaluator evals: `research/freebuff_runs/fbq_fs_20261228_1901_0035_positi_work/evals/eval_*.json`
- Temp prediction CSVs/parquet deleted after frozen_evaluator/blind checks (disk hygiene); gzipped raw preds kept only for certified candidates Q12_PRT3_UUU and Q18_PRAT4_UUUU; shared input parquet files were not modified.
