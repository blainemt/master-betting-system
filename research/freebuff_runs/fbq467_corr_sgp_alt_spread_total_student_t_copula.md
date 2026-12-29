# FBQ-467: Same-Game Alt-Spread x Alt-Total Bivariate Student-t / Clayton / Gumbel Copula

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; zero live wiring.

## 1. Executive Summary
- **Gate:** hist matched F1&F2 improvement vs B1=False (F1=False, F2=True, n_pass_tests=30); tail-bust matched=False; |Delta_AS| reduction pass=False (n=0); F3 ROI both-cluster pass=False (both=0, gid-only=0).
- **Dependence:** NCAAB fav-margin residual vs total residual Spearman rho=-0.019274331521608998, Pearson r=-0.013915159736345491; NBA Spearman rho=0.010301724004073858, Pearson r=0.010133867502838068. Upper-tail 90/90 ratio vs independence: NCAAB 0.6478578892371999, NBA 0.8702746804460162; lower-tail 10/10 ratio: NCAAB 0.9665621734587256, NBA 0.8158825129181402.
- **Multiplicity:** tests=2434 with_p=2434, BH q<=0.05=118, Holm q<=0.05=0; B=2000 game- and ET-date-clustered bootstrap CIs.
- **F3 coverage:** quote_time_log unique legs=65,022, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled dates=22; gate=True; Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York; real Kalshi asks only (spread<=0.05), exact ceil taker fees.
- **Guardrails:** zero fs_parlay_legs translated_main_fair rows used (audit rows=0); no SQLite DB opened; maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (rows=9989, dates=10) plus full F3 quote-panel maker frontier; frozen_evaluator+blind_recompute on F3 primary pair diagnostic (temp files deleted).

## 2. Method & Data
- **Historical:** NCAAB Game-level closing_lines (2023-24..2025-26; book explicit close) + team_box rolling causal features; NBA ESPN closing lines + team_games causal rolling features. `y_fav = favorite margin - |spread_line|`, `y_tot = total - total_line`.
- **Copulas:** Gaussian, Student-t (grid nu 3..40, rho MLE), Clayton (lower tail), Gumbel (upper tail) on probability-integral transforms of Student-t marginals; pair cells: `FBO_2_5` favorite wins by over alt +2.5 AND total over alt +2.5; `FBO_5_5` favorite blowout +5.5 AND total over +5.5; `DGU_0_0` favorite fails main line AND total under main line; `DGU_ALT` favorite fails -2.5 alt AND total under -2.5 alt; `CLOSE_OVER` underdog covers main AND total over +2.5 alt; `BLOWOUT_UNDER` favorite blowout +5.5 AND total under -2.5 alt.
- **Creative t2735u variables:** NCAAB late-foul/close/pace/paint/fast-break/turnover interactions; NBA PBP-derived garbage-time, Q4 starter minutes, bench share, blown-lead/c comeback/trail-time interactions (`nba_*`), plus prior FBQ-457 features. All strictly pregame causal (team rolling priors, shift 1).
- **Tail-bust definition:** model top-quartile (top 25%) high-probability pair subset bust rate minus B1_INDEP all-rows bust rate (B1_INDEP probability is constant within a cell, so it has no dispersion to rank).
- **Maker timing:** shadow_sim.parquet diagnostic uses the cached late-window shadow fill cache (10 ET dates); full F3 quote-panel maker frontier uses causal T-150 entry snapshots and strictly-later pre-tip min ask quotes, both legs must fill. Primary taker/score F3 uses T-30 real asks.
- **F3 pairs:** real Kalshi KXNCAAMBSPREAD/TOTAL + KXNBASPREAD/TOTAL pregame T-30 real asks (spread<=0.05); anchors = Kalshi main lines (rung with mid closest 0.50); pair rungs nearest target offsets +/-2.5/5.5; both YES/NO sides; outcomes from cbb scores (NCAAB validated vs results.jsonl agreement=0.9965780059107171) and NBA box JSON scores (validated vs results where present=None).
- **Important F3 pricing caveat:** quote_time_log contains real single-leg Kalshi asks but no direct same-game spread x total combo asks; combo prices are constructed from the product of the two real Kalshi leg asks (`INDEP_ASK`) and with the documented same-game RFQ markup hurdle 1.1348 (`RFQ_TAX`). These are real-leg-ask combo proxies, not observed combo quotes; results are labeled accordingly and EDGE claims from proxy prices carry that limitation.

## 3. Copula Fit & Tail-Dependence Diagnostics
| Sport | Fold | Spec | Family | param | nu/rho | lam_L | lam_U | nll |
|---|---|---|---|---|---|---|---|---|
| NCAAB | F1 | B1_CONST | gaussian | {"rho": 0.008048818664143469} | 0.008048818664143469 | 0.0000 | 0.0000 | -0.2 |
| NCAAB | F1 | B1_CONST | student_t | {"nu": 40.0, "rho": 0.007270931300033905} | 40.0 | 0.0000 | 0.0000 | 4.6 |
| NCAAB | F1 | B1_CONST | clayton | {"theta": 0.026396898602231676} | 0.026396898602231676 | 0.0000 | 0.0000 | -1.4 |
| NCAAB | F1 | B1_CONST | gumbel | {"theta": 1.001} | 1.001 | 0.0000 | 0.0014 | 0.1 |
| NCAAB | F1 | PRIOR_FBQ457 | gaussian | {"rho": 0.00792263284021371} | 0.00792263284021371 | 0.0000 | 0.0000 | -0.2 |
| NCAAB | F1 | PRIOR_FBQ457 | student_t | {"nu": 40.0, "rho": 0.0071781965407591046} | 40.0 | 0.0000 | 0.0000 | 4.5 |
| NCAAB | F1 | T2735U_NEW | gaussian | {"rho": 0.008945894842063519} | 0.008945894842063519 | 0.0000 | 0.0000 | -0.2 |
| NCAAB | F1 | T2735U_NEW | student_t | {"nu": 40.0, "rho": 0.008127156497313576} | 40.0 | 0.0000 | 0.0000 | 4.3 |
| NCAAB | F1 | FULL | gaussian | {"rho": 0.009223884838393141} | 0.009223884838393141 | 0.0000 | 0.0000 | -0.2 |
| NCAAB | F1 | FULL | student_t | {"nu": 40.0, "rho": 0.008361095537200384} | 40.0 | 0.0000 | 0.0000 | 4.4 |
| NCAAB | F1 | FULL | clayton | {"theta": 0.02661152743704411} | 0.02661152743704411 | 0.0000 | 0.0000 | -1.4 |
| NCAAB | F1 | FULL | gumbel | {"theta": 1.001} | 1.001 | 0.0000 | 0.0014 | 0.1 |
| NCAAB | F2 | B1_CONST | gaussian | {"rho": -0.016056402418053218} | -0.016056402418053218 | 0.0000 | 0.0000 | -1.4 |
| NCAAB | F2 | B1_CONST | student_t | {"nu": 40.0, "rho": -0.01700550593919275} | 40.0 | 0.0000 | 0.0000 | 6.9 |
| NCAAB | F2 | B1_CONST | clayton | {"theta": 0.02} | 0.02 | 0.0000 | 0.0000 | 0.8 |
| NCAAB | F2 | B1_CONST | gumbel | {"theta": 1.001} | 1.001 | 0.0000 | 0.0014 | 0.7 |
| NCAAB | F2 | PRIOR_FBQ457 | gaussian | {"rho": -0.016443904667698753} | -0.016443904667698753 | 0.0000 | 0.0000 | -1.5 |
| NCAAB | F2 | PRIOR_FBQ457 | student_t | {"nu": 40.0, "rho": -0.01733188181119315} | 40.0 | 0.0000 | 0.0000 | 7.3 |
| NCAAB | F2 | T2735U_NEW | gaussian | {"rho": -0.015664678035852263} | -0.015664678035852263 | 0.0000 | 0.0000 | -1.3 |
| NCAAB | F2 | T2735U_NEW | student_t | {"nu": 40.0, "rho": -0.016657237236499627} | 40.0 | 0.0000 | 0.0000 | 7.1 |
| NCAAB | F2 | FULL | gaussian | {"rho": -0.015688224573414282} | -0.015688224573414282 | 0.0000 | 0.0000 | -1.3 |
| NCAAB | F2 | FULL | student_t | {"nu": 40.0, "rho": -0.016720379833973825} | 40.0 | 0.0000 | 0.0000 | 7.2 |
| NCAAB | F2 | FULL | clayton | {"theta": 0.02} | 0.02 | 0.0000 | 0.0000 | 0.8 |
| NCAAB | F2 | FULL | gumbel | {"theta": 1.001} | 1.001 | 0.0000 | 0.0014 | 0.7 |
| NBA | F1 | B1_CONST | gaussian | {"rho": 0.016933777318989016} | 0.016933777318989016 | 0.0000 | 0.0000 | -0.2 |
| NBA | F1 | B1_CONST | student_t | {"nu": 40.0, "rho": 0.016523955172945123} | 40.0 | 0.0000 | 0.0000 | 1.5 |
| NBA | F1 | B1_CONST | clayton | {"theta": 0.029593975954519496} | 0.029593975954519496 | 0.0000 | 0.0000 | -0.4 |
| NBA | F1 | B1_CONST | gumbel | {"theta": 1.001} | 1.001 | 0.0000 | 0.0014 | 0.0 |
| NBA | F1 | PRIOR_FBQ457 | gaussian | {"rho": 0.020850286660174085} | 0.020850286660174085 | 0.0000 | 0.0000 | -0.3 |
| NBA | F1 | PRIOR_FBQ457 | student_t | {"nu": 40.0, "rho": 0.02031028010216832} | 40.0 | 0.0000 | 0.0000 | 1.4 |
| NBA | F1 | T2735U_NEW | gaussian | {"rho": 0.01935543652443935} | 0.01935543652443935 | 0.0000 | 0.0000 | -0.2 |
| NBA | F1 | T2735U_NEW | student_t | {"nu": 40.0, "rho": 0.018607674574062705} | 40.0 | 0.0000 | 0.0000 | 1.3 |
| NBA | F1 | FULL | gaussian | {"rho": 0.016879452224299842} | 0.016879452224299842 | 0.0000 | 0.0000 | -0.2 |
| NBA | F1 | FULL | student_t | {"nu": 40.0, "rho": 0.0164100859669888} | 40.0 | 0.0000 | 0.0000 | 1.3 |
| NBA | F1 | FULL | clayton | {"theta": 0.02810311249500092} | 0.02810311249500092 | 0.0000 | 0.0000 | -0.3 |
| NBA | F1 | FULL | gumbel | {"theta": 1.001} | 1.001 | 0.0000 | 0.0014 | 0.0 |
| NBA | F2 | B1_CONST | gaussian | {"rho": 0.008279703623303922} | 0.008279703623303922 | 0.0000 | 0.0000 | -0.1 |
| NBA | F2 | B1_CONST | student_t | {"nu": 40.0, "rho": 0.008112051812575167} | 40.0 | 0.0000 | 0.0000 | 2.1 |
| NBA | F2 | B1_CONST | clayton | {"theta": 0.02} | 0.02 | 0.0000 | 0.0000 | -0.2 |
| NBA | F2 | B1_CONST | gumbel | {"theta": 1.001} | 1.001 | 0.0000 | 0.0014 | 0.0 |
| NBA | F2 | PRIOR_FBQ457 | gaussian | {"rho": 0.008965888236272054} | 0.008965888236272054 | 0.0000 | 0.0000 | -0.1 |
| NBA | F2 | PRIOR_FBQ457 | student_t | {"nu": 40.0, "rho": 0.008751659035714314} | 40.0 | 0.0000 | 0.0000 | 2.0 |
| NBA | F2 | T2735U_NEW | gaussian | {"rho": 0.008748790494633483} | 0.008748790494633483 | 0.0000 | 0.0000 | -0.1 |
| NBA | F2 | T2735U_NEW | student_t | {"nu": 40.0, "rho": 0.008588931100992476} | 40.0 | 0.0000 | 0.0000 | 2.0 |
| NBA | F2 | FULL | gaussian | {"rho": 0.00988877724785391} | 0.00988877724785391 | 0.0000 | 0.0000 | -0.1 |
| NBA | F2 | FULL | student_t | {"nu": 40.0, "rho": 0.009766922562953523} | 40.0 | 0.0000 | 0.0000 | 2.0 |
| NBA | F2 | FULL | clayton | {"theta": 0.02} | 0.02 | 0.0000 | 0.0000 | -0.1 |
| NBA | F2 | FULL | gumbel | {"theta": 1.0020734569338694} | 1.0020734569338694 | 0.0000 | 0.0029 | -0.0 |

## 4. Historical OOS F1/F2 Pair-Copula Tests (vs B1_INDEP)
Best formally significant tests (gid cluster; all tests in JSON):
| id | delta | CI | q_BH | base_loss | model_loss |
|---|---|---|---|---|---|
| HIST|NCAAB|FBO_5_5|B1_GUMBEL|F1|brier|gid | 0.00001 | [4.449844586729638e-06, 1.1719227771707834e-05] | 0.0283 | 0.08196 | 0.08196 |
| HIST|NCAAB|FBO_2_5|B1_GUMBEL|F1|brier|gid | 0.00001 | [6.692538966165635e-06, 1.59314273080008e-05] | 0.0283 | 0.12980 | 0.12981 |
| HIST|NCAAB|FBO_2_5|B1_GUMBEL|F1|logloss|gid | 0.00004 | [2.316155684465e-05, 5.513558475326395e-05] | 0.0283 | 0.42896 | 0.42900 |
| HIST|NCAAB|FBO_5_5|B1_ST|F1|brier|gid | 0.00004 | [2.392961011073778e-05, 6.0955835487479976e-05] | 0.0283 | 0.08196 | 0.08200 |
| HIST|NCAAB|FBO_5_5|B1_GUMBEL|F1|logloss|gid | 0.00004 | [2.343177504599278e-05, 6.17107168255899e-05] | 0.0283 | 0.30342 | 0.30346 |
| HIST|NCAAB|FBO_2_5|B1_ST|F1|brier|gid | 0.00005 | [3.240957479085042e-05, 7.562475840060843e-05] | 0.0283 | 0.12980 | 0.12986 |
| HIST|NCAAB|FBO_5_5|B1_CLAYTON|F1|brier|gid | 0.00006 | [3.623356623750036e-05, 9.062083998142931e-05] | 0.0283 | 0.08196 | 0.08202 |
| HIST|NCAAB|FBO_2_5|B1_CLAYTON|F1|brier|gid | 0.00012 | [7.453485190724074e-05, 0.00016905400240743745] | 0.0283 | 0.12980 | 0.12992 |
| HIST|NCAAB|FBO_2_5|B1_ST|F1|logloss|gid | 0.00019 | [0.00011192498066384915, 0.0002611723667387308] | 0.0283 | 0.42896 | 0.42915 |
| HIST|NCAAB|FBO_5_5|B1_ST|F1|logloss|gid | 0.00022 | [0.000125470719586752, 0.0003196332648003227] | 0.0283 | 0.30342 | 0.30365 |
| HIST|NCAAB|FBO_5_5|B1_CLAYTON|F1|logloss|gid | 0.00033 | [0.00018950366375319373, 0.00047401959239013906] | 0.0283 | 0.30342 | 0.30376 |
| HIST|NBA|FBO_5_5|PRIOR_INDEP|F1|brier|gid | 0.00039 | [0.00015085491134482734, 0.0006347021417762645] | 0.0283 | 0.10382 | 0.10421 |
| HIST|NCAAB|FBO_2_5|B1_CLAYTON|F1|logloss|gid | 0.00042 | [0.0002565627182119493, 0.0005819716262572322] | 0.0283 | 0.42896 | 0.42939 |
| HIST|NBA|FBO_5_5|PRIOR_INDEP|F1|logloss|gid | 0.00178 | [0.0006834503917273463, 0.00291641323668215] | 0.0283 | 0.36227 | 0.36404 |
| HIST|NCAAB|FBO_5_5|PRIOR_ST|F2|logloss|gid | -0.00070 | [-0.0010697067277523997, -0.0003711568228475075] | 0.0283 | 0.30343 | 0.30273 |
| HIST|NBA|DGU_ALT|PRIOR_ST|F2|logloss|gid | -0.00064 | [-0.0010173255178725128, -0.0002639261699940703] | 0.0412 | 0.53526 | 0.53462 |
| HIST|NCAAB|DGU_ALT|B1_CLAYTON|F2|logloss|gid | -0.00045 | [-0.0006314183426487087, -0.00025973010261179933] | 0.0283 | 0.50373 | 0.50328 |
| HIST|NCAAB|FBO_2_5|PRIOR_ST|F2|logloss|gid | -0.00041 | [-0.0006427033007960636, -0.00016447099666943595] | 0.0283 | 0.43297 | 0.43256 |
| HIST|NBA|DGU_ALT|B1_ST|F2|logloss|gid | -0.00033 | [-0.0005374816802359894, -0.0001399091943471843] | 0.0412 | 0.53526 | 0.53493 |
| HIST|NCAAB|FBO_2_5|B1_ST|F2|logloss|gid | -0.00032 | [-0.0004894868866801797, -0.0001613121042550834] | 0.0283 | 0.43297 | 0.43264 |
| HIST|NCAAB|FBO_5_5|B1_ST|F2|logloss|gid | -0.00030 | [-0.0004487720175673912, -0.00014543869386993453] | 0.0283 | 0.30343 | 0.30314 |
| HIST|NBA|DGU_ALT|PRIOR_ST|F2|brier|gid | -0.00019 | [-0.0003071954390295484, -7.960519878908243e-05] | 0.0412 | 0.17470 | 0.17450 |
| HIST|NCAAB|DGU_ALT|B1_CLAYTON|F2|brier|gid | -0.00013 | [-0.00018320115361413923, -7.535072683793291e-05] | 0.0283 | 0.16114 | 0.16101 |
| HIST|NCAAB|FBO_5_5|PRIOR_ST|F2|brier|gid | -0.00013 | [-0.00019816429501531054, -6.694857294773835e-05] | 0.0283 | 0.08197 | 0.08184 |
| HIST|NCAAB|FBO_2_5|PRIOR_ST|F2|brier|gid | -0.00012 | [-0.00018277740545836267, -4.65730559319003e-05] | 0.0283 | 0.13148 | 0.13137 |
| HIST|NBA|DGU_ALT|B1_ST|F2|brier|gid | -0.00010 | [-0.00016189232193695739, -4.2140228768442205e-05] | 0.0412 | 0.17470 | 0.17460 |
| HIST|NCAAB|FBO_2_5|B1_ST|F2|brier|gid | -0.00009 | [-0.00014040807046569205, -4.6279997888363265e-05] | 0.0283 | 0.13148 | 0.13139 |
| HIST|NCAAB|FBO_5_5|B1_ST|F2|brier|gid | -0.00006 | [-8.421860182279941e-05, -2.7299849780062992e-05] | 0.0283 | 0.08197 | 0.08192 |
| HIST|NBA|DGU_ALT|B1_GUMBEL|F2|logloss|gid | -0.00006 | [-8.948613295302195e-05, -2.3873869237438958e-05] | 0.0412 | 0.53526 | 0.53521 |
| HIST|NCAAB|DGU_ALT|B1_GUMBEL|F2|logloss|gid | -0.00004 | [-5.270115935399136e-05, -2.2716117707172182e-05] | 0.0283 | 0.50373 | 0.50369 |

Matched F1&F2 hist specs: none

## 5. F3 Real-Ask Pair Pricing, Taker ROI & Maker Simulation
F3 pair panel summary:
| Sport | Cell | n pairs | n games | n dates | mean ask INDEP | hit | mean p_FULL_ST | mean p_B1_INDEP |
|---|---|---|---|---|---|---|---|---|
| NCAAB | FBO_2_5 | 655 | 655 | 19 | 0.175 | 0.162 | 0.163 | 0.165 |
| NCAAB | FBO_5_5 | 694 | 692 | 19 | 0.118 | 0.111 | 0.102 | 0.103 |
| NCAAB | DGU_0_0 | 751 | 741 | 19 | 0.255 | 0.257 | 0.247 | 0.250 |
| NCAAB | DGU_ALT | 475 | 475 | 19 | 0.176 | 0.189 | 0.163 | 0.165 |
| NCAAB | CLOSE_OVER | 704 | 701 | 19 | 0.223 | 0.224 | 0.217 | 0.214 |
| NCAAB | BLOWOUT_UNDER | 667 | 665 | 19 | 0.134 | 0.135 | 0.125 | 0.121 |
| NBA | FBO_2_5 | 104 | 104 | 16 | 0.198 | 0.202 | 0.198 | 0.196 |
| NBA | FBO_5_5 | 104 | 104 | 16 | 0.128 | 0.135 | 0.123 | 0.121 |
| NBA | DGU_0_0 | 104 | 104 | 16 | 0.256 | 0.279 | 0.252 | 0.250 |
| NBA | DGU_ALT | 82 | 82 | 16 | 0.198 | 0.256 | 0.200 | 0.198 |
| NBA | CLOSE_OVER | 104 | 104 | 16 | 0.231 | 0.269 | 0.224 | 0.226 |
| NBA | BLOWOUT_UNDER | 104 | 104 | 16 | 0.157 | 0.115 | 0.151 | 0.153 |

Best F3 taker/maker ROI tests (gid cluster, n>=20; full grid in JSON):
| id | roi | CI | q_BH | n | n_dates |
|---|---|---|---|---|---|
| MAKER|NBA|BLOWOUT_UNDER|B1_ST|bid+1c|all|gid | 0.7893889236825624 | [-0.38279983787574895, 2.144273432476938] | 0.6861697356449981 | 21 | 11 |
| MAKER|NBA|BLOWOUT_UNDER|FULL_ST|bid+1c|all|gid | 0.7893889236825624 | [-0.38279983787574895, 2.144273432476938] | 0.6861697356449981 | 21 | 11 |
| MAKER|NBA|BLOWOUT_UNDER|FULL_CLAYTON|bid+1c|all|gid | 0.7893889236825624 | [-0.38279983787574895, 2.144273432476938] | 0.6861697356449981 | 21 | 11 |
| MAKER|NBA|BLOWOUT_UNDER|FULL_GUMBEL|bid+1c|all|gid | 0.7893889236825624 | [-0.38279983787574895, 2.144273432476938] | 0.6861697356449981 | 21 | 11 |
| ROI|NCAAB|DGU_ALT|PRIOR_ST|INDEP_ASK|edge|gid | 0.7117791804857173 | [-0.25651444890053604, 1.7710447177510762] | 0.6226565039158742 | 30 | 15 |
| ROI|NCAAB|BLOWOUT_UNDER|FULL_CLAYTON|INDEP_ASK|edge|gid | 0.5670051397768585 | [-0.6512567752612028, 1.819749172397994] | 0.8037225329177092 | 27 | 14 |
| ROI|NCAAB|BLOWOUT_UNDER|FULL_GUMBEL|INDEP_ASK|edge|gid | 0.56378279057039 | [-0.40334875966310535, 1.574878278804243] | 0.7021898141838172 | 41 | 16 |
| MAKER|NCAAB|DGU_ALT|FULL_CLAYTON|bid+1c|edge|gid | 0.5226725949386364 | [-0.5940616162742467, 1.7172322905975317] | 0.7935603861989928 | 20 | 8 |
| MAKER|NBA|CLOSE_OVER|B1_ST|bid+1c|all|gid | 0.42224389451013844 | [-0.44102418977817065, 1.3064430288959727] | 0.7402241939528456 | 21 | 9 |
| MAKER|NBA|CLOSE_OVER|FULL_ST|bid+1c|all|gid | 0.42224389451013844 | [-0.44102418977817065, 1.3064430288959727] | 0.7402241939528456 | 21 | 9 |

- **Shadow maker diagnostic (Guardrail 3, 10 ET dates < 15):** ok=True, ncaab rows=3501, dates=10; leg cells={"NCAAB_ALL": {"n": 3501, "n_fill_bid": 452, "n_fill_1c": 817, "y_all": 0.5118537560696944, "y_fill_bid": 0.5530973451327433, "adverse_vs_all_bid": 0.041243589063048924, "roi_fill_bid": 0.06044538706256626, "ci_gid_bid": [-0.04638657193984927, 0.17150544959678804], "ci_date_bid": [-0.03644387491225752, 0.178298865982747], "y_fill_1c": 0.5214198286413708, "adverse_vs_all_1c": 0.00956607257167641, "roi_fill_1c": 0.013127853881278533, "ci_gid_1c": [-0.05896124836614268, 0.08201769776156001], "ci_date_1c": [-0.06213505091005093, 0.08970564211220702]}, "NCAAB_SPREAD": {"n": 1743, "n_fill_bid": 246, "n_fill_1c": 437, "y_all": 0.5134825014343086, "y_fill_bid": 0.6178861788617886, "adverse_vs_all_bid": 0.10440367742748002, "roi_fill_bid": 0.10666181288678556, "ci_gid_bid": [-0.02168217421780628, 0.23354739933514815], "ci_date_bid": [0.004915925300514663, 0.20425100786438635], "y_fill_1c": 0.5743
- **F3 full maker frontier (T-150.0 entry):** selected tickers=6037, quote history rows=11035, maker tests=184.

## 6. Frozen Evaluator / Blind Recompute
```json
{
  "frozen_eval": {
    "preds_rows": 4548,
    "variant": "F3_PAIR_FULL_ST_COPULA_ALL",
    "guidance": "F3 same-game alt-spread x alt-total pair rows; p_market=product of real Kalshi leg asks (independent combo proxy); p_model=FULL_ST copula; taker fee",
    "metrics": {
      "n": 4548,
      "brier": 0.14758959065804086,
      "brier_model": 0.14758959065804086,
      "brier_market": 0.14700501164687774,
      "brier_skill_vs_market": -0.0039765923937842285,
      "log_loss": 0.4684884118471343,
      "ece_10bin": 0.01037742731856108,
      "roi_pre_fee": -0.0051147961166808755,
      "roi_post_fee": -0.06368589606594202,
      "hit_rate": 0.18447669305189093,
      "p_value_roi_post_fee_le0": 0.9950024987506247
    }
  },
  "blind_recompute": {
    "result": "PROMOTE_OK",
    "tol": 0.01,
    "n_recomputed": 4548,
    "split": {
      "status": "CLEAN",
      "checks": [
        "dates parseable (2026-12-03 .. 2026-12-23)"
      ]
    },
    "comparisons": [
      {
        "claim_path": "n",
        "metric": "n",
        "claimed_raw": 4548,
        "claimed": 4548.0,
        "units": "count",
        "recomputed": 4548,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "brier",
        "metric": "brier",
        "claimed_raw": 0.14758959065804086,
        "claimed": 0.14758959065804086,
        "units": "fraction",
        "recomputed": 0.14758959065804086,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "log_loss",
        "metric": "log_loss",
        "claimed_raw": 0.4684884118471343,
        "claimed": 0.4684884118471343,
        "units": "fraction",
        "recomputed": 0.4684884118471343,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "roi_post_fee",
        "metric": "roi_post_fee",
        "claimed_raw": -0.06368589606594202,
        "claimed": -0.06368589606594202,
        "units": "fraction",
        "recomputed": -0.06368589606594202,
        "diff": 0.0,
        "status": "MATCH"
      }
    ],
    "blocks": [],
    "notes": [
      "split column 'split' has no recognizable train/test labels (labels seen: f3)"
    ],
    "recomputed": {
      "harness_version": "frozen_evaluator/1.0.0",
      "n": 4548,
      "columns_used": {
        "date": "date",
        "outcome": "outcome",
        "p_market": "p_market",
        "p_model": "p_model",
        "split": "split",
        "group": "gid"
      },
      "hit_rate": 0.18447669305189093,
      "hit_rate_wilson95": [
        0.17347191576473378,
        0.19601403273234572
      ],
      "prob_source": "p_model",
      "n_prob": 4548,
      "brier": 0.14758959065804086,
      "log_loss": 0.4684884118471343,
      "ece_10bin": 0.01037742731856108,
      "brier_model": 0.14758959065804086,
      "brier_market": 0.14700501164687774,
      "brier_skill_vs_market": -0.0039765923937842285,
      "log_loss_market": 0.46651706858393094,
      "stake": "flat_$1",
      "liquidity_default": "taker",
      "fee_series_default": "standard",
      "n_priced": 4548,
      "fees_total_usd": 284.5,
      "capital_pre_fee_usd": 4548.0,
      "pnl_pre_fee_usd": -23.26209273866462,
      "pnl_post_fee_usd": -307.76209273866493,
      "roi_pre_fee": -0.0051147961166808755,
      "roi_post_fee": -0.06368589606594202,
      "roi_one_contract_pre_fee": 0.004541749964410096,
      "roi_one_contract_post_fee": -0.07368223016689063,
      "roi_post_fee_boot95_row": [
        -0.12501583766375493,
        -0.0018358327337470353
      ],
      "p_value_roi_post_fee_le0_row": 0.977022977022977,
      "roi_post_fee_boot95_cluster": [
        -0.10968447040100934,
        -0.014695717705035001
      ],
      "cluster_col": "gid",
      "n_clusters": 855,
      "n_effective_cluster": 820.4801269337564,
      "p_value_roi_post_fee_le0": 0.995004995004995,
      "dates_unparseable": 0,
      "date_min": "2026-12-03 00:00:00+00:00",
      "date_max": "2026-12-23 00:00:00+00:00",
  
```

## 7. Gate Verdict & Limitations
- **EDGE=False**, **DEPLOYABLE_FIX=False**.
- Gates computed strictly from formal tests with BH q<=0.05 across all tests and B=2000 gid/ET-date clustered bootstrap.
- Historical F1/F2 use closing lines from cbb/ESPN (no fs_parlay_legs translated_main_fair rows); F3 uses real Kalshi single-leg asks and product-of-leg-asks / RFQ-tax combo proxies because direct same-game spread x total combo quotes are absent in quote_time_log.
- NCAAB F3 outcomes are derived from cbb box scores and validated against settled results.jsonl; NBA F3 outcomes come from box JSON scores (results.jsonl has no NBA game-line settlements).
- Maker full-panel simulation uses causal T-150 quote_time_log entry snapshots for selected pair tickers with strict min ask <= passive limit pre-tip and both-leg fill; shadow_sim.parquet covers only 10 dates and is a diagnostic, not a 15+ date gate arm.

## 8. Artifacts & Inputs
- Script: `research/freebuff_runs/fbq467_corr_sgp_alt_spread_total_student_t_copula.py`
- JSON: `research/freebuff_runs/fbq467_corr_sgp_alt_spread_total_student_t_copula.json`
- Report: `research/freebuff_runs/fbq467_corr_sgp_alt_spread_total_student_t_copula.md`
- Inputs: data/cbb/games.parquet, data/cbb/closing_lines.parquet, data/cbb/team_box_*.parquet; research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv; data/nba_factors/team_games.pkl; data/raw/nba_box/*.json; research/model_continuous/quote_time_log/log/*.parquet; research/forward_tracker/results.jsonl; research/freebuff_runs/fs_parlay_legs.parquet (audit only); research/freebuff_runs/fbq404_work/shadow_sim.parquet; maker_fill_simulator.py; frozen_evaluator.py; blind_recompute.py.

