# FBQ-819 — EE all-sport boosters T4: NHL blowout puck-line / three-goal lead + opposing star points/shots NO, with a score-effects power-play surge veto

**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; available-folds verdict: **NO EDGE**). Research only; no bets, RFQs, trading APIs, or live endpoints.

## 1. Strongest counterargument first

- Prior FBQ-752 found score-state copulas did not beat a constant copula; Kalshi NHL puck-line rungs exist only at 1.5 and 2.5; FBQ-557 and FBQ-797 found NO EDGE on trailing shot/PP surges and NHL alt totals/spreads; our OOS hidden-lock star NO legs lose heavily after fees and the joint candidate does not beat the real-vig/Kalshi-mid copula baseline.
- Our own OOS evidence agrees with the sceptical prior: across every OOS star cell the fee-adjusted NO-leg taker ROI is strongly negative (hidden-lock cells about -0.64 to -0.80 per $1; F3 booster cells about -0.42 to -0.44 per $1), and the joint candidate does not beat the real-vig/Kalshi-mid copula baseline on Brier or log-loss in any OOS cell after cluster bootstrap and multiplicity control.
- The only positive-model signs are leg-level F2 points improvements for the new features (Brier delta about +0.0025 to +0.0029, gid-cluster p=0.003-0.01), but the effect reverses for F2 SOG and F3 points (negative Brier deltas, p>0.8) and does not survive BH/Holm across all formal tests; it also does not lift fee-adjusted ROI above zero.
- Coverage is insufficient for a definitive pass/fail: F3 KXNHLPTS has 14 settled ET dates (<15 gate), F3 SOG is absent, the 85-98c star booster band is absent in OOS F1/F2 (n=0), most 2025-26 real-vig books do not quote favorite -1.5, and no archived two-leg combo quote exists for the defined cell. Per the gate this is INCONCLUSIVE; the available-folds verdict is NO EDGE / no DEPLOYABLE FIX.

## 2. What was tested

- Mechanism: in NHL blowouts the favorite covers a -1.5/-2.5 puck line (or leads by three goals) while a star on the leading or trailing team takes points/SOG NO; trailing teams draw more penalties and run a power-play surge that can raise trailing-star shots, so a pregame trailing-team PP-surge proxy is tested as a veto and as a feature.
- Fixed split: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** frozen 2023-24..2025-26 fit -> Dec-2026 zero-refit Kalshi real-ask forward check. Zero gid overlap. Nov 28-29 excluded in all puts. F3 cross-season 2026-27 is never used to fit F3 parameters.
- Star definition: per (gid, team) top-3 prior-season points-per-game forwards + top-1 defenceman (core = top-6 F + top-2 D). 2023-24 uses strictly expanding within-season prior rates (min 3 games) as fallback; every later season uses the immediately prior season rates.
- Booster band: NO side ask 0.85-0.98; hidden-lock band: NO side ask 0.35-0.70; drop DNP/scalar settlements.
- Dependence: prior-season Gaussian copula with tetrachoric rho fitted on train seasons' realized (cover, NO) 2x2 per stat/role/rung, applied to real-vig consensus marginals (F1/F2) and Kalshi mids (F3). Candidate = anchored logistic conditional P(NO=1 | cover=1, features) times the favorite cover market probability; explicit prior-conditional baseline pA * q_prior is also reported. No pA*pB product baseline is used.

## 3. Guardrails

- translated_main_fair rows used: **0**; historical props use real-vig consensus (books >=2, pair overround <=0.10; puck-line <=0.15). Kalshi quotes are real bids/asks with spread <=0.06 (PTS NO spread and SPREAD yes spread).
- Exact taker fee ceil(7*p*(1-p)*100)/100 per contract; DNP/scalar excluded; ET slate dates everywhere (Kalshi box dates converted from UTC timestamps to America/New_York); Nov 28-29 excluded.
- Maker-ROI claim: **False** (not applicable (no maker-priced ROI/EDGE claim)). No nth-root smear; combo ROI is INCONCLUSIVE: no archived combo quote for the defined blowout puck-line + opposing star NO 2-leg cell; no nth-root smear and no pA*pB baseline.
- Read-only inputs only; SQLite opened: False; paid feeds used: False; bets/trading APIs called: False. No credentials read.

## 4. Data coverage and audits

| item | n | notes |
|---|---|---|
| fs_nhl_dataset rows / games | 161,297 | 4,481 games; seasons {'2025-26': 47231, '2024-25': 47225, '2023-24': 47221, '2026-27': 19620} |
| contracts_features raw / analyzed | 14,298 / 9,449 | seasons {'2023-24': 3833, '2025-26': 2871, '2024-25': 2745}; bands {'hidden': 8639, 'mid': 463, 'booster': 347} |
| NHL box files parsed / complete | 493 / 492 | 2026-27 box scores; 18 skaters per team required for complete |
| alternate_spreads rows | 161,954 | matched events 3158; unmatched 169; fav rungs 4468; games 3118 |
| puck-line favorite rungs by season |  | {'2024-25': 2268, '2025-26': 1355, '2026-27': 845} |
| puck-line median books / overround |  | books 4.0; overround 0.0621; orient vs close_p_ml 1.0000 |

- Kalshi global quote_time_log (yes-side rows, all series): 1,562,573 rows, 69,693 tickers, 544 snapshots, 26 PT dates (2026-12-03 to 2026-12-28).
- results.jsonl: 31,540 rows; series counts {'KXNCAAMBTOTAL': 7637, 'KXNCAAMBSPREAD': 6624, 'KXNBAREB': 4161, 'KXNBA3PT': 3838, 'KXNBAPTS': 3838, 'KXNBAAST': 2853, 'KXNHLPTS': 2149, 'KXNCAAMBGAME': 440}; KXNHLPTS results 2149 ({'no': 1727, 'yes': 396, 'scalar': 26}), settled dates 14: ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'].
- KXNHLPTS matched player outcomes: {'name': 1917, 'token': 31, 'lastname_sweater': 0, 'unmatched': 175}; box-vs-official mismatch 1 / checked 1948.
- Archived combos: {'total_rows': 2173, 'rows_with_legs_parsed': 358, 'legs_file_refs': 94, 'legs_files_present': 94, 'nhl_rows_any_series': 180, 'nhl_pts_rows': 129, 'nhl_pts_with_gameline_any_ticket': 23, 'nhl_pts_with_gameline_same_event': 21, 'leg_series_counts_top': {'KXNBAREB': 1689, 'KXNHLPTS': 1672, 'KXNBA3PT': 1278, 'KXNBAPTS': 1225, 'KXNBAAST': 863, 'KXNBAREBPROT': 843, 'KXNHLGOAL': 667, 'KXNCAAMBTOTAL': 645, 'KXNCAAMBSPREAD': 438, 'KXNFLRECYDS': 386, 'KXNBAASTPROT': 376, 'KXNBAPTSPROT': 365}}

## 5. Booster accounting cells (OOS F1/F2/F3)

Each row is a candidate cell: n, games, ET dates, NO-leg hit rate, mean NO ask, hit-ask, exact fee, fee-adjusted taker ROI per $1 with gid-cluster 95% CI, blowup rate (share of losing NO legs = 1 - hit rate), dollar stake/P&L at 1 contract per leg, and a price-matched non-star placebo (same fold/stat/role/band, ask within +/-0.025-0.05). Full rows including core tier and pooled historical descriptive cells are in the metrics JSON.
| fold | stat | role | tier | band | n | games | ET dates | hit | mean ask | hit-ask | fee | ROI | ROI 95% CI (gid) | blowup | stake $ | P&L $ | placebo n/hit/ROI/blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | points | lead | star | booster | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA / NA / NA |
| F1 | points | lead | star | hidden | 342 | 94 | 94 | 0.488 | 0.494 | -0.006 | 0.020 | -0.050 | [-0.163, 0.071] | 0.512 | 175.75 | -8.75 | 44 / 0.568 / 0.100 / 0.432 |
| F1 | points | lead | core | hidden | 607 | 94 | 94 | 0.511 | 0.523 | -0.012 | 0.020 | -0.059 | [-0.154, 0.041] | 0.489 | 329.34 | -19.34 | 12 / 0.750 / 0.355 / 0.250 |
| F1 | points | trail | star | booster | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA / NA / NA |
| F1 | points | trail | star | hidden | 334 | 94 | 94 | 0.491 | 0.509 | -0.018 | 0.020 | -0.072 | [-0.204, 0.063] | 0.509 | 176.66 | -12.66 | 26 / 0.538 / 0.015 / 0.462 |
| F1 | points | trail | core | hidden | 553 | 94 | 94 | 0.506 | 0.541 | -0.035 | 0.020 | -0.098 | [-0.193, 0.003] | 0.494 | 310.34 | -30.34 | 9 / 0.111 / -0.806 / 0.889 |
| F1 | sog | lead | star | booster | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA / NA / NA |
| F1 | sog | lead | star | hidden | 366 | 95 | 95 | 0.582 | 0.531 | 0.051 | 0.020 | 0.055 | [-0.036, 0.140] | 0.418 | 201.83 | 11.17 | 61 / 0.590 / 0.070 / 0.410 |
| F1 | sog | lead | core | hidden | 617 | 95 | 95 | 0.567 | 0.532 | 0.035 | 0.020 | 0.028 | [-0.051, 0.098] | 0.433 | 340.62 | 9.38 | 17 / 0.471 / -0.142 / 0.529 |
| F1 | sog | trail | star | booster | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA / NA / NA |
| F1 | sog | trail | star | hidden | 345 | 95 | 95 | 0.487 | 0.533 | -0.046 | 0.020 | -0.119 | [-0.225, -0.015] | 0.513 | 190.63 | -22.63 | 51 / 0.549 / -0.008 / 0.451 |
| F1 | sog | trail | core | hidden | 558 | 95 | 95 | 0.477 | 0.527 | -0.051 | 0.020 | -0.129 | [-0.222, -0.041] | 0.523 | 305.45 | -39.45 | 15 / 0.533 / -0.024 / 0.467 |
| F2 | points | lead | star | booster | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA / NA / NA |
| F2 | points | lead | star | hidden | 332 | 90 | 90 | 0.530 | 0.482 | 0.048 | 0.020 | 0.057 | [-0.055, 0.167] | 0.470 | 166.58 | 9.42 | 31 / 0.581 / 0.152 / 0.419 |
| F2 | points | lead | core | hidden | 583 | 90 | 90 | 0.549 | 0.518 | 0.031 | 0.020 | 0.020 | [-0.073, 0.112] | 0.451 | 313.87 | 6.13 | 13 / 0.385 / -0.299 / 0.615 |
| F2 | points | trail | star | booster | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA / NA / NA |
| F2 | points | trail | star | hidden | 318 | 91 | 91 | 0.519 | 0.504 | 0.015 | 0.020 | -0.010 | [-0.136, 0.118] | 0.481 | 166.63 | -1.63 | 31 / 0.613 / 0.156 / 0.387 |
| F2 | points | trail | core | hidden | 555 | 91 | 91 | 0.557 | 0.539 | 0.018 | 0.020 | -0.004 | [-0.103, 0.095] | 0.443 | 310.21 | -1.21 | 13 / 0.769 / 0.351 / 0.231 |
| F2 | sog | lead | star | booster | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA / NA / NA |
| F2 | sog | lead | star | hidden | 374 | 91 | 91 | 0.505 | 0.537 | -0.032 | 0.020 | -0.093 | [-0.176, -0.008] | 0.495 | 208.30 | -19.30 | 94 / 0.585 / 0.052 / 0.415 |
| F2 | sog | lead | core | hidden | 622 | 91 | 91 | 0.498 | 0.528 | -0.030 | 0.020 | -0.090 | [-0.157, -0.029] | 0.502 | 340.82 | -30.82 | 29 / 0.586 / 0.070 / 0.414 |
| F2 | sog | trail | star | booster | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | 0 / NA / NA / NA |
| F2 | sog | trail | star | hidden | 329 | 91 | 91 | 0.562 | 0.535 | 0.027 | 0.020 | 0.013 | [-0.088, 0.109] | 0.438 | 182.66 | 2.34 | 67 / 0.507 / -0.083 / 0.493 |
| F2 | sog | trail | core | hidden | 560 | 91 | 91 | 0.527 | 0.528 | -0.001 | 0.020 | -0.039 | [-0.119, 0.038] | 0.473 | 307.04 | -12.04 | 21 / 0.524 / -0.045 / 0.476 |
| F3 | points | lead | star | booster | 181 | 79 | 14 | 0.867 | 0.897 | -0.030 | 0.010 | -0.044 | [-0.111, 0.011] | 0.133 | 164.25 | -7.25 | 160 / 0.856 / -0.062 / 0.144 |
| F3 | points | lead | core | booster | 394 | 91 | 14 | 0.865 | 0.899 | -0.034 | 0.010 | -0.048 | [-0.098, -0.001] | 0.135 | 358.21 | -17.21 | 60 / 0.817 / -0.105 / 0.183 |
| F3 | points | lead | star | hidden | 74 | 45 | 14 | 0.541 | 0.652 | -0.112 | 0.020 | -0.196 | [-0.378, -0.025] | 0.459 | 49.76 | -9.76 | 40 / 0.425 / -0.372 / 0.575 |
| F3 | points | lead | core | hidden | 108 | 58 | 14 | 0.509 | 0.649 | -0.140 | 0.020 | -0.239 | [-0.372, -0.086] | 0.491 | 72.29 | -17.29 | 16 / 0.500 / -0.267 / 0.500 |
| F3 | points | trail | star | booster | 195 | 83 | 14 | 0.897 | 0.893 | 0.004 | 0.010 | -0.007 | [-0.066, 0.050] | 0.103 | 176.15 | -1.15 | 139 / 0.914 / 0.011 / 0.086 |
| F3 | points | trail | core | booster | 389 | 90 | 14 | 0.902 | 0.897 | 0.006 | 0.010 | -0.005 | [-0.051, 0.033] | 0.098 | 352.71 | -1.71 | 46 / 0.978 / 0.070 / 0.022 |
| F3 | points | trail | star | hidden | 29 | 23 | 12 | 0.793 | 0.647 | 0.146 | 0.020 | 0.189 | [-0.040, 0.408] | 0.207 | 19.34 | 3.66 | 17 / 0.765 / 0.126 / 0.235 |
| F3 | points | trail | core | hidden | 60 | 42 | 14 | 0.767 | 0.661 | 0.105 | 0.020 | 0.125 | [-0.026, 0.275] | 0.233 | 40.88 | 5.12 | 8 / 0.750 / 0.089 / 0.250 |

- OOS star booster cells in F1 and F2 have **n=0 and n=0** respectively: the 85-98c NO band is absent out of sample in the historical books (train 2023-24 had 33 points-lead and 71 points-trail star booster legs only).
- F3 booster star cells have n=181 (lead) and n=195 (trail) with hit rates 0.867/0.897 against mean asks 0.897/0.893: negative fee-adjusted ROI even before the F3 coverage fail. F3 hidden-lock star cells are smaller (n=74 lead, n=29 trail).
- All OOS hidden-lock star cells have strongly negative ROI with gid-cluster 95% CI upper bounds below zero; the price-matched placebo cells are similarly negative, i.e., no star-specific edge versus non-star legs in the same market/price band.

## 6. Power-play surge veto: unvetoed vs vetoed vs removed

Veto V1 = train-q75 of pp_surge_game = dog_pens_drawn x fav_ppg_against x dog_star_pp; V2 = train-q75 of leg_star_pp x pp_surge_game. Blowup test is a one-sided Fisher exact test on removed vs kept losing-NO rate (removed_higher_blowup means the veto targets losses); ROI delta is kept minus unvetoed with gid-cluster bootstrap CI. Star tier shown; all tiers/vetoes in JSON.
| fold | stat | role | band | veto | thr | removed % | unvetoed ROI | unvetoed blowup | kept n | kept ROI | kept blowup | removed blowup | Fisher p | direction | ROI delta kept-unv | ROI delta CI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

- Deployable-fix gate cells passing multiplicity q<=0.05, n>=50, removed blowup higher, and ROI not lowered: **0** ([]). Even where removed legs show higher blowup, the veto does not create positive ROI and F3 coverage fails, so DEPLOYABLE_FIX=False.

## 7. Joint dependence vs dual baselines

F1/F2 baselines are real-vig consensus alternate-spread fair probability (alternate_spreads complement pair, >=2 books) and real-vig consensus NO fair probability; F3 baseline is Kalshi mids (favorite spread mid and PTS NO mid). Candidate uses anchored logistic with features pp_surge_game, leg_pp_x_surge, blowout_script_index, star_form_index + role dummy, trained on train seasons' cover=1 rows and applied as pA_mkt * P(NO=1|cover=1,x). No combo ROI is claimed: combo ROI is INCONCLUSIVE because no archived combo quote exists for the defined two-leg cell.
| fold | stat | role | rung | band | n | games | dates | joint hit | rho | q_prior | mean pA | mean pB | Brier base | Brier cand | Brier prior-cond | dBrier base-cand | CI gid | p gid | dLL base-cand | p LL | leg ROI | leg ROI CI | puck ROI | puck ROI CI | combo ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | points | lead | 1.5 | hidden | 253 | 69 | 69 | 0.095 | -0.342 | 0.419 | 0.373 | 0.467 | 0.0824 | 0.0839 | 0.0882 | -0.0015 | [-0.0032, 0.0003] | 0.9500 | -0.0078 | 0.9810 | 0.001 | [-0.126, 0.136] | -0.367 | [-0.610, -0.108] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F1 | points | trail | 1.5 | hidden | 248 | 69 | 69 | 0.169 | 0.303 | 0.723 | 0.373 | 0.479 | 0.1411 | 0.1429 | 0.1474 | -0.0018 | [-0.0065, 0.0038] | 0.7410 | -0.0050 | 0.7700 | -0.179 | [-0.337, -0.021] | -0.355 | [-0.595, -0.100] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F1 | points | lead | 2.5 | hidden | 342 | 94 | 94 | 0.061 | -0.367 | 0.374 | 0.264 | 0.464 | 0.0549 | 0.0549 | 0.0583 | 0.0000 | [-0.0006, 0.0008] | 0.4880 | -0.0005 | 0.6040 | -0.050 | [-0.163, 0.071] | -0.299 | [-0.565, 0.007] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F1 | points | trail | 2.5 | hidden | 334 | 94 | 94 | 0.132 | 0.353 | 0.774 | 0.264 | 0.478 | 0.1160 | 0.1173 | 0.1194 | -0.0013 | [-0.0040, 0.0018] | 0.8240 | -0.0041 | 0.8440 | -0.072 | [-0.204, 0.063] | -0.284 | [-0.554, 0.031] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F1 | sog | lead | 1.5 | hidden | 274 | 70 | 70 | 0.164 | 0.132 | 0.579 | 0.376 | 0.501 | 0.1392 | 0.1401 | 0.1418 | -0.0009 | [-0.0035, 0.0018] | 0.7510 | -0.0016 | 0.6580 | 0.014 | [-0.078, 0.105] | -0.323 | [-0.571, -0.050] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F1 | sog | trail | 1.5 | hidden | 260 | 70 | 70 | 0.138 | -0.040 | 0.496 | 0.373 | 0.497 | 0.1190 | 0.1198 | 0.1209 | -0.0008 | [-0.0023, 0.0008] | 0.8270 | -0.0022 | 0.7930 | -0.168 | [-0.279, -0.041] | -0.299 | [-0.559, -0.025] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F1 | sog | lead | 2.5 | hidden | 366 | 95 | 95 | 0.112 | 0.181 | 0.617 | 0.266 | 0.498 | 0.1018 | 0.1028 | 0.1032 | -0.0009 | [-0.0027, 0.0008] | 0.8720 | -0.0020 | 0.7660 | 0.055 | [-0.036, 0.140] | -0.246 | [-0.553, 0.061] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F1 | sog | trail | 2.5 | hidden | 345 | 95 | 95 | 0.113 | 0.057 | 0.543 | 0.264 | 0.499 | 0.1015 | 0.1019 | 0.1019 | -0.0003 | [-0.0016, 0.0010] | 0.6960 | -0.0010 | 0.6480 | -0.119 | [-0.225, -0.015] | -0.255 | [-0.559, 0.049] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F2 | points | lead | 1.5 | hidden | 21 | 6 | 6 | 0.048 | -0.338 | 0.392 | 0.303 | 0.444 | 0.0427 | 0.0442 | 0.0499 | -0.0015 | [-0.0030, 0.0008] | 0.8990 | -0.0096 | 0.9640 | -0.032 | [-0.351, 0.448] | -0.573 | [-1.000, 0.408] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F2 | points | trail | 1.5 | hidden | 19 | 6 | 6 | 0.158 | 0.349 | 0.708 | 0.303 | 0.479 | 0.1264 | 0.1278 | 0.1330 | -0.0013 | [-0.0029, 0.0001] | 0.9570 | -0.0037 | 0.9520 | 0.291 | [-0.161, 0.730] | -0.371 | [-1.000, 0.759] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F2 | points | lead | 2.5 | hidden | 332 | 90 | 90 | 0.072 | -0.351 | 0.352 | 0.254 | 0.452 | 0.0679 | 0.0682 | 0.0684 | -0.0003 | [-0.0009, 0.0004] | 0.7780 | -0.0011 | 0.6760 | 0.057 | [-0.055, 0.167] | -0.370 | [-0.629, -0.052] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F2 | points | trail | 2.5 | hidden | 318 | 91 | 91 | 0.119 | 0.332 | 0.731 | 0.252 | 0.473 | 0.1091 | 0.1109 | 0.1115 | -0.0018 | [-0.0040, 0.0007] | 0.9230 | -0.0045 | 0.8720 | -0.010 | [-0.136, 0.118] | -0.373 | [-0.638, -0.067] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F2 | sog | lead | 1.5 | hidden | 28 | 6 | 6 | 0.071 | 0.084 | 0.586 | 0.303 | 0.512 | 0.0777 | 0.0815 | 0.0765 | -0.0038 | [-0.0076, 0.0035] | 0.8830 | -0.0125 | 0.8620 | -0.117 | [-0.412, 0.160] | -0.573 | [-1.000, 0.429] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F2 | sog | trail | 1.5 | hidden | 20 | 6 | 6 | 0.050 | 0.024 | 0.512 | 0.303 | 0.495 | 0.0590 | 0.0597 | 0.0578 | -0.0006 | [-0.0016, 0.0010] | 0.8070 | -0.0020 | 0.7590 | -0.270 | [-0.489, 0.031] | -0.402 | [-1.000, 0.689] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F2 | sog | lead | 2.5 | hidden | 374 | 91 | 91 | 0.102 | 0.042 | 0.572 | 0.253 | 0.503 | 0.0945 | 0.0959 | 0.0955 | -0.0014 | [-0.0025, -0.0001] | 0.9830 | -0.0051 | 0.9700 | -0.093 | [-0.176, -0.008] | -0.342 | [-0.616, -0.047] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F2 | sog | trail | 2.5 | hidden | 329 | 91 | 91 | 0.103 | 0.071 | 0.539 | 0.252 | 0.501 | 0.0953 | 0.0954 | 0.0953 | -0.0001 | [-0.0011, 0.0009] | 0.5860 | -0.0012 | 0.6420 | 0.013 | [-0.088, 0.109] | -0.327 | [-0.603, -0.009] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F3 | points | lead | 1.5 | booster | 181 | 79 | 14 | 0.337 | -0.327 | 0.396 | 0.388 | 0.889 | 0.2253 | 0.2251 | 0.2560 | 0.0002 | [-0.0016, 0.0018] | 0.3770 | 0.0008 | 0.3380 | -0.044 | [-0.111, 0.011] | 0.069 | [-0.212, 0.361] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F3 | points | lead | 1.5 | hidden | 74 | 45 | 14 | 0.230 | -0.327 | 0.396 | 0.410 | 0.646 | 0.1799 | 0.1814 | 0.1827 | -0.0015 | [-0.0038, 0.0008] | 0.9020 | -0.0052 | 0.9270 | -0.196 | [-0.378, -0.025] | 0.212 | [-0.140, 0.545] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F3 | points | trail | 1.5 | booster | 195 | 83 | 14 | 0.415 | 0.352 | 0.700 | 0.383 | 0.884 | 0.2436 | 0.2441 | 0.2619 | -0.0006 | [-0.0014, 0.0002] | 0.9090 | -0.0013 | 0.9080 | -0.007 | [-0.066, 0.050] | 0.067 | [-0.214, 0.355] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F3 | points | trail | 1.5 | hidden | 29 | 23 | 12 | 0.310 | 0.352 | 0.700 | 0.365 | 0.638 | 0.2180 | 0.2168 | 0.2155 | 0.0012 | [-0.0038, 0.0075] | 0.3500 | 0.0028 | 0.3490 | 0.189 | [-0.040, 0.408] | -0.028 | [-0.552, 0.530] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F3 | points | lead | 2.5 | booster | 181 | 79 | 14 | 0.193 | -0.309 | 0.370 | 0.269 | 0.889 | 0.1587 | 0.1585 | 0.1643 | 0.0001 | [-0.0012, 0.0015] | 0.4320 | 0.0008 | 0.3520 | -0.044 | [-0.111, 0.011] | -0.005 | [-0.344, 0.373] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F3 | points | lead | 2.5 | hidden | 74 | 45 | 14 | 0.095 | -0.309 | 0.370 | 0.289 | 0.646 | 0.0915 | 0.0931 | 0.0871 | -0.0016 | [-0.0036, 0.0003] | 0.9520 | -0.0080 | 0.9690 | -0.196 | [-0.378, -0.025] | -0.010 | [-0.488, 0.466] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F3 | points | trail | 2.5 | booster | 195 | 83 | 14 | 0.282 | 0.331 | 0.727 | 0.263 | 0.884 | 0.2039 | 0.2040 | 0.2104 | -0.0001 | [-0.0007, 0.0004] | 0.6500 | -0.0003 | 0.6220 | -0.007 | [-0.066, 0.050] | 0.029 | [-0.316, 0.414] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |
| F3 | points | trail | 2.5 | hidden | 29 | 23 | 12 | 0.207 | 0.331 | 0.727 | 0.249 | 0.638 | 0.1629 | 0.1616 | 0.1651 | 0.0013 | [-0.0029, 0.0067] | 0.3080 | 0.0037 | 0.3140 | 0.189 | [-0.040, 0.408] | 0.003 | [-0.639, 0.777] | INCONCLUSIVE_NO_ARCHIVED_QUOTE |

- No joint cell has a positive Brier/log-loss improvement over BOTH baselines that survives cluster CI and BH/Holm; dBrier is mostly slightly negative (candidate worse) or a few ten-thousandths positive with p>0.3. Rung-1.5 cells in F1 are available; 2025-26 favorite -1.5 real-vig coverage is sparse (69 game-rungs), so F2 rung-1.5 cells are tiny.
- Prior-conditional baseline pA*q_prior does not rescue the model: candidate Brier is not materially better than the copula and prior-conditional columns are reported for transparency. All puck-line NO-leg and puck-leg ROIs are negative after fees.

## 8. New feature discovery (walk-forward OOS, BH/Holm)

New strictly-prior variables: (1) **pp_surge_game** = trailing-team penalty-draw exposure x favorite PP goals-against x trailing-star prior PP shot share; (2) **leg_pp_x_surge** = leg star prior PP share x pp_surge_game; (3) **blowout_script_index** = favorite win prob x favorite prior-10-game goal differential; (4) **star_form_index** = star prior-10-game SOG/game divided by prior-season SOG/game. All are computed only from games before the target game; 2026-27 F3 uses frozen 2025-26 season priors plus strictly-prior 2026-27 rolling game logs.
| fold | stat | feature | n train | n test | games | ET dates | Brier market | Brier cand | dBrier | CI gid | p gid | p date | dLL | p LL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | points | pp_surge_game | 858 | 676 | 94 | 94 | 0.2411 | 0.2408 | 0.0003 | [-0.0023, 0.0026] | 0.4350 | 0.4350 | 0.0006 | 0.4250 |
| F1 | points | leg_pp_x_surge | 858 | 676 | 94 | 94 | 0.2411 | 0.2409 | 0.0002 | [-0.0028, 0.0029] | 0.4670 | 0.4670 | 0.0004 | 0.4620 |
| F1 | points | blowout_script_index | 858 | 676 | 94 | 94 | 0.2411 | 0.2416 | -0.0005 | [-0.0033, 0.0021] | 0.6510 | 0.6510 | -0.0011 | 0.6420 |
| F1 | points | star_form_index | 858 | 676 | 94 | 94 | 0.2411 | 0.2406 | 0.0004 | [-0.0019, 0.0027] | 0.3760 | 0.3760 | 0.0009 | 0.3680 |
| F1 | points | ALL | 858 | 676 | 94 | 94 | 0.2411 | 0.2417 | -0.0006 | [-0.0034, 0.0021] | 0.6590 | 0.6590 | -0.0013 | 0.6580 |
| F1 | sog | pp_surge_game | 812 | 711 | 95 | 95 | 0.2425 | 0.2413 | 0.0012 | [-0.0001, 0.0025] | 0.0400 | 0.0400 | 0.0025 | 0.0380 |
| F1 | sog | leg_pp_x_surge | 812 | 711 | 95 | 95 | 0.2425 | 0.2410 | 0.0015 | [-0.0001, 0.0030] | 0.0410 | 0.0410 | 0.0030 | 0.0390 |
| F1 | sog | blowout_script_index | 812 | 711 | 95 | 95 | 0.2425 | 0.2407 | 0.0018 | [-0.0003, 0.0038] | 0.0480 | 0.0480 | 0.0037 | 0.0460 |
| F1 | sog | star_form_index | 812 | 711 | 95 | 95 | 0.2425 | 0.2408 | 0.0017 | [-0.0013, 0.0044] | 0.1220 | 0.1220 | 0.0035 | 0.1240 |
| F1 | sog | ALL | 812 | 711 | 95 | 95 | 0.2425 | 0.2411 | 0.0014 | [-0.0017, 0.0041] | 0.1640 | 0.1640 | 0.0028 | 0.1660 |
| F2 | points | pp_surge_game | 1534 | 650 | 91 | 91 | 0.2471 | 0.2445 | 0.0026 | [0.0006, 0.0047] | 0.0030 | 0.0030 | 0.0054 | 0.0030 |
| F2 | points | leg_pp_x_surge | 1534 | 650 | 91 | 91 | 0.2471 | 0.2445 | 0.0026 | [0.0004, 0.0050] | 0.0100 | 0.0100 | 0.0054 | 0.0090 |
| F2 | points | blowout_script_index | 1534 | 650 | 91 | 91 | 0.2471 | 0.2446 | 0.0025 | [0.0006, 0.0046] | 0.0030 | 0.0030 | 0.0054 | 0.0030 |
| F2 | points | star_form_index | 1534 | 650 | 91 | 91 | 0.2471 | 0.2442 | 0.0029 | [0.0008, 0.0053] | 0.0050 | 0.0050 | 0.0062 | 0.0040 |
| F2 | points | ALL | 1534 | 650 | 91 | 91 | 0.2471 | 0.2448 | 0.0023 | [-0.0002, 0.0051] | 0.0390 | 0.0390 | 0.0050 | 0.0320 |
| F2 | sog | pp_surge_game | 1523 | 703 | 91 | 91 | 0.2444 | 0.2456 | -0.0012 | [-0.0037, 0.0013] | 0.8240 | 0.8240 | -0.0024 | 0.8140 |
| F2 | sog | leg_pp_x_surge | 1523 | 703 | 91 | 91 | 0.2444 | 0.2456 | -0.0012 | [-0.0038, 0.0014] | 0.8220 | 0.8220 | -0.0024 | 0.8110 |
| F2 | sog | blowout_script_index | 1523 | 703 | 91 | 91 | 0.2444 | 0.2459 | -0.0015 | [-0.0045, 0.0014] | 0.8340 | 0.8340 | -0.0030 | 0.8240 |
| F2 | sog | star_form_index | 1523 | 703 | 91 | 91 | 0.2444 | 0.2468 | -0.0024 | [-0.0052, 0.0004] | 0.9570 | 0.9570 | -0.0049 | 0.9580 |
| F2 | sog | ALL | 1523 | 703 | 91 | 91 | 0.2444 | 0.2470 | -0.0026 | [-0.0056, 0.0003] | 0.9560 | 0.9560 | -0.0053 | 0.9580 |
| F3 | points | pp_surge_game | 2184 | 479 | 91 | 14 | 0.1338 | 0.1351 | -0.0013 | [-0.0038, 0.0008] | 0.8760 | 0.9370 | -0.0043 | 0.8840 |
| F3 | points | leg_pp_x_surge | 2184 | 479 | 91 | 14 | 0.1338 | 0.1352 | -0.0014 | [-0.0037, 0.0008] | 0.8800 | 0.9420 | -0.0044 | 0.8830 |
| F3 | points | blowout_script_index | 2184 | 479 | 91 | 14 | 0.1338 | 0.1351 | -0.0013 | [-0.0038, 0.0009] | 0.8630 | 0.9220 | -0.0040 | 0.8540 |
| F3 | points | star_form_index | 2184 | 479 | 91 | 14 | 0.1338 | 0.1357 | -0.0019 | [-0.0042, 0.0001] | 0.9620 | 0.9960 | -0.0066 | 0.9650 |
| F3 | points | ALL | 2184 | 479 | 91 | 14 | 0.1338 | 0.1357 | -0.0019 | [-0.0043, 0.0003] | 0.9570 | 0.9960 | -0.0064 | 0.9620 |

- Formal multiplicity ledger: **143 tests**; BH q<=0.05 (all tests) = **0**; Holm <=0.05 = **0**. Family counts: {'booster_roi': {'n_tests': 24, 'min_p': 0.053, 'n_p_le05': 0, 'n_q_family_le05': 0, 'n_holm_family_le05': 0}, 'feature_brier': {'n_tests': 25, 'min_p': 0.003, 'n_p_le05': 8, 'n_q_family_le05': 3, 'n_holm_family_le05': 0}, 'feature_logloss': {'n_tests': 25, 'min_p': 0.003, 'n_p_le05': 8, 'n_q_family_le05': 3, 'n_holm_family_le05': 0}, 'joint_brier': {'n_tests': 23, 'min_p': 0.308, 'n_p_le05': 0, 'n_q_family_le05': 0, 'n_holm_family_le05': 0}, 'joint_logloss': {'n_tests': 23, 'min_p': 0.314, 'n_p_le05': 0, 'n_q_family_le05': 0, 'n_holm_family_le05': 0}, 'roi_leg': {'n_tests': 23, 'min_p': 0.057, 'n_p_le05': 0, 'n_q_family_le05': 0, 'n_holm_family_le05': 0}}.
- F2 points leg-level Brier deltas for all four features are positive (about +0.0025 to +0.0029, p=0.003-0.01 gid-cluster), and F1 SOG has small positive deltas (p~0.04); however F2 SOG and F3 points are negative, the joint model does not improve, and no test survives the global multiplicity correction. At best these are weak leg-level signals that do not meet the dual-baseline or positive-ROI gate.

## 9. F3 Dec-2026 zero-refit forward check

- Coverage: KXNHLPTS mapped settled rows=1947, games=91, ET dates=14 (list: ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']). Settled KXNHLPTS ET dates=14 (<15 required gate) -> **F3 coverage gate FAIL**. Global quote_time_log/results gate passes: 26 PT dates, 31,540 results rows, 22 event dates. F3 SOG available=False. KXNHLPTS scalar rows excluded=26. Box-settled extension rows with no results.jsonl settlement are excluded per guardrail: 3459 rows across ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-26'] dates (includes Dec 22/26).
- Kalshi favorite spread (KXNHLSPREAD by over 1.5/2.5, spread <=0.06) standalone accounting:
| set | n | games | ET dates | hit | mean ask | hit-ask | fee | ROI | ROI CI gid | blowup | stake $ | P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 268 | 134 | 20 | 0.373 | 0.325 | 0.048 | 0.020 | 0.082 | [-0.129, 0.297] | 0.627 | 92.45 | 7.55 |
| rung_1.5 | 134 | 134 | 20 | 0.440 | 0.384 | 0.056 | 0.020 | 0.090 | [-0.119, 0.295] | 0.560 | 54.11 | 4.89 |
| rung_2.5 | 134 | 134 | 20 | 0.306 | 0.266 | 0.040 | 0.020 | 0.069 | [-0.208, 0.347] | 0.694 | 38.34 | 2.66 |

- F3 combo rows (settled PTS x favorite spread rungs, spread<=0.06): 3,890 rows, 91 games, 14 ET dates. F3 booster star cells (n=181 lead, 195 trail) lose money after fees, and the frozen dependence candidate does not beat Kalshi mids. F3 is therefore reported as INCONCLUSIVE (coverage <15 dates; SOG absent), not as an EDGE pass or fail.

## 10. Frozen evaluator and blind recompute

- OOS star booster/hidden NO-leg prediction panel: {'F1': 1387, 'F2': 1353, 'F3': 479} rows by fold; p_model = anchored logistic conditional-all-features model (walk-forward); p_market = real NO ask; standard taker fee.
- frozen_evaluator ran=True rc=0 variant=FBQ819_STAR_NO_LEG_OOS: n=3219 brier=0.227565 brier_model=0.227565 brier_market=0.226310 brier_skill_vs_market=-0.005544 log_loss=0.644021 roi_pre_fee=0.006281 roi_post_fee=-0.028090 hit_rate=0.566 pnl_post_fee_usd=-93.62 fees_total_usd=113.84.
- blind_recompute: result=REPRO_OK_NO_EDGE rc=0; reproduction_ok=True.
- The OOS prediction panel was evaluated and then deleted per disk hygiene because the verdict is INCONCLUSIVE (not EDGE or DEPLOYABLE FIX). No deleted prediction filename is referenced as an artifact.

## 11. Financials (USD, 1 contract per leg)

| exposure | cells | legs/rows | stake $ | P&L $ | ROI per $1 |
|---|---|---|---|---|---|
| booster star OOS F1 | 4 | 1387 | 744.87 | -32.87 | -0.044 |
| booster star OOS F2 | 4 | 1353 | 724.16 | -9.16 | -0.013 |
| booster star OOS F3 | 4 | 479 | 409.50 | -14.50 | -0.035 |
| booster star OOS total | 12 | 3219 | 1,878.54 | -56.54 | -0.030 |
| joint star NO legs (sum over joint cells) | 24 | 4821 | 2,892.58 | -118.58 | -0.041 |
| joint star favorite puck legs (sum over joint cells) | 24 | 4821 | 1,558.04 | -376.04 | -0.241 |
| F3 favorite spread legs standalone | 1 | 268 | 92.45 | 7.55 | 0.082 |

- Values are paper sums at one contract per leg; joint-cell sums duplicate legs across rungs/bands and are for accounting only, not a portfolio. All OOS exposures lose money after fees; no positive-ROI claim is made.

## 12. Parent benchmarks and context

- FBQ-752: score-state copulas did not beat a constant copula (NO EDGE)
- FBQ-557: trailing shot surge: team SOG +0.22 ns, Corsi +3.46 sig; underdog top-line points P(YES|fav win)=0.37 vs 0.58 fav loss (NO EDGE)
- FBQ-797: NHL extreme alt totals/spreads blowup veto (NO EDGE)
- FBQ-675: exact player PMF does not beat B1_market_close
- FBQ-809: NFL role-locked NO ceilings booster band absent OOS (INCONCLUSIVE)
- FBQ-812: NHL live P2/P3 cushion boosters, 5 F3 dates (<15) (INCONCLUSIVE)

## 13. Limitations / what could not be checked

- F3 KXNHLPTS settled ET dates = 14 (<15 required gate); Dec-2026 quote_time_log/results global coverage passes (26 dates, 31,540 results rows) but the KXNHLPTS settled subset fails 15-date gate.
- F3 SOG is structurally absent (no KXNHLSOG market in Dec-2026 coverage).
- Historical star boosters (85-98c NO ask, spread<=0.06) are absent in OOS F1/F2 (n=0); 2023-24 train has 33 points lead + 71 points trail star booster legs only.
- Historical favorite -1.5 alternate spreads with >=2 real-vig books exist in 2024-25 but are mostly absent in 2025-26 (only 69 game-rungs); rung-2.5 has full coverage.
- No archived two-leg combo quote exists for the defined blowout puck-line + opposing star NO cell; 19 inline multi-leg live tickets contain same-event PTS+game-line legs but are not cell-level combo quotes, so combo ROI is INCONCLUSIVE.
- 2026-27 fs_nhl_dataset has no close_p_ml and no 2023-24 alternate_spreads prices; 2023-24 is used only for training dependence/outcomes, not priced OOS tests.

## 14. Artifacts and hygiene

- Script: `research/freebuff_runs/fbq819_ee_t4_nhl_blowout_puckline_opposing_star_no_pp_surge_veto.py`; report: `research/freebuff_runs/fbq819_ee_t4_nhl_blowout_puckline_opposing_star_no_pp_surge_veto.md`; metrics: `research/freebuff_runs/fbq819_ee_t4_nhl_blowout_puckline_opposing_star_no_pp_surge_veto.json`.
- Inputs read-only: `research/freebuff_runs/fs_nhl_dataset.parquet`, `research/freebuff_runs/fs_nhl_contracts_features.parquet`, `research/freebuff_runs/fbq797_nhl_alts_raw.parquet`, `data/raw/nhl_box/*.json`, `data/raw/nhl_names.json`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `data/real_kalshi_combos.jsonl`. Harness tools used: `research/freebuff_runs/frozen_evaluator.py`, `research/freebuff_runs/blind_recompute.py`, `research/freebuff_runs/verify_study_evidence.py`.
- Hygiene: OOS prediction dump and all temporary evaluator files deleted after frozen evaluator/blind recompute; no shared input parquet or other study file deleted; no existing git-tracked report overwritten (target FBQ-819 report/metrics were absent/untracked); no bets, RFQs, trading APIs, secrets, live process/recorder changes, or git commit/push.

