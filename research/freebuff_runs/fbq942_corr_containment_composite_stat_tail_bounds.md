# FBQ-942: Asynchronous versus synchronized composite-component quotes

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence: high against EDGE on available real leg asks; moderate on native combo execution because no native combo ask is present; generated 2026-12-29T17:20:27.520609+00:00)

## Executive summary (strongest counterargument first)
- **Counterargument:** Kalshi lists only single-leg player-prop asks, not a native synchronized composite/SGP ask. Any same-game product of two single-leg asks is a diagnostic, not an executable combo ROI. Fees and the two-leg ask spread can consume the apparent containment gap; the market may already charge for positive correlation.
- **Primary pre-registered test:** `same_pts_tpm_oo` at T-60 detection, repriced at the first synchronized snapshot strictly after detection (delay 0), canonical FBQ-911 Design B OOS folds, exact ceil taker fees.
- Primary synchronized panel: n=1099 / 15 ET dates / 110 games; median actual delay=29.7 min; synthetic joint diagnostic ROI=21.067% CI_gid=[9.844%, 32.607%] CI_date=[8.984%, 33.241%]; executable two-single-leg basket ROI=-7.772% CI_gid=[-12.133%, -3.419%] CI_date=[-12.425%, -2.893%].
- Proper score at the repriced snapshot (`p_model_entry` vs next Kalshi mid): dBrier=-0.00505 CI_gid=[-0.0092, -0.0010] dBrier_dateCI=[-0.0088, -0.0012]; dLL=-0.01678.
- Multiplicity: 338 formal tests in one global ledger; BH<=0.05=99, Holm<=0.05=0; ROI cells passing both CIs/BH/Holm/n>=50/>=15 dates=0.
- Price-matched placebo (permute outcomes within 0.05 product-ask bins, B=300): synthetic joint p=0.515 (observed=21.067%, placebo mean=21.080%); executable singles p=0.482 (observed=-7.772%, placebo mean=-7.863%).
- **Why this verdict:** The synthetic containment gap survives at the next synchronized quote (synth ROI 21.067%, CI [9.844%, 32.607%], BH q=0.0058, Holm q=0.1689), but it is not executable as a native combo and the executable two-single-leg basket loses after exact per-leg fees (ROI -7.772%, CI_gid [-12.133%, -3.419%], CI_date [-12.425%, -2.893%]). The primary model improves Brier/log-loss vs next Kalshi mid (dBrier -0.00505, dLL -0.01678) but fails global Holm (Holm q=1.0000 / 1.0000), and F3 has no real B1 book-close quote or native combo ask.
- **Next branches:** (i) Test native two-leg SGP/RFQ combo asks with synchronized timestamps on >=15 ET dates (kalshi_combo_legs carries per-leg asks only); (ii) test passive/maker execution or a native combo price cut where the synthetic containment gap can be captured without paying two single-leg asks and two fees.

## Data, fixed split, and guardrails
- Read-only inputs verified: `kalshi_pregame_snapshots.parquet` (3028906 rows), `kalshi_combo_legs.parquet` (17881 rows), `nba_player_box.parquet` (1306 rows; ET dates 2026-12-20..2026-12-26 (6 dates)), historical `fs_parlay_legs.parquet` and `fs_nba_base.parquet` (batch16 copies; root symlinks were broken), `quote_time_log/log/*.parquet`, `results.jsonl`, `fbq911_canonical_dec2026_split.json`.
- F3 real-ask coverage audit: Dec ET dates=22, valid settled ticker-sides=65271, F3 entry legs=16797, matched box=16409, DNP excluded=182, long legs=32818, dates=19, games=129; coverage gate (15+ dates, 23k+ legs)=True.
- F3 quote_log sport/series coverage: {'NBA': ['KXNBA3PT', 'KXNBAAST', 'KXNBAGAME', 'KXNBAPTS', 'KXNBAREB', 'KXNBASPREAD', 'KXNBATOTAL'], 'NCAAB': ['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL'], 'NFL': ['KXNFLGAME', 'KXNFLSPREAD', 'KXNFLTOTAL'], 'NHL': ['KXNHLGAME', 'KXNHLPTS', 'KXNHLSPREAD', 'KXNHLTOTAL']}. Only NBA has multiple player-prop series (KXNBAPTS/KXNBA3PT/KXNBAREB/KXNBAAST) suitable for same-player composite repricing; NFL/NCAAB have game-level series only and NHL has KXNHLPTS only, so F3 composite families are NBA-only.
- Historical equivalence: FBQ-625 F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 uses canonical Design B folds (12-03..06 -> 12-07..13; 12-03..13 -> 12-14..19; 12-03..19 -> 12-21..27), gap 12-20, fitting copula tau only on each fold's earlier training dates. Nov 28-29 excluded; zero game overlap.
- CoS-064: `translated_main_fair` not used (0 rows); real-vig `consensus_main` for historical NBA, real Kalshi asks for F3; spread<=0.05; exact taker fee `ceil(7*p*(1-p)*100)/100`; ET dates from UTC->America/New_York; DNP excluded. No SQLite opened; no maker-ROI claim.
- Independent-product reference only: with no native synchronized SGP/combo quote in quote_time_log or kalshi_combo_legs, the product of real single-leg Kalshi mids is used only as an independent probability reference and the product of real single-leg asks is a diagnostic; neither is an SGP baseline, and no SGP-relative or executable-combo ROI claim is made.

## 1. FBQ-625 strongest family reproduced (historical F1/F2)
| fold | cell | n | hit | mean B1 | mean T4 | dBrier T4 | CI_gid dBrier | dLL T4 | dBrier Gauss |
|---|---|---|---|---|---|---|---|---|---|
| F1 | same_pts_tpm_oo | 5842 | 0.344 | 0.240 | 0.341 | -0.01102 | [-0.0132, -0.0088] | -0.02765 | -0.01100 |
| F1 | same_pts_tpm_uu | 5842 | 0.404 | 0.260 | 0.399 | -0.02074 | [-0.0238, -0.0178] | -0.04982 | -0.02075 |
| F2 | same_pts_tpm_oo | 5476 | 0.352 | 0.242 | 0.344 | -0.01222 | [-0.0144, -0.0101] | -0.03097 | -0.01221 |
| F2 | same_pts_tpm_uu | 5476 | 0.407 | 0.258 | 0.398 | -0.02229 | [-0.0258, -0.0188] | -0.05336 | -0.02230 |

All historical NBA pair/triple cells (compact):
| fold | cell | n | dBrier T4/Vine | CI_gid | dLL |
|---|---|---|---|---|---|
| F1 | same_pr_oo | 6377 | -0.00055 | [-0.0011, -0.0000] | -0.00141 |
| F1 | same_pr_uu | 6377 | -0.00199 | [-0.0033, -0.0007] | -0.00523 |
| F1 | same_pa_oo | 6227 | 0.00004 | [-0.0001, 0.0002] | 0.00009 |
| F1 | same_pa_uu | 6227 | -0.00093 | [-0.0016, -0.0002] | -0.00240 |
| F1 | same_ra_oo | 6194 | -0.00015 | [-0.0003, 0.0000] | -0.00044 |
| F1 | same_ra_uu | 6194 | -0.00127 | [-0.0022, -0.0003] | -0.00325 |
| F1 | same_pts_tpm_oo | 5842 | -0.01102 | [-0.0132, -0.0088] | -0.02765 |
| F1 | same_pts_tpm_uu | 5842 | -0.02074 | [-0.0238, -0.0178] | -0.04982 |
| F1 | same_pra_oo | 6191 | -0.00052 | [-0.0009, -0.0002] | -0.00246 |
| F1 | same_pra_uu | 6191 | -0.00237 | [-0.0038, -0.0011] | -0.01052 |
| F2 | same_pr_oo | 6117 | -0.00060 | [-0.0011, -0.0001] | -0.00160 |
| F2 | same_pr_uu | 6117 | -0.00263 | [-0.0039, -0.0014] | -0.00660 |
| F2 | same_pa_oo | 5634 | -0.00005 | [-0.0002, 0.0001] | -0.00013 |
| F2 | same_pa_uu | 5634 | -0.00125 | [-0.0020, -0.0005] | -0.00317 |
| F2 | same_ra_oo | 5598 | -0.00017 | [-0.0005, 0.0002] | -0.00045 |
| F2 | same_ra_uu | 5598 | -0.00177 | [-0.0027, -0.0009] | -0.00454 |
| F2 | same_pts_tpm_oo | 5476 | -0.01222 | [-0.0144, -0.0101] | -0.03097 |
| F2 | same_pts_tpm_uu | 5476 | -0.02229 | [-0.0258, -0.0188] | -0.05336 |
| F2 | same_pra_oo | 5597 | -0.00071 | [-0.0012, -0.0003] | -0.00317 |
| F2 | same_pra_uu | 5597 | -0.00346 | [-0.0047, -0.0022] | -0.01332 |

## 2. Leg-quote timestamp alignment (parent T-60 entries)
| cell | entry pairs | dates | mismatched timestamps | share | mean abs delta sec |
|---|---|---|---|---|---|
| same_pts_tpm_oo | 1417 | 19 | 30 | 0.0212 | 60.6 |
| same_pts_tpm_uu | 1415 | 19 | 30 | 0.0212 | 60.7 |
| same_pr_oo | 1630 | 19 | 44 | 0.0270 | 54.7 |
| same_pa_oo | 1440 | 19 | 38 | 0.0264 | 71.8 |
| same_ra_oo | 1432 | 19 | 40 | 0.0279 | 62.1 |

## 3. F3 synchronized next-quote repricing (canonical Design B OOS)
Primary family and comparisons. Synthetic joint ROI uses product of real single-leg asks and one exact fee (diagnostic only); executable two-single-leg basket buys both legs separately and pays both fees.
| cell | delay min | n | dates | med actual delay | mean prod ask | synth ROI | CI_gid | CI_date | exec singles ROI | CI_gid | CI_date | dBrier vs next mid | dBrier CI_gid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo | 0 | 1099 | 15 | 29.7 | 0.196 | 21.067% | [9.844%, 32.607%] | [8.984%, 33.241%] | -7.772% | [-12.133%, -3.419%] | [-12.425%, -2.893%] | -0.00505 | [-0.0092, -0.0010] |
| same_pts_tpm_oo | 5 | 1099 | 15 | 29.7 | 0.196 | 21.067% | [9.720%, 32.977%] | [8.799%, 34.634%] | -7.772% | [-11.898%, -3.507%] | [-12.279%, -2.512%] | -0.00505 | [-0.0092, -0.0009] |
| same_pts_tpm_oo | 10 | 1099 | 15 | 29.7 | 0.196 | 21.067% | [9.636%, 32.782%] | [8.988%, 33.517%] | -7.772% | [-12.130%, -3.575%] | [-12.459%, -2.864%] | -0.00505 | [-0.0093, -0.0010] |
| same_pts_tpm_oo | 15 | 1096 | 15 | 29.8 | 0.196 | 21.435% | [10.298%, 33.490%] | [9.920%, 34.305%] | -7.646% | [-11.913%, -3.266%] | [-12.243%, -2.716%] | -0.00519 | [-0.0095, -0.0011] |
| same_pts_tpm_oo | 30 | 513 | 13 | 32.8 | 0.201 | 16.833% | [-0.488%, 34.218%] | [-0.426%, 35.879%] | -10.846% | [-17.437%, -3.266%] | [-17.686%, -3.725%] | -0.00337 | [-0.0092, 0.0023] |
| same_pts_tpm_uu | 0 | 1097 | 15 | 29.8 | 0.334 | 15.295% | [8.965%, 21.572%] | [9.187%, 21.603%] | -3.258% | [-6.406%, -0.079%] | [-6.547%, -0.089%] | -0.00644 | [-0.0093, -0.0034] |
| same_pts_tpm_uu | 5 | 1097 | 15 | 29.8 | 0.334 | 15.295% | [8.936%, 21.519%] | [9.382%, 21.223%] | -3.258% | [-6.464%, -0.149%] | [-6.688%, 0.112%] | -0.00644 | [-0.0095, -0.0035] |
| same_pts_tpm_uu | 10 | 1097 | 15 | 29.8 | 0.334 | 15.295% | [8.980%, 21.561%] | [9.604%, 21.498%] | -3.258% | [-6.548%, -0.036%] | [-6.757%, 0.015%] | -0.00644 | [-0.0093, -0.0035] |
| same_pts_tpm_uu | 15 | 1094 | 15 | 29.8 | 0.334 | 15.185% | [9.139%, 21.337%] | [8.957%, 21.416%] | -3.363% | [-6.689%, -0.196%] | [-6.823%, 0.041%] | -0.00635 | [-0.0094, -0.0033] |
| same_pts_tpm_uu | 30 | 515 | 13 | 32.8 | 0.333 | 21.812% | [12.156%, 31.522%] | [12.242%, 30.394%] | -0.763% | [-6.181%, 4.290%] | [-5.676%, 4.092%] | -0.00818 | [-0.0127, -0.0037] |
| same_pr_oo | 0 | 1261 | 15 | 29.8 | 0.201 | -2.938% | [-12.104%, 6.523%] | [-10.691%, 6.821%] | -8.137% | [-11.678%, -4.710%] | [-11.316%, -3.943%] | 0.00077 | [-0.0008, 0.0025] |
| same_pr_oo | 5 | 1261 | 15 | 29.8 | 0.201 | -2.938% | [-12.503%, 6.803%] | [-11.081%, 6.934%] | -8.137% | [-11.721%, -4.510%] | [-11.200%, -3.740%] | 0.00077 | [-0.0009, 0.0024] |
| same_pr_oo | 10 | 1261 | 15 | 29.8 | 0.201 | -2.938% | [-11.771%, 7.034%] | [-10.523%, 7.149%] | -8.137% | [-11.650%, -4.694%] | [-11.212%, -4.338%] | 0.00077 | [-0.0009, 0.0024] |
| same_pr_oo | 15 | 1259 | 15 | 29.8 | 0.201 | -3.029% | [-11.762%, 5.952%] | [-10.964%, 7.099%] | -8.198% | [-11.728%, -4.654%] | [-11.312%, -4.213%] | 0.00081 | [-0.0008, 0.0025] |
| same_pr_oo | 30 | 585 | 13 | 32.8 | 0.209 | -9.540% | [-22.585%, 3.735%] | [-23.197%, 6.021%] | -10.901% | [-15.946%, -5.679%] | [-16.644%, -5.121%] | 0.00202 | [-0.0006, 0.0047] |
| same_pr_oo | 45 | 1 | 1 | 60.3 | 0.199 | - | - | - | - | - | - | - | - |
| same_pa_oo | 0 | 1146 | 15 | 29.8 | 0.165 | -8.900% | [-19.236%, 1.741%] | [-17.918%, -0.898%] | -7.803% | [-12.070%, -3.646%] | [-11.795%, -4.156%] | 0.00035 | [-0.0002, 0.0009] |
| same_pa_oo | 5 | 1146 | 15 | 29.8 | 0.165 | -8.900% | [-19.217%, 1.858%] | [-17.758%, -0.203%] | -7.803% | [-11.644%, -3.631%] | [-12.322%, -4.108%] | 0.00035 | [-0.0002, 0.0009] |
| same_pa_oo | 10 | 1146 | 15 | 29.8 | 0.165 | -8.900% | [-19.520%, 2.125%] | [-18.186%, -0.843%] | -7.803% | [-12.058%, -3.632%] | [-11.785%, -4.077%] | 0.00035 | [-0.0002, 0.0009] |
| same_pa_oo | 15 | 1144 | 15 | 29.8 | 0.165 | -8.844% | [-19.376%, 2.151%] | [-17.713%, -0.496%] | -7.709% | [-12.003%, -3.414%] | [-11.996%, -4.119%] | 0.00036 | [-0.0002, 0.0009] |
| same_pa_oo | 30 | 543 | 13 | 32.8 | 0.170 | -4.322% | [-18.740%, 10.660%] | [-15.467%, 7.789%] | -7.542% | [-14.207%, -1.309%] | [-13.651%, -1.726%] | 0.00005 | [-0.0008, 0.0009] |
| same_ra_oo | 0 | 1109 | 15 | 29.7 | 0.170 | -11.300% | [-21.836%, -0.304%] | [-19.592%, -3.012%] | -9.020% | [-13.090%, -5.005%] | [-11.588%, -6.072%] | 0.00098 | [0.0002, 0.0017] |
| same_ra_oo | 5 | 1109 | 15 | 29.7 | 0.170 | -11.300% | [-21.680%, -0.899%] | [-18.903%, -2.446%] | -9.020% | [-13.108%, -4.991%] | [-11.714%, -5.897%] | 0.00098 | [0.0002, 0.0017] |
| same_ra_oo | 10 | 1109 | 15 | 29.7 | 0.170 | -11.300% | [-21.500%, -0.635%] | [-19.770%, -3.505%] | -9.020% | [-13.016%, -5.022%] | [-11.618%, -6.050%] | 0.00098 | [0.0002, 0.0018] |
| same_ra_oo | 15 | 1106 | 15 | 29.8 | 0.170 | -11.052% | [-21.514%, -0.599%] | [-18.465%, -3.113%] | -9.071% | [-13.234%, -5.179%] | [-11.837%, -6.052%] | 0.00095 | [0.0001, 0.0017] |
| same_ra_oo | 30 | 512 | 13 | 32.8 | 0.177 | -10.867% | [-24.460%, 3.121%] | [-15.942%, -5.991%] | -10.152% | [-16.065%, -4.406%] | [-14.011%, -4.801%] | 0.00103 | [0.0001, 0.0020] |

### Async per-leg next quote vs synchronized next quote (primary family)
| cell | mode | n | dates | median delay | synth ROI | exec singles ROI | dBrier vs mid |
|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo | async_next | 1099 | 15 | 29.7 | 21.067% | -7.772% | -0.00505 |
| same_pts_tpm_oo | sync_next | 1099 | 15 | 29.7 | 21.067% | -7.772% | -0.00505 |
| same_pts_tpm_uu | async_next | 1097 | 15 | 29.8 | 15.295% | -3.258% | -0.00644 |
| same_pts_tpm_uu | sync_next | 1097 | 15 | 29.8 | 15.295% | -3.258% | -0.00644 |

### Detection (parent T-60) diagnostic
| cell | n | dates | mean prod ask | synth ROI | exec singles ROI | dBrier vs entry mid |
|---|---|---|---|---|---|---|
| same_pts_tpm_oo | 1417 | 19 | 0.196 | 24.011% | -6.366% | -0.00497 |
| same_pts_tpm_uu | 1415 | 19 | 0.331 | 14.548% | -3.964% | -0.00595 |

## 4. Feature discovery (WF OOS, all included in global BH/Holm)
Incremental dBrier is measured against a train-fitted intercept-only recalibration baseline (`B1_RECAL` for historical; `KALSHI_MID_ENTRY_RECAL` for the Dec-2026 late PBP sweep), so a free intercept is not credited to the candidate variable.
| sweep | cell | variable | n_test | dates | dBrier | CI_gid | CI_date | p | weight |
|---|---|---|---|---|---|---|---|---|---|
| F1 | same_pts_tpm_oo | rotation_vol_blowout | 5823 | - | -0.00014 | [-0.0004, 0.0001] | [-0.0004, 0.0001] | 0.1584 | 0.046 |
| F2 | same_pts_tpm_oo | rotation_vol_blowout | 5452 | - | -0.00001 | [-0.0003, 0.0003] | [-0.0003, 0.0003] | 0.5087 | 0.050 |
| F1 | same_pts_tpm_oo | rest_pace | 5770 | - | 0.00005 | [-0.0001, 0.0002] | [-0.0000, 0.0001] | 0.9060 | -0.020 |
| F2 | same_pts_tpm_oo | rest_pace | 5398 | - | -0.00000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 0.2599 | -0.001 |
| F1 | same_pts_tpm_uu | rotation_vol_blowout | 5823 | - | -0.00002 | [-0.0002, 0.0002] | [-0.0002, 0.0002] | 0.4123 | 0.028 |
| F2 | same_pts_tpm_uu | rotation_vol_blowout | 5452 | - | -0.00012 | [-0.0003, 0.0000] | [-0.0003, 0.0000] | 0.0700 | 0.025 |
| F1 | same_pts_tpm_uu | rest_pace | 5770 | - | 0.00009 | [-0.0001, 0.0003] | [-0.0001, 0.0003] | 0.8721 | 0.030 |
| F2 | same_pts_tpm_uu | rest_pace | 5398 | - | 0.00002 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 0.7776 | 0.008 |
| F3_PBP_LATE | same_pts_tpm_oo | prior_q1_share | 139 | 2 | 0.00052 | [-0.0024, 0.0028] | [-0.0008, 0.0025] | 0.7491 | 0.113 |
| F3_PBP_LATE | same_pts_tpm_oo | prior_q4_share | 139 | 2 | 0.00197 | [-0.0009, 0.0048] | [0.0001, 0.0047] | 1.0000 | -0.136 |
| F3_PBP_LATE | same_pts_tpm_uu | prior_q1_share | 139 | 2 | -0.00003 | [-0.0014, 0.0013] | [-0.0014, 0.0009] | 0.4788 | 0.087 |
| F3_PBP_LATE | same_pts_tpm_uu | prior_q4_share | 139 | 2 | -0.00014 | [-0.0005, 0.0002] | [-0.0002, -0.0001] | 0.1929 | -0.016 |

## 5. Gate checks and verdict
| Gate | Required | Observed | Pass |
|---|---|---|---|
| Primary cell | same_pts_tpm_oo, delay 0 | n=1099, dates=15, games=110 | True |
| Synthetic joint diagnostic ROI > 0 + both CIs > 0 | >0, both lower>0 | ROI=21.067%, gid [9.844%, 32.607%], date [8.984%, 33.241%] | True |
| Executable two-single-leg basket ROI > 0 + both CIs > 0 | >0, both lower>0 | ROI=-7.772%, gid [-12.133%, -3.419%], date [-12.425%, -2.893%] | False |
| n >= 50 bets and >= 15 ET dates | n>=50, dates>=15 | n=1099, dates=15 | True |
| BH q <= 0.05 and Holm <= 0.05 (primary ROI) | both <=0.05 | BH=99/338 tests, Holm=0/338 tests | False |
| Model beats next Kalshi mid on Brier and log-loss | both metrics, CIs, BH and Holm | dBrier=-0.00505, dLL=-0.01678, pass=False | False |
| Model beats B1_market_close on Brier and log-loss | both metrics | F1=True, F2=True, F3 real B1 unavailable | False |
| Native same-game combo quote | real combo ask with timestamp | unavailable in quote_time_log; kalshi_combo_legs has per-leg asks only | False |
| Full F3 coverage gate | 15+ ET dates, 23k+ legs | dates=22, valid ticker-sides=65271, legs=32818, dates=19 | True |

**Verdict: NO EDGE.** The synthetic containment gap survives at the next synchronized quote (synth ROI 21.067%, CI [9.844%, 32.607%], BH q=0.0058, Holm q=0.1689), but it is not executable as a native combo and the executable two-single-leg basket loses after exact per-leg fees (ROI -7.772%, CI_gid [-12.133%, -3.419%], CI_date [-12.425%, -2.893%]). The primary model improves Brier/log-loss vs next Kalshi mid (dBrier -0.00505, dLL -0.01678) but fails global Holm (Holm q=1.0000 / 1.0000), and F3 has no real B1 book-close quote or native combo ask.

## 6. Artifacts and guardrails
- Script: `fbq942_corr_containment_composite_stat_tail_bounds.py`; metrics JSON: `fbq942_corr_containment_composite_stat_tail_bounds.json`; report: `fbq942_corr_containment_composite_stat_tail_bounds.md`.
- OOS predictions CSV is not written because the verdict is not EDGE or DEPLOYABLE FIX.
- No intermediate raw prediction dumps were created or left behind. No SQLite opened/written; no bets, APIs, secrets, recorder/live edits, git commit or push. No tracked report overwritten.
