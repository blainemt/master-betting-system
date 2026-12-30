# FBQ-FS-20261229-1455-0083 — Positive-correlation stacks IV: period/NHL completion, NBA teammate prop pairs, and player-prop + period-market hybrid stacks (walk-forward)
**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; research only).

Generated: 2026-12-29T23:23:44.950009+00:00; runtime 12.67s. Prior family best: MA-03 `1H total NO + 1Q total NO`. New pre-registered variants: 15 period + 8 teammate prop + 8 hybrid = 31. Every tested variant and fold is in `research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_work/multiple_testing_ledger.csv` (272 rows).

## 1. Strongest counterargument first
- **No variant survived the full gate.** Raw-gate winners with n>=50, >=15 dates, real-ask ROI>0 at both h=1 and h=0.834, date-cluster t>=3.0, global BH q<=0.05, game+date cluster CI lower>0 and Brier skill>0: **0 / 31** primary OOS variants. Final certified winners after blind check: **0**.
- **Independence-product pricing is not a real combo quote.** There is no real same-game 2-3 leg combo/RFQ quote panel for these pairs. Joint lift over the product of single-leg asks is a dependence diagnostic; under the conservative RFQ haircut h=0.834 the product-benchmark ROI is negative or negligible for almost every variant. Break-even h is reported for every real-ask OOS variant.
- **Post-game near-miss subsets are diagnostic, not tradable signals.** Conditioning on |actual-line|=0.5 or a 0.5 missed over uses final results; reported only because the task requested near-miss and inverse-side checks.
- **Multiple testing is large.** 272 ledger rows; 116 formal fold/OOS rows; global BH q<=0.05 passes: lift **0**, ROI **0**. Lift significance does not imply fee-/haircut-positive ROI.
- **Closest period variant (not certified): `P73_2Q1H_WIN_SAME_NO`** — OOS n=89 over 26 dates / 89 games: lift **1.233**, product-benchmark ROI **+7.54%** at h=1 and **-9.69%** at h=0.834, break-even h=0.927, date-cluster t=2.01. No period variant passed; no period EDGE claim.
- **Closest teammate-prop variant (not certified): `Q21_TEAM_REB_OO`** — F3 real asks n=216 over 17 dates / 109 games: lift **1.015**, product-benchmark ROI **+20.21%** at h=1 and **+0.39%** at h=0.834, break-even h=0.831, date-cluster t=1.18, global q_lift=1.0000, q_roi=1.0000.
- **Closest teammate-prop variant (not certified): `Q22_TEAM_REB_UU`** — F3 real asks n=216 over 17 dates / 109 games: lift **1.012**, product-benchmark ROI **-5.02%** at h=1 and **-20.43%** at h=0.834, break-even h=1.054, date-cluster t=-1.28, global q_lift=1.0000, q_roi=1.0000.
- **Closest hybrid variant (exploratory, not certified): `H08_PTS_1QTOT_YY`** — OOS n=957 over 11 dates / 89 games: lift **0.997**, product-benchmark ROI **-0.89%** at h=1 and **-16.88%** at h=0.834, date-cluster t=-0.60. Hybrid OOS uses the last 11 of 17 F3 dates, below the 15-date gate by design; no hybrid EDGE claim.

## 2. Data, coverage and guardrails
- **Period panel (real Kalshi asks):** 61,484 tickers after spread<=0.05 over 49 ET dates (2026-11-06..2026-12-26); selected legs: main 85–95c = 9,267 (one per game x family x team x side closest to 88c); winner 60–95c = 3,079 (3-way winner quotes sit near 50c; wider band pre-registered, target 85c, TIE excluded). ET slate dates come from close_time UTC -> America/New_York in the loader; no raw UTC slicing; Nov 28–29 rows = 0; max date 2026-12-26 <= 2026-12-26. actual period map entries loaded from _panel_2026.pkl = 466.
- **F3 panel (Dec-2026 real Kalshi asks):** 57,566 side-rows, 28,827 tickers, 858 games, 18 ET dates (2026-12-03..2026-12-25); ET-date mismatch rows = 0; Nov 28–29 rows = 0; max spread 0.05; hits binary = True; coverage gate (>=15 dates, >=23k tickers) = **True**. Raw quote_time_log snapshots=615, results.jsonl binary rows=35,017.
- **F3 NBA prop join:** selected 8,175 legs (one per game x player x market x side closest to 0.5 ask, ask in [0.20,0.80]) over 17 dates; actuals/team joined for 7,917 legs.
- **Historical NBA prop panel:** 73,109 player-game-market rows, seasons ['2024-25', '2023-24', '2025-26'], dates 2023-10-24..2026-04-12; real-vig consensus main only; `translated_main_fair` used=0.
- **NHL period coverage note:** NHL period totals have no 85–95c NO-side quotes (YES bid min ~0.21, so complement never reaches 85c); the 4 NHL new variants are same-team period spread-NO stacks, which do have 85–95c NO quotes. Nested NCAAB spread+ML pairs were not added (cover implies win -> mechanical lift); non-nested NCAAB pairs were covered by prior study 0011.
- **Compute offload (CoS-108):** heavy joins/walk-forward/cluster bootstraps ran on Agent37 Tier 2 sandbox (`agent37_env=True`); local box only staged compact read-only inputs and ran frozen_evaluator logging/report formatting.
- **Guardrails:** zero bets/orders/APIs; zero SQLite opened; real Kalshi asks only; exact taker fee; no synthetic asks; no maker-priced ROI/EDGE claim (maker simulator not run); all outputs under `research/freebuff_runs/`; raw prediction parquet and staged input copies deleted after finalize.

## 3. Period-market variants — pooled walk-forward OOS (real asks)
OOS = last 60% of the 49 period date blocks (3 expanding folds F1/F2/F3 inside it); train = earlier dates. ROI columns use the independence-product benchmark (not a real combo quote); ROI h=.834 is the conservative RFQ retention stress. `q_lift` = BH q across all formal rows; `q_roi` = BH q across formal real-ask rows.

| variant | k | n | dates | games | mean q prod | joint | lift realized | ROI h=1 | ROI h=.834 | break-even h | date t | date p | q lift | q ROI | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P62_1Q4Q_TOT_YES | 2 | 130 | 26 | 130 | 0.760 | 0.769 | 0.983 | -3.62% | -21.04% | 1.038 | -0.55 | 0.706 | 1.000 | 1.000 | 0.005 |
| P63_1Q4Q_TOT_NO | 2 | 140 | 27 | 140 | 0.756 | 0.757 | 1.005 | -4.55% | -21.69% | 1.049 | -0.44 | 0.668 | 1.000 | 1.000 | -0.003 |
| P64_NHL1P2P_SPREAD_SAME_NO | 2 | 319 | 26 | 187 | 0.794 | 0.765 | 1.001 | -7.79% | -52.22% | 1.088 | -2.64 | 0.993 | 1.000 | 1.000 | -0.012 |
| P65_NHL1P3P_SPREAD_SAME_NO | 2 | 191 | 25 | 145 | 0.789 | 0.791 | 1.000 | -3.82% | -37.69% | 1.040 | -1.12 | 0.863 | 1.000 | 1.000 | -0.011 |
| P66_NHL2P3P_SPREAD_SAME_NO | 2 | 206 | 26 | 160 | 0.780 | 0.752 | 0.991 | -7.86% | -40.11% | 1.089 | -1.46 | 0.921 | 1.000 | 1.000 | 0.012 |
| P67_NHL1P2P3P_SPREAD_3LEG_NO | 3 | 188 | 25 | 143 | 0.704 | 0.681 | 0.985 | -8.74% | -23.14% | 1.101 | -1.72 | 0.951 | 1.000 | 1.000 | 0.001 |
| P68_1HTEAM2H_TOT_YES | 2 | 228 | 21 | 116 | 0.759 | 0.789 | 1.006 | -1.19% | -19.35% | 1.012 | 0.57 | 0.289 | 1.000 | 1.000 | n/a |
| P69_1HTEAM2H_TOT_NO | 2 | 245 | 26 | 124 | 0.748 | 0.780 | 1.008 | -1.32% | -18.05% | 1.013 | 0.50 | 0.311 | 1.000 | 1.000 | -0.033 |
| P70_1H2H_SPREAD_SAME_NO | 2 | 275 | 28 | 146 | 0.755 | 0.735 | 1.006 | -6.94% | -21.98% | 1.079 | -2.70 | 0.994 | 1.000 | 1.000 | 0.010 |
| P71_3Q4Q_SPREAD_SAME_NO | 2 | 279 | 27 | 150 | 0.753 | 0.767 | 0.999 | -3.59% | -20.54% | 1.038 | -0.36 | 0.640 | 1.000 | 1.000 | -0.004 |
| P72_1Q2H_WIN_SAME_NO | 2 | 64 | 22 | 64 | 0.424 | 0.266 | 0.900 | -41.02% | -50.48% | n/a | -2.24 | 0.982 | 1.000 | 1.000 | n/a |
| P73_2Q1H_WIN_SAME_NO | 2 | 89 | 26 | 89 | 0.431 | 0.506 | 1.233 | +7.54% | -9.69% | 0.927 | 2.01 | 0.028 | 0.058 | 1.000 | 0.019 |
| P74_2Q2H_WIN_SAME_NO | 2 | 63 | 22 | 63 | 0.414 | 0.365 | 0.955 | -16.77% | -30.09% | 1.206 | -1.05 | 0.846 | 1.000 | 1.000 | n/a |
| P75_1Q2Q3Q_TOT_3LEG_YES | 3 | 126 | 25 | 126 | 0.662 | 0.690 | 1.019 | -2.83% | -18.17% | 1.030 | 0.31 | 0.379 | 1.000 | 1.000 | -0.000 |
| P76_1Q2Q3Q_TOT_3LEG_NO | 3 | 130 | 23 | 130 | 0.656 | 0.654 | 0.997 | -6.90% | -21.60% | 1.075 | -1.08 | 0.854 | 1.000 | 1.000 | 0.003 |

- Per-fold (F1/F2/F3/OOS) metrics for every variant are in `results.json` (`period_variants`) and the ledger CSV.

## 4. NBA teammate top-2-by-line same-market prop pairs (walk-forward)
Deterministic pregame selection: within each (date, game, team, market, side), take the two players with the highest consensus/Kalshi line, both OVER or both UNDER. Historical F1/F2 use real-vig consensus quotes (no real asks; dependence & calibration only, no ROI claim). F3 uses Dec-2026 real Kalshi asks (ask band 0.20-0.80, one rung per game x player x market x side closest to 0.5).

| variant | F1 lift | F2 lift | F3 n | F3 dates | F3 games | F3 joint | F3 lift | F3 ROI h=1 | F3 ROI h=.834 | break-even h | date t | q lift panel | q ROI panel | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q19_TEAM_PTS_OO | 0.974 | 0.980 | 218 | 17 | 109 | 0.133 | 0.984 | -11.64% | -26.20% | 1.132 | 0.12 | 0.896 | 0.969 | -0.004 |
| Q20_TEAM_PTS_UU | 0.978 | 0.980 | 218 | 17 | 109 | 0.335 | 0.946 | -9.25% | -23.98% | 1.104 | 0.42 | 0.945 | 0.969 | -0.004 |
| Q21_TEAM_REB_OO | 0.920 | 1.044 | 216 | 17 | 109 | 0.139 | 1.015 | +20.21% | +0.39% | 0.831 | 1.18 | 0.896 | 0.969 | -0.002 |
| Q22_TEAM_REB_UU | 0.920 | 1.034 | 216 | 17 | 109 | 0.375 | 1.012 | -5.02% | -20.43% | 1.054 | -1.28 | 0.896 | 0.969 | -0.002 |
| Q23_TEAM_AST_OO | 0.941 | 0.924 | 202 | 17 | 109 | 0.144 | 1.032 | -35.37% | -46.02% | n/a | -2.59 | 0.896 | 0.969 | -0.008 |
| Q24_TEAM_AST_UU | 0.954 | 0.941 | 206 | 17 | 108 | 0.335 | 1.012 | -8.44% | -23.32% | 1.094 | 0.21 | 0.896 | 0.969 | 0.001 |
| Q25_TEAM_TPM_OO | 1.034 | 0.986 | 217 | 17 | 109 | 0.106 | 0.928 | -14.11% | -28.30% | 1.165 | -2.06 | 0.945 | 0.969 | 0.001 |
| Q26_TEAM_TPM_UU | 1.026 | 0.989 | 216 | 17 | 109 | 0.370 | 0.946 | -15.84% | -29.45% | 1.193 | -2.19 | 0.945 | 0.969 | -0.004 |

- Teammate lifts are near 1.0 (F3 range 0.93–1.03); teammate points pairs are below 1.0 (usage trade-off), consistent with no exploitable positive dependence.

## 5. Player-prop + NBA period-market hybrid stacks (F3 real asks only)
Same-game pair: one NBA F3 player-prop leg (closest to 0.5 ask) + one NBA period-market leg (85–95c main band, closest to 88c), matched by game token/ET date, and by team for own-team 1H team total. Walk-forward over the 17 F3 dates: expanding folds F1/F2/F3 and OOS (last 11 dates; below the 15-date raw gate by design).

| variant | n | dates | games | joint | lift realized | ROI h=1 | ROI h=.834 | break-even h | date t | q lift | q ROI | Brier skill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| H01_PTS_1HTEAM_YY | 857 | 11 | 83 | 0.397 | 1.007 | -2.20% | -17.99% | 1.023 | -0.79 | 1.000 | 1.000 | -0.001 |
| H02_PTS_1HTEAM_UU | 840 | 11 | 83 | 0.448 | 1.015 | -5.69% | -20.84% | 1.062 | 0.53 | 1.000 | 1.000 | -0.001 |
| H03_PTS_1HTOT_YY | 885 | 11 | 83 | 0.400 | 1.001 | -2.38% | -18.14% | 1.025 | -0.74 | 1.000 | 1.000 | -0.001 |
| H04_PTS_1HTOT_UU | 880 | 11 | 84 | 0.461 | 1.007 | -3.56% | -19.07% | 1.038 | 0.59 | 1.000 | 1.000 | 0.000 |
| H05_AST_1HTOT_YY | 545 | 11 | 83 | 0.389 | 1.021 | -5.29% | -20.63% | 1.057 | -1.44 | 0.058 | 1.000 | -0.001 |
| H06_REB_1HTOT_YY | 858 | 11 | 83 | 0.338 | 0.955 | -17.62% | -30.91% | 1.219 | -2.32 | 1.000 | 1.000 | -0.011 |
| H07_TPM_1HTOT_YY | 789 | 11 | 83 | 0.380 | 0.998 | -5.15% | -20.46% | 1.055 | -1.17 | 1.000 | 1.000 | -0.010 |
| H08_PTS_1QTOT_YY | 957 | 11 | 89 | 0.403 | 0.997 | -0.89% | -16.88% | 1.009 | -0.60 | 1.000 | 1.000 | -0.022 |

- Period quotes are earlier than prop quotes (period loader lag 120–300 min pre-tip vs F3 prop quote ~20 min pre-tip); product-of-asks across quote times is a benchmark only. All hybrid OOS ROI h=1 are negative (best H08 -0.89%); no claim.

## 6. Calibration, leakage checks and out-of-sample discipline
- **Calibration (train-fitted log-lift on independence product; Brier skill vs real-ask market product):**

| panel | fold | variants | mean Brier skill | median Brier skill | frac skill>0 | mean ECE | mean slope |
|---|---|---:|---:|---:|---:|---:|---:|
| hybrid_f3 | OOS | 8 | -0.0059 | -0.0013 | 0.12 | 0.0373 | 0.228 |
| period | OOS | 12 | -0.0012 | 0.0001 | 0.50 | 0.0407 | 0.145 |
| props_f3 | F3 | 8 | -0.0028 | -0.0030 | 0.25 | 0.0550 | 0.158 |

- Calibration rows count = 28; 3 period OOS variants had <20 train rows for calibration (P68_1HTEAM2H_TOT_YES, P72_1Q2H_WIN_SAME_NO, P74_2Q2H_WIN_SAME_NO) and are excluded from that table. No variant shows consistent positive Brier skill vs the real-ask product; median skills are ~0 or slightly negative. Bins are in `calibration_bins.csv`.
- **Leakage checks:** period chronological clean / no shared gids = True / True; hybrid chronological clean / no shared gids = True / True; hist train before test = True; F3 after history = True; max date used = 2026-12-26 (<= 2026-12-26); post-tip or holdout used = False.
- **Out-of-sample split:** period = 49 ET dates, expanding folds F1/F2/F3 and OOS last 60% (3 folds, 29 dates); teammate props = F1 2024-25, F2 2025-26, F3 Dec-2026 (17 dates); hybrid = 17 F3 dates, OOS last 11 dates. All primary OOS rows are in `primary_rows` of `results.json`.

## 7. Near-miss lines and inverse side (post-game diagnostics only)
- **Ledger rows:** 128 near-miss rows across panels {'period': 32, 'props_hist_F2': 32, 'props_f3': 32, 'hybrid_f3': 32}, each evaluated on both the original side and the inverse side (flipped outcomes and side prices using 1-bid for real asks). `near_miss_any` = any leg landed |actual-line|=0.5; `near_miss_missed_over` = actual=line-0.5. Near-miss rows are marked `post_game_diagnostic=True`; BH q<=0.05 on near-miss lift = 35, which is a post-game selection artifact and not a tradable signal.
- **Audit coverage:** period OOS near-miss rows per line variant = 4 (side/inv x two subsets); prop F2/F3 near-miss rows per variant = 8; hybrid F3 near-miss rows per variant = 8. Actual joins: period near-miss games all matched via _panel_2026.pkl; F3 prop actuals joined for 7,917 / 8,175 legs; hybrid leg-1/leg-2 actuals joined as listed in `coverage.hybrid_nearmiss_actual_join`.

## 8. Red-team summary and next branch
- **No positive dependence large enough to overcome fees/haircut.** Period completion pairs (1Q+4Q; NHL same-team spread NO; 1H team total + 2H total; 1Q+2Q+3Q) have lifts near 1.00 (0.98–1.02) and negative ROI h=1 except small-n winner variants. Teammate top-2 prop pairs have lifts 0.92–1.04 (points negative), and hybrid prop+period pairs 0.95–1.02. This confirms that simple same-game positive-correlation stacks on these markets do not clear the product benchmark after taker fees, let alone RFQ haircuts.
- **P73_2Q1H_WIN_SAME_NO is a small-n outlier, not a candidate:** n=89 over 26 dates, lift 1.233 but ROI h=.834 -9.69%, t=2.01, and F1 lift 1.636 vs F3 1.077; winner quotes are noisy (3-way prices near 50c) and winner markets lack a near-miss line.
- **Q21_TEAM_REB_OO is the only F3 teammate cell with positive h=1 ROI (+20.21%), but at h=.834 it is +0.39%, t=1.18, q_roi=1.0; F1/F2 lifts are 0.920/1.044, so it is noise-level and not certified.**
- **Limitations:** (1) no real combo/RFQ quote panel, so product-of-single-leg asks is a dependence benchmark; (2) hybrid pairs mix period quotes (earlier) and prop quotes (~20 min pre-tip) and only cover 17 F3 dates (OOS 11 dates); (3) teammate pair selection is top-2 by line only, and teammate props are measured on F3 single-rung asks; (4) multiple testing: 272 ledger rows, 116 formal rows, BH ROI q<=0.05 isolated 0. Next branch: obtain real same-game combo/RFQ quotes or a correlated-leg fee/haircut model; extend F3 prop/period coverage beyond 17 dates; test lower-price period legs only if real combo pricing exists.

## 9. Files
- Report: `research/freebuff_runs/FBQ-FS-20261229-1455-0083_positive_corr_stacks_v4.md`
- Study script: `research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_study.py`
- Finalize script: `research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_finalize.py`
- Input staging script: `research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_stage_inputs.py`
- Results JSON: `research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_work/results.json`
- Ledger CSV: `research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_work/multiple_testing_ledger.csv`
- Calibration summary: `research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_work/calibration_summary.csv`
- Calibration bins: `research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_work/calibration_bins.csv`
- Frozen-evaluator evals: `research/freebuff_runs/fbq_fs_20261229_1455_0083_poscorr_work/evals/eval_*.json`
- Temp prediction CSV/parquet, agent37 output raw directory, and staged input copies deleted after frozen_evaluator logging (disk hygiene); shared input parquet files were not modified.
