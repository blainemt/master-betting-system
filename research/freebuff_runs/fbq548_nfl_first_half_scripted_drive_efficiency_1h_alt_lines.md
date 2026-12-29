# FBQ-548: NFL Coaching First-15 Scripted-Drive EPA Dispersion -> 1Q & 1H Alt-Spread / Alt-Total & Early-Score Mispricing

**Verdict: NO EDGE**  (EDGE=False, DEPLOYABLE FIX=False; research only, zero live wiring, zero SQLite opened)

## Pass/Fail Gate

| Gate | Result | Evidence |
|---|---|---|
| Beats `B1_market_close` F1 & F2 OOS Brier/log-loss (CI, BH q<=0.05) | **False** | strict variants {'M_OFFSET': False, 'M_SCRIPT': False, 'M_T2735U': False, 'M_LGBM': False}; hist sig cells=0/192 |
| Positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 F3 (CI>0, BH q<=0.05) | **False** | F3 certifiable=False; NFL 1Q/1H market rows=0; NFL ET dates=12; settled dates=10; NFL results rows=0 |
| Fill-conditional maker adverse-selection reduction | **Not eligible** | shadow_sim NFL rows=0, matched F3 NFL tickers=0 |
| PBP 1H/1Q closing-line proxy beats B1 F1 & F2 (diagnostic) | **False** | strict variants {'M_SCRIPT': False, 'M_T2735U': False}; sig cells=0 |
| **Final verdict** | **NO EDGE** | formal cells=444, BH q<=0.05=0, Holm q<=0.05=0 |

## Coverage & Guardrails

- PBP 2023-2026 REG: 180,121 plays, 1040 games; team-game rows=2080; first-15 scripted plays median=15 (mean 15.0).
- Historical real-vig panel: 40,220 rows, seasons {2023: 12211, 2024: 13425, 2025: 14584}; 561 games; 145 ET dates; translated_main_fair used=0.
- F1: train 2023 -> test 2024; F2: train 2023-24 -> test 2025; zero gid overlap in both folds; historical ask=real-vig `1/over_decimal`, B1=`consensus_main market_p`, exact ceil taker fee.
- ET slate_date from UTC->America/New_York; Nov 28-29 excluded in F3; F3 outcomes from completed data/raw/nfl_games.csv (DNP/unplayed excluded).
- Local PBP covers 2023-2026 only (no 2018-2022 PBP locally); historical real-vig panel holds player props only (no historical 1H/1Q team prices).

## Mechanism Diagnostics

- First-15 scripted EPA gap mean=+0.0049 EPA/play (sd=0.2526); within-script EPA dispersion mean=0.9746.
- Persistence: team-season consecutive Pearson [(2023, 2024, '-0.151', 32), (2024, 2025, '0.063', 32), (2025, 2026, '0.023', 32)]; coach-team-season [(2023, 2024, '-0.088', 25), (2024, 2025, '0.202', 25), (2025, 2026, '0.112', 22)].
- Prior-vs-current game correlation (n_prev>=4, 2024-2026): team=0.017, coach=0.035, n=1536.
- ICC coach-season=0.022, team-season=0.022; coach-season gap sd=0.0737.
- High-minus-low coach/team script gap prior tercile (game-level OOS 2024-2026, n=512 high=256 low=256):

| Outcome | High mean | Low mean | Diff | 95% CI (game) | p(<=0) |
|---|---:|---:|---:|---|---:|
| q1_total | 9.180 | 8.801 | 0.3789 | [-0.60470, 1.35308] | 0.2369 |
| h1_total | 23.582 | 22.586 | 0.9961 | [-0.58381, 2.49694] | 0.1099 |
| h1_margin | 0.215 | 2.641 | -2.4258 | [-4.11322, -0.73119] | 0.9990 |
| h1_total_resid_vs_full_line | 1.166 | 0.256 | 0.9102 | [-0.68086, 2.45721] | 0.1259 |
| h1_margin_resid_vs_half_spread | 0.057 | 1.238 | -1.1816 | [-2.86783, 0.40982] | 0.9380 |
| home_q1_score | 0.688 | 0.695 | -0.0078 | [-0.08733, 0.06829] | 0.5732 |
| q1_any_score | 0.918 | 0.895 | 0.0234 | [-0.02687, 0.07341] | 0.1754 |

- Team-game early scoring by own coach script gap prior tercile (2024-2026, n=1024): team_q1_pts: diff=-0.4688 CI=[-0.98432, 0.05964] p=0.9615, team_h1_pts: diff=-0.7266 CI=[-1.58224, 0.08668] p=0.9635, team_h1_margin: diff=-1.5352 CI=[-2.77301, -0.28924] p=0.9930, team_q1_scored: diff=-0.0156 CI=[-0.07264, 0.04265] p=0.6982

## F1 / F2 Out-of-Sample vs `B1_market_close` (real-vig consensus_main, 35-70c ROI band)

- `delta = B1 - model`; positive is better. M_OFFSET: market logit recalibration only; M_SCRIPT: + base priors + causal first-15 scripted team/coach features; M_T2735U: + creative interactions/composites; M_LGBM: nonlinear anchored on M_T2735U features.

| Fold | Target | Variant | n | dBrier | CI(gid) | CI(date) | q_BH(gid) | dLogLoss(gid) | q_BH(LL,gid) | ROI sel n/ROI |
|---|---|---|---:|---:|---|---|---:|---:|---:|---|
| F1 | player_reception_yds_main | M_OFFSET | 2318 | -0.00046 | [-0.00139, 0.00040] | [-0.00147, 0.00063] | 1.0000 | -0.00092 | 1.0000 | 1/-100.00% |
| F1 | player_reception_yds_main | M_SCRIPT | 2318 | -0.00388 | [-0.00775, -0.00028] | [-0.00668, -0.00068] | 1.0000 | -0.00817 | 1.0000 | 590/-6.12% |
| F1 | player_reception_yds_main | M_T2735U | 2318 | -0.00522 | [-0.00927, -0.00156] | [-0.00812, -0.00172] | 1.0000 | -0.01101 | 1.0000 | 631/-5.33% |
| F1 | player_reception_yds_main | M_LGBM | 2318 | -0.01667 | [-0.02199, -0.01156] | [-0.02312, -0.01087] | 1.0000 | -0.03470 | 1.0000 | 2318/-9.86% |
| F1 | player_reception_yds_alt | M_OFFSET | 4417 | -0.00045 | [-0.00132, 0.00040] | [-0.00115, 0.00018] | 1.0000 | -0.00088 | 1.0000 | 88/-19.85% |
| F1 | player_reception_yds_alt | M_SCRIPT | 4417 | -0.00466 | [-0.00845, -0.00064] | [-0.00830, -0.00087] | 1.0000 | -0.00955 | 1.0000 | 798/-6.69% |
| F1 | player_reception_yds_alt | M_T2735U | 4417 | -0.00615 | [-0.01070, -0.00157] | [-0.01054, -0.00208] | 1.0000 | -0.01275 | 1.0000 | 846/-6.83% |
| F1 | player_reception_yds_alt | M_LGBM | 4417 | -0.01342 | [-0.01910, -0.00798] | [-0.02008, -0.00759] | 1.0000 | -0.02787 | 1.0000 | 4033/-9.14% |
| F1 | player_receptions_main | M_OFFSET | 2151 | -0.00128 | [-0.00212, -0.00048] | [-0.00227, -0.00040] | 1.0000 | -0.00264 | 1.0000 | 4/-33.27% |
| F1 | player_receptions_main | M_SCRIPT | 2151 | -0.00524 | [-0.00834, -0.00225] | [-0.00865, -0.00179] | 1.0000 | -0.01095 | 1.0000 | 277/-12.59% |
| F1 | player_receptions_main | M_T2735U | 2151 | -0.00565 | [-0.00875, -0.00251] | [-0.00951, -0.00206] | 1.0000 | -0.01186 | 1.0000 | 319/-10.50% |
| F1 | player_receptions_main | M_LGBM | 2151 | -0.01723 | [-0.02179, -0.01241] | [-0.02320, -0.01203] | 1.0000 | -0.03605 | 1.0000 | 2141/-12.54% |
| F1 | player_receptions_alt | M_OFFSET | 1279 | -0.00194 | [-0.00470, 0.00092] | [-0.00519, 0.00128] | 1.0000 | -0.00397 | 1.0000 | 57/-34.40% |
| F1 | player_receptions_alt | M_SCRIPT | 1279 | -0.01926 | [-0.02679, -0.01205] | [-0.02764, -0.01175] | 1.0000 | -0.04438 | 1.0000 | 25/-5.88% |
| F1 | player_receptions_alt | M_T2735U | 1279 | -0.01995 | [-0.02837, -0.01228] | [-0.02899, -0.01164] | 1.0000 | -0.04690 | 1.0000 | 38/-12.81% |
| F1 | player_receptions_alt | M_LGBM | 1279 | -0.00910 | [-0.01455, -0.00366] | [-0.01443, -0.00312] | 1.0000 | -0.01977 | 1.0000 | 528/-9.63% |
| F1 | player_rush_yds_main | M_OFFSET | 1119 | -0.00171 | [-0.00377, 0.00025] | [-0.00476, 0.00065] | 1.0000 | -0.00491 | 1.0000 | 2/-100.00% |
| F1 | player_rush_yds_main | M_SCRIPT | 1119 | -0.00771 | [-0.01197, -0.00358] | [-0.01202, -0.00379] | 1.0000 | -0.01700 | 1.0000 | 169/-22.52% |
| F1 | player_rush_yds_main | M_T2735U | 1119 | -0.00879 | [-0.01340, -0.00452] | [-0.01373, -0.00459] | 1.0000 | -0.01920 | 1.0000 | 206/-29.41% |
| F1 | player_rush_yds_main | M_LGBM | 1119 | -0.01990 | [-0.02617, -0.01358] | [-0.02653, -0.01329] | 1.0000 | -0.04162 | 1.0000 | 1083/-14.73% |
| F1 | player_rush_yds_alt | M_OFFSET | 2141 | -0.00062 | [-0.00245, 0.00101] | [-0.00247, 0.00123] | 1.0000 | -0.00134 | 1.0000 | n/a |
| F1 | player_rush_yds_alt | M_SCRIPT | 2141 | -0.01041 | [-0.01602, -0.00484] | [-0.01522, -0.00555] | 1.0000 | -0.02188 | 1.0000 | 336/-25.68% |
| F1 | player_rush_yds_alt | M_T2735U | 2141 | -0.01256 | [-0.01886, -0.00652] | [-0.01807, -0.00735] | 1.0000 | -0.02673 | 1.0000 | 424/-23.75% |
| F1 | player_rush_yds_alt | M_LGBM | 2141 | -0.01419 | [-0.02167, -0.00705] | [-0.02270, -0.00628] | 1.0000 | -0.02956 | 1.0000 | 1906/-10.98% |
| F2 | player_reception_yds_main | M_OFFSET | 2437 | -0.00029 | [-0.00067, 0.00013] | [-0.00069, 0.00009] | 1.0000 | -0.00061 | 1.0000 | 1/+57.38% |
| F2 | player_reception_yds_main | M_SCRIPT | 2437 | 0.00162 | [-0.00055, 0.00382] | [-0.00036, 0.00364] | 1.0000 | 0.00321 | 1.0000 | 322/-2.03% |
| F2 | player_reception_yds_main | M_T2735U | 2437 | 0.00118 | [-0.00111, 0.00336] | [-0.00101, 0.00338] | 1.0000 | 0.00232 | 1.0000 | 339/-0.04% |
| F2 | player_reception_yds_main | M_LGBM | 2437 | -0.01745 | [-0.02221, -0.01249] | [-0.02269, -0.01217] | 1.0000 | -0.03585 | 1.0000 | 2435/-12.78% |
| F2 | player_reception_yds_alt | M_OFFSET | 5387 | -0.00042 | [-0.00066, -0.00017] | [-0.00065, -0.00018] | 1.0000 | -0.00086 | 1.0000 | 2/+32.54% |
| F2 | player_reception_yds_alt | M_SCRIPT | 5387 | -0.00028 | [-0.00266, 0.00213] | [-0.00262, 0.00215] | 1.0000 | -0.00060 | 1.0000 | 964/-6.32% |
| F2 | player_reception_yds_alt | M_T2735U | 5387 | -0.00090 | [-0.00330, 0.00154] | [-0.00322, 0.00152] | 1.0000 | -0.00186 | 1.0000 | 981/-7.97% |
| F2 | player_reception_yds_alt | M_LGBM | 5387 | -0.02104 | [-0.02622, -0.01559] | [-0.02623, -0.01600] | 1.0000 | -0.04335 | 1.0000 | 5372/-14.77% |
| F2 | player_receptions_main | M_OFFSET | 2366 | -0.00016 | [-0.00028, -0.00004] | [-0.00026, -0.00006] | 1.0000 | -0.00032 | 1.0000 | n/a |
| F2 | player_receptions_main | M_SCRIPT | 2366 | 0.00003 | [-0.00192, 0.00207] | [-0.00209, 0.00211] | 1.0000 | 0.00006 | 1.0000 | 123/-7.03% |
| F2 | player_receptions_main | M_T2735U | 2366 | -0.00043 | [-0.00242, 0.00163] | [-0.00265, 0.00171] | 1.0000 | -0.00088 | 1.0000 | 152/-13.31% |
| F2 | player_receptions_main | M_LGBM | 2366 | -0.01911 | [-0.02383, -0.01424] | [-0.02331, -0.01400] | 1.0000 | -0.03958 | 1.0000 | 2351/-13.57% |
| F2 | player_receptions_alt | M_OFFSET | 610 | -0.00043 | [-0.00187, 0.00106] | [-0.00173, 0.00077] | 1.0000 | -0.00104 | 1.0000 | n/a |
| F2 | player_receptions_alt | M_SCRIPT | 610 | -0.00691 | [-0.01332, -0.00115] | [-0.01257, -0.00156] | 1.0000 | -0.01475 | 1.0000 | 70/-28.50% |
| F2 | player_receptions_alt | M_T2735U | 610 | -0.00756 | [-0.01400, -0.00108] | [-0.01358, -0.00208] | 1.0000 | -0.01653 | 1.0000 | 75/-29.36% |
| F2 | player_receptions_alt | M_LGBM | 610 | -0.01997 | [-0.02887, -0.01115] | [-0.02853, -0.01119] | 1.0000 | -0.04202 | 1.0000 | 552/-14.69% |
| F2 | player_rush_yds_main | M_OFFSET | 1177 | 0.00032 | [-0.00114, 0.00185] | [-0.00126, 0.00183] | 1.0000 | 0.00071 | 1.0000 | n/a |
| F2 | player_rush_yds_main | M_SCRIPT | 1177 | -0.00220 | [-0.00543, 0.00104] | [-0.00578, 0.00133] | 1.0000 | -0.00454 | 1.0000 | 110/+2.80% |
| F2 | player_rush_yds_main | M_T2735U | 1177 | -0.00238 | [-0.00575, 0.00097] | [-0.00584, 0.00125] | 1.0000 | -0.00490 | 1.0000 | 127/-4.26% |
| F2 | player_rush_yds_main | M_LGBM | 1177 | -0.01861 | [-0.02516, -0.01198] | [-0.02583, -0.01189] | 1.0000 | -0.03829 | 1.0000 | 1172/-12.66% |
| F2 | player_rush_yds_alt | M_OFFSET | 2607 | 0.00018 | [-0.00098, 0.00142] | [-0.00112, 0.00148] | 1.0000 | 0.00036 | 1.0000 | n/a |
| F2 | player_rush_yds_alt | M_SCRIPT | 2607 | -0.00239 | [-0.00703, 0.00207] | [-0.00639, 0.00171] | 1.0000 | -0.00495 | 1.0000 | 530/-10.26% |
| F2 | player_rush_yds_alt | M_T2735U | 2607 | -0.00299 | [-0.00754, 0.00187] | [-0.00697, 0.00114] | 1.0000 | -0.00622 | 1.0000 | 532/-10.39% |
| F2 | player_rush_yds_alt | M_LGBM | 2607 | -0.01781 | [-0.02525, -0.01020] | [-0.02693, -0.00916] | 1.0000 | -0.03706 | 1.0000 | 2600/-11.99% |

- Best Brier delta cell: F2|player_reception_yds_main|M_SCRIPT|gid effect=0.00162 q_BH=1.0000.
- Formal cells: 444 total; BH q<=0.05=0; Holm q<=0.05=0; hist B1 sig=0; selection ROI sig (n_selected>=10)=0.

## PBP 1H/1Q Closing-Line Proxy WF (diagnostic market-line baseline, not direct 1H quote)

| Fold | Target | Variant | n | dBrier | CI(gid) | q_BH(gid) | dLogLoss(gid) |
|---|---|---|---:|---:|---|---:|---:|
| F1 | H1_OVER | M_SCRIPT | 272 | -0.01576 | [-0.02793, -0.00201] | 1.0000 | -0.03146 |
| F1 | H1_OVER | M_T2735U | 272 | -0.01382 | [-0.02900, 0.00134] | 1.0000 | -0.02877 |
| F2 | H1_OVER | M_SCRIPT | 272 | -0.00287 | [-0.01164, 0.00530] | 1.0000 | -0.00622 |
| F2 | H1_OVER | M_T2735U | 272 | -0.00276 | [-0.01195, 0.00639] | 1.0000 | -0.00613 |
| F3P | H1_OVER | M_SCRIPT | 224 | -0.00694 | [-0.01781, 0.00413] | 1.0000 | -0.01467 |
| F3P | H1_OVER | M_T2735U | 224 | -0.00847 | [-0.02086, 0.00360] | 1.0000 | -0.01794 |
| F1 | Q1_OVER | M_SCRIPT | 272 | -0.00187 | [-0.01042, 0.00577] | 1.0000 | -0.00569 |
| F1 | Q1_OVER | M_T2735U | 272 | -0.00072 | [-0.01062, 0.00882] | 1.0000 | -0.00247 |
| F2 | Q1_OVER | M_SCRIPT | 272 | -0.00287 | [-0.00992, 0.00336] | 1.0000 | -0.00751 |
| F2 | Q1_OVER | M_T2735U | 272 | -0.00246 | [-0.01100, 0.00647] | 1.0000 | -0.00763 |
| F3P | Q1_OVER | M_SCRIPT | 224 | -0.00661 | [-0.01678, 0.00341] | 1.0000 | -0.01751 |
| F3P | Q1_OVER | M_T2735U | 224 | -0.01359 | [-0.02627, -0.00153] | 1.0000 | -0.03714 |
| F1 | H1_HOME_COVER | M_SCRIPT | 272 | -0.03784 | [-0.05730, -0.01847] | 1.0000 | -0.08492 |
| F1 | H1_HOME_COVER | M_T2735U | 272 | -0.04375 | [-0.06433, -0.02219] | 1.0000 | -0.10284 |
| F2 | H1_HOME_COVER | M_SCRIPT | 272 | -0.00472 | [-0.01319, 0.00337] | 1.0000 | -0.00999 |
| F2 | H1_HOME_COVER | M_T2735U | 272 | -0.00681 | [-0.01543, 0.00168] | 1.0000 | -0.01438 |
| F3P | H1_HOME_COVER | M_SCRIPT | 224 | -0.01211 | [-0.02398, -0.00098] | 1.0000 | -0.02522 |
| F3P | H1_HOME_COVER | M_T2735U | 224 | -0.01300 | [-0.02487, -0.00160] | 1.0000 | -0.02736 |
| F1 | H1_HOME_LEAD | M_SCRIPT | 272 | -0.01758 | [-0.03390, -0.00256] | 1.0000 | -0.03808 |
| F1 | H1_HOME_LEAD | M_T2735U | 272 | -0.02283 | [-0.04017, -0.00612] | 1.0000 | -0.05057 |
| F2 | H1_HOME_LEAD | M_SCRIPT | 272 | -0.01077 | [-0.01934, -0.00228] | 1.0000 | -0.02343 |
| F2 | H1_HOME_LEAD | M_T2735U | 272 | -0.01211 | [-0.02077, -0.00350] | 1.0000 | -0.02659 |
| F3P | H1_HOME_LEAD | M_SCRIPT | 224 | -0.00303 | [-0.00958, 0.00388] | 1.0000 | -0.00866 |
| F3P | H1_HOME_LEAD | M_T2735U | 224 | -0.00362 | [-0.01101, 0.00357] | 1.0000 | -0.01021 |
| F1 | HOME_Q1_SCORE | M_SCRIPT | 272 | 0.00508 | [-0.00873, 0.01903] | 1.0000 | 0.00838 |
| F1 | HOME_Q1_SCORE | M_T2735U | 272 | -0.00188 | [-0.01970, 0.01533] | 1.0000 | -0.01192 |
| F2 | HOME_Q1_SCORE | M_SCRIPT | 272 | -0.01295 | [-0.02380, -0.00156] | 1.0000 | -0.03342 |
| F2 | HOME_Q1_SCORE | M_T2735U | 272 | -0.01079 | [-0.02244, 0.00056] | 1.0000 | -0.03021 |
| F3P | HOME_Q1_SCORE | M_SCRIPT | 224 | -0.00646 | [-0.02041, 0.00689] | 1.0000 | -0.01494 |
| F3P | HOME_Q1_SCORE | M_T2735U | 224 | -0.00801 | [-0.02132, 0.00556] | 1.0000 | -0.01847 |
| F1 | EARLY_HOME_SCORE_FIRST | M_SCRIPT | 272 | -0.01538 | [-0.02807, -0.00166] | 1.0000 | -0.03254 |
| F1 | EARLY_HOME_SCORE_FIRST | M_T2735U | 272 | -0.01768 | [-0.03348, -0.00221] | 1.0000 | -0.03869 |
| F2 | EARLY_HOME_SCORE_FIRST | M_SCRIPT | 272 | -0.01182 | [-0.01963, -0.00364] | 1.0000 | -0.02442 |
| F2 | EARLY_HOME_SCORE_FIRST | M_T2735U | 272 | -0.01188 | [-0.02049, -0.00331] | 1.0000 | -0.02466 |
| F3P | EARLY_HOME_SCORE_FIRST | M_SCRIPT | 224 | 0.00051 | [-0.00996, 0.01069] | 1.0000 | 0.00212 |
| F3P | EARLY_HOME_SCORE_FIRST | M_T2735U | 224 | -0.00158 | [-0.01250, 0.00873] | 1.0000 | -0.00209 |

## F3 Dec-2026 Real Kalshi (diagnostic full-game alt ladder)

- Coverage audit: quote_time_log global rows=2,958,020, tickers=65,478, ET dates=24; Nov 28-29 rows excluded=0; results.jsonl rows=30,799 NFL rows=0.
- NFL series in quote_time_log: [('KXNFLSPREAD', 64634, 1002, 39, 12), ('KXNFLTOTAL', 47804, 741, 39, 12), ('KXNFLGAME', 5032, 78, 39, 12)]; 1Q/1H market rows=0.
- F3 band rows=1212 settled=1054 games=34 dates=10; F3 gate certifiable=False (no 1Q/1H NFL markets, 12 ET dates < 15, 0 NFL results rows).

| Arm | Target | n | games | dates | hit | mean ask | ROI | CI(gid) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| F3_ALL_NFL_FG_SPREAD_DIAG_TAKER | NFL_FG_SPREAD_DIAG | 542 | 34 | 10 | 0.5314 | 0.5250 | -2.51% | [-0.04533, -0.00465] |
| F3_ALL_NFL_FG_TOTAL_DIAG_TAKER | NFL_FG_TOTAL_DIAG | 512 | 34 | 10 | 0.5098 | 0.5194 | -5.50% | [-0.07784, -0.03173] |

## Maker Simulation & Frozen Evaluator

- `maker_fill_simulator.py` (`standardize_shadow_cache`) on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9,989 rows, sports {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0, matched F3 NFL tickers=0. No maker claim possible; raw shadow_quotes.db not opened (offloaded).
- `frozen_evaluator.py` on M_T2735U pooled F1+F2 OOS band rows: n=4670, hit=0.4897, brier_model=0.25811, log_loss=0.71013, ece=0.09981, roi_pre_fee=-6.61%, roi_post_fee=-10.04%, cluster_gid_CI=[-0.1423720326267179, -0.057171128248623686].
- `blind_recompute.py`: result=**PROMOTE_OK**, n_recomputed=4670, blocks=[], comparisons=[('n', 'MATCH'), ('hit_rate', 'MATCH'), ('brier_model', 'MATCH'), ('log_loss', 'MATCH'), ('roi_pre_fee', 'MATCH'), ('roi_post_fee', 'MATCH')].

## Limitations & Notes
- Local nflverse PBP covers 2023-2026 only; requested 2018-2025 PBP history is not present locally.
- Historical real-vig book panel contains player props only; no historical 1H/1Q team totals or alt spreads exist locally.
- F3 quote_time_log NFL slice has only full-game spread/total/moneyline on 12 ET dates and 0 NFL rows in results.jsonl; no 1Q/1H markets exist -> F3 gate cannot certify.
- research/freebuff_runs/fbq404_work/shadow_sim.parquet has 0 NFL rows; no maker-ROI/adverse-selection claim is possible.
- PBP 1H/1Q proxy uses full-game closing lines as market baseline; it is mechanism evidence, not a direct 1H tradeable quote.
- No translated_main_fair rows used; clean book_2023_2025 real-vig consensus_main only. No live wiring/API/secrets/bets; no SQLite opened.

## Artifacts & Guardrails
- Script, metrics JSON and this report live in `research/freebuff_runs/`; temporary prediction dumps deleted after frozen evaluator; appended 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`; no git commit/push.
