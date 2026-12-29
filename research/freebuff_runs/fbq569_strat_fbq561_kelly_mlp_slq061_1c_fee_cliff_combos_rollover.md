# FBQ-569 — KELLY_MLP_MKT Routed Into the p>=0.83 1c-Fee Cliff, RFQ Combos, Rollovers & Maker Quotes

Generated: 2026-12-25 16:50:50 UTC | Seed: 5692026 | Bootstrap B=2000

## Verdict
- **DEPLOYABLE FIX**
- EDGE gate: `False`
- DEPLOYABLE FIX gate: `True`
- Historical strict B1-beating cells (both metrics/folds/clusters): `2`
  - `NBA_PROP_tpm|KELLY_MLP_MKT` (gid, date clusters; both Brier and log-loss; F1 & F2)
  - `POOLED_ALL|KELLY_MLP_MKT` (gid, date clusters; both Brier and log-loss; F1 & F2)
- NFL chronological expanding pass seasons: `[]`
- F3 positive net-fee taker/combo/rollover/maker ROIs passing 15-date + both-cluster gate: `[]`
- Maker AS reduction pass (>=15 ET dates): `[]` (shadow cache has 10 ET dates => diagnostic only)
- F3 calibration cells beating B1 Kalshi mid (q<=0.05, 15+ dates): `0`

## Data & Guardrails
- F3 coverage gate: pass=`True` (quote_time_log rows=2,958,020, unique tickers=65,478, game ET dates=24, results.jsonl rows=30,799, results settled=30,434, ET date range 2026-12-02..2026-12-24).
- `translated_main_fair` rows used in any claim: 0. Historical baseline B1_market_close is devigged real-vig closing book probability (NBA nv_over, NHL/NFL market_p, NCAAB/NFL closing lines fair_two). F3 uses real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded, Nov 28-29 excluded, ET slate_date from UTC).
- Historical panel rows=368056 over 11 seasons/15 groups; MKT features=40; model=KELLY_MLP_MKT (FBQ-561 identical seeds and training rows).
- F3 scored panel: rows=103419, tickers=53959, games=1032, ET dates=21 (2026-12-03..2026-12-24); outcome sources={'results_jsonl': 54026, 'box_scores': 19891, 'nba_box': 13101, 'cbb_games': 12223, 'nhl_box': 4178}.

## Fee Cliff Audit
- Fee formula `ceil(0.07*p*(1-p)*100)/100`: at p=0.82 fee=0.02, at p=0.83 fee=0.01; last 2c price=0.82, first 1c price=0.83; 1c cliff routing region p in [0.83, 0.95].
- RFQ empirical cuts from data/real_kalshi_combos.jsonl (pregame=215, sub25 n=31, Nov 28-29 excluded rows=17): median_sub25=1.1064, p25=0.9880, p75=1.2789, median_all=1.6005, h29=1.0854.

## F1/F2 Walk-Forward OOS vs B1_market_close
| fold | group | n | B1_brier | model_brier | dBrier | B1_LL | model_LL | dLL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | POOLED_ALL | 119894 | 0.2391 | 0.2391 | -5.400e-05 | 0.6695 | 0.6694 | -0.0001 |
| F1 | NBA_PROP_ast | 12604 | 0.2448 | 0.2446 | -0.0001 | 0.6826 | 0.6823 | -0.0003 |
| F1 | NBA_PROP_pts | 13120 | 0.2491 | 0.2490 | -0.0001 | 0.6913 | 0.6911 | -0.0002 |
| F1 | NBA_PROP_reb | 12936 | 0.2463 | 0.2462 | -7.000e-05 | 0.6857 | 0.6855 | -0.0001 |
| F1 | NBA_PROP_tpm | 11844 | 0.2384 | 0.2383 | -0.0001 | 0.6693 | 0.6690 | -0.0003 |
| F1 | NCAAB_GL_ML | 10926 | 0.1826 | 0.1826 | -1.500e-05 | 0.5405 | 0.5404 | -0.0001 |
| F1 | NCAAB_GL_SPREAD | 11524 | 0.2499 | 0.2499 | 0.0000 | 0.6929 | 0.6929 | 1.000e-06 |
| F1 | NCAAB_GL_TOTAL | 11524 | 0.2499 | 0.2499 | 2.200e-05 | 0.6929 | 0.6929 | 4.300e-05 |
| F1 | NFL_GL_ML | 570 | 0.2010 | 0.2009 | -7.800e-05 | 0.5892 | 0.5890 | -0.0002 |
| F1 | NFL_GL_SPREAD | 562 | 0.2509 | 0.2510 | 5.400e-05 | 0.6950 | 0.6951 | 0.0001 |
| F1 | NFL_GL_TOTAL | 564 | 0.2498 | 0.2499 | 3.500e-05 | 0.6928 | 0.6929 | 6.900e-05 |
| F1 | NFL_PROP_reception_yds | 13694 | 0.2460 | 0.2460 | 1.500e-05 | 0.6849 | 0.6850 | 3.700e-05 |
| F1 | NFL_PROP_receptions | 7316 | 0.2319 | 0.2319 | -0.0000 | 0.6560 | 0.6560 | 3.000e-06 |
| F1 | NFL_PROP_rush_yds | 6640 | 0.2422 | 0.2422 | -4.800e-05 | 0.6765 | 0.6764 | -0.0001 |
| F1 | NHL_PROP_points | 3020 | 0.2421 | 0.2421 | 3.900e-05 | 0.6769 | 0.6769 | 7.700e-05 |
| F1 | NHL_PROP_shots_on_goal | 3050 | 0.2463 | 0.2459 | -0.0004 | 0.6858 | 0.6850 | -0.0007 |
| F2 | POOLED_ALL | 118658 | 0.2409 | 0.2407 | -0.0001 | 0.6731 | 0.6729 | -0.0002 |
| F2 | NBA_PROP_ast | 11492 | 0.2447 | 0.2447 | -9.300e-05 | 0.6826 | 0.6824 | -0.0002 |
| F2 | NBA_PROP_pts | 12794 | 0.2495 | 0.2494 | -7.100e-05 | 0.6921 | 0.6920 | -0.0001 |
| F2 | NBA_PROP_reb | 12502 | 0.2466 | 0.2465 | -0.0001 | 0.6864 | 0.6861 | -0.0003 |
| F2 | NBA_PROP_tpm | 11162 | 0.2399 | 0.2396 | -0.0003 | 0.6726 | 0.6720 | -0.0006 |
| F2 | NCAAB_GL_ML | 10752 | 0.1832 | 0.1832 | -4.700e-05 | 0.5415 | 0.5413 | -0.0002 |
| F2 | NCAAB_GL_SPREAD | 11428 | 0.2500 | 0.2501 | 3.600e-05 | 0.6932 | 0.6933 | 7.100e-05 |
| F2 | NCAAB_GL_TOTAL | 11468 | 0.2500 | 0.2500 | -1.200e-05 | 0.6932 | 0.6932 | -2.400e-05 |
| F2 | NFL_GL_ML | 568 | 0.2109 | 0.2110 | 8.100e-05 | 0.6070 | 0.6071 | 7.900e-05 |
| F2 | NFL_GL_SPREAD | 568 | 0.2495 | 0.2495 | 3.100e-05 | 0.6922 | 0.6922 | 6.100e-05 |
| F2 | NFL_GL_TOTAL | 570 | 0.2502 | 0.2503 | 0.0001 | 0.6936 | 0.6938 | 0.0002 |
| F2 | NFL_PROP_reception_yds | 15648 | 0.2491 | 0.2490 | -0.0001 | 0.6914 | 0.6912 | -0.0002 |
| F2 | NFL_PROP_receptions | 5952 | 0.2414 | 0.2413 | -0.0001 | 0.6758 | 0.6756 | -0.0002 |
| F2 | NFL_PROP_rush_yds | 7568 | 0.2496 | 0.2495 | -7.500e-05 | 0.6924 | 0.6922 | -0.0001 |
| F2 | NHL_PROP_points | 3132 | 0.2393 | 0.2387 | -0.0007 | 0.6713 | 0.6699 | -0.0014 |
| F2 | NHL_PROP_shots_on_goal | 3054 | 0.2426 | 0.2425 | -0.0001 | 0.6781 | 0.6779 | -0.0003 |

## NFL Chronological Expanding WF (2020..2025)
| fold | n | base_brier | model_brier | dBrier | base_LL | model_LL | dLL |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NFL_EXP_2020 | 1602 | 0.2336 | 0.2335 | -0.0001 | 0.6580 | 0.6577 | -0.0003 |
| NFL_EXP_2021 | 1694 | 0.2387 | 0.2381 | -0.0006 | 0.6689 | 0.6677 | -0.0012 |
| NFL_EXP_2022 | 1674 | 0.2357 | 0.2354 | -0.0003 | 0.6624 | 0.6619 | -0.0005 |
| NFL_EXP_2023 | 1674 | 0.2393 | 0.2392 | -0.0001 | 0.6707 | 0.6704 | -0.0002 |
| NFL_EXP_2024 | 1696 | 0.2338 | 0.2342 | 0.0004 | 0.6587 | 0.6595 | 0.0008 |
| NFL_EXP_2025 | 1706 | 0.2369 | 0.2369 | -2.000e-06 | 0.6643 | 0.6643 | -3.000e-06 |

## F3 Real Kalshi Ask Calibration by Band (KELLY_MLP_MKT vs B1 Kalshi mid)
| cell | n | dates | B1_brier | model_brier | dBrier | B1_LL | model_LL | dLL | mean_ask | mean_fee |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | 103419 | 21 | 0.1612 | 0.1612 | 1.100e-05 | 0.4907 | 0.4907 | 1.600e-05 | 0.4887 | 0.0159 |
| LT_0.65 | 66928 | 21 | 0.1729 | 0.1729 | 1.200e-05 | 0.5159 | 0.5160 | 2.000e-05 | 0.3055 | 0.0167 |
| 0.65_0.82 | 16667 | 21 | 0.1913 | 0.1913 | 2.000e-05 | 0.5697 | 0.5697 | 4.100e-05 | 0.7369 | 0.0200 |
| 0.83_0.92_1c | 13582 | 21 | 0.1115 | 0.1115 | -1.000e-06 | 0.3807 | 0.3807 | -7.000e-06 | 0.8786 | 0.0100 |
| GE_0.83_1c | 19824 | 21 | 0.0963 | 0.0963 | -3.000e-06 | 0.3390 | 0.3390 | -1.700e-05 | 0.8984 | 0.0100 |

## F3 Taker Routing Arms (real Kalshi asks, exact ceil taker fees)
| arm | n | dates | hit | mean_ask | mean_fee | ROI | CI_gid | CI_date | p_two_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL_TAKER | 103419 | 21 | 0.4797 | 0.4887 | 0.0159 | -0.0493 | [-0.0499, -0.0488] | [-0.0503, -0.0485] | 0.0010 |
| LT_0.65\|ALL | 66928 | 21 | 0.2940 | 0.3055 | 0.0167 | -0.0875 | [-0.0973, -0.0770] | [-0.0979, -0.0775] | 0.0010 |
| LT_0.65\|EDGE0_pre | 1898 | 18 | 0.5358 | 0.5394 | 0.0200 | -0.0421 | [-0.0887, 0.0044] | [-0.0755, -0.0077] | 0.0210 |
| 0.65_0.82\|ALL | 16667 | 21 | 0.7371 | 0.7369 | 0.0200 | -0.0261 | [-0.0359, -0.0161] | [-0.0352, -0.0172] | 0.0010 |
| 0.65_0.82\|EDGE0_pre | 1343 | 18 | 0.6999 | 0.7228 | 0.0200 | -0.0577 | [-0.0919, -0.0231] | [-0.0855, -0.0342] | 0.0010 |
| 0.83_0.92_1c\|ALL | 13582 | 21 | 0.8711 | 0.8786 | 0.0100 | -0.0197 | [-0.0277, -0.0120] | [-0.0283, -0.0095] | 0.0010 |
| 0.83_0.92_1c\|EDGE0_pre | 29 | 11 | 0.8965 | 0.8300 | 0.0100 | 0.0673 | [-0.0699, 0.1905] | [-0.0420, 0.1905] | 0.2249 |
| GE_0.83_1c\|ALL | 19824 | 21 | 0.8903 | 0.8984 | 0.0100 | -0.0199 | [-0.0265, -0.0134] | [-0.0267, -0.0122] | 0.0010 |
| GE_0.83_1c\|EDGE0_pre | 29 | 11 | 0.8965 | 0.8300 | 0.0100 | 0.0673 | [-0.0649, 0.1905] | [-0.0399, 0.1905] | 0.2099 |
| LT_0.65\|EDGE1_pre | 0 | - | - | - | - | too_few | - | - | - |
| LT_0.65\|EDGE2_pre | 0 | - | - | - | - | too_few | - | - | - |
| 0.65_0.82\|EDGE1_pre | 0 | - | - | - | - | too_few | - | - | - |
| 0.65_0.82\|EDGE2_pre | 0 | - | - | - | - | too_few | - | - | - |
| 0.83_0.92_1c\|EDGE1_pre | 0 | - | - | - | - | too_few | - | - | - |
| 0.83_0.92_1c\|EDGE2_pre | 0 | - | - | - | - | too_few | - | - | - |
| GE_0.83_1c\|EDGE1_pre | 0 | - | - | - | - | too_few | - | - | - |
| GE_0.83_1c\|EDGE2_pre | 0 | - | - | - | - | too_few | - | - | - |
| GE_0.83_1c\|EDGE4_pre | 0 | - | - | - | - | too_few | - | - | - |
| GE_0.83_1c\|EDGE0_fee | 0 | - | - | - | - | too_few | - | - | - |
| GE_0.83_1c\|EDGE2_fee | 0 | - | - | - | - | too_few | - | - | - |
| PMODEL_GE_0.83_1c\|EDGE0_pre | 29 | 11 | 0.8965 | 0.8300 | 0.0100 | 0.0673 | [-0.0646, 0.1905] | [-0.0399, 0.1555] | 0.2259 |
| PMODEL_GE_0.83_1c\|EDGE1_pre | 0 | - | - | - | - | too_few | - | - | - |
| PMODEL_GE_0.83_1c\|EDGE2_pre | 0 | - | - | - | - | too_few | - | - | - |

## K=2-4 H29 RFQ Combos (strictly 1c-cliff pool Q, calibrated cuts)
| tag | K | scenario | n | dates | price | fee | win_rate | ROI(cost) | CI_date | p_two_date | ROI(ticket10) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q_EDGE0 | 2 | median_sub25 | 2000 | 7 | 0.7622 | 0.0200 | 0.8725 | 0.1154 | [-0.0743, 0.2784] | 0.2109 | 0.1083 |
| Q_EDGE0 | 2 | p25_sub25 | 2000 | 7 | 0.6807 | 0.0200 | 0.8725 | 0.2453 | [0.0100, 0.4272] | 0.0500 | 0.2406 |
| Q_EDGE0 | 2 | p75_sub25 | 2000 | 7 | 0.8810 | 0.0100 | 0.8725 | -0.0208 | [-0.2176, 0.1223] | 0.6947 | -0.0204 |
| Q_EDGE0 | 2 | median_all | 0 | - | - | - | - | - | - | - | - |
| Q_EDGE0 | 2 | h29_prior | 2000 | 7 | 0.7478 | 0.0200 | 0.8725 | 0.1364 | [-0.0580, 0.3025] | 0.2169 | 0.1362 |
| Q_EDGE0 | 3 | median_sub25 | 2000 | 3 | 0.6327 | 0.0200 | 0.8035 | 0.2311 | [-0.3706, 0.5322] | 0.5207 | 0.2263 |
| Q_EDGE0 | 3 | p25_sub25 | 2000 | 3 | 0.5649 | 0.0200 | 0.8035 | 0.3736 | [-0.2977, 0.7096] | 0.0810 | 0.3715 |
| Q_EDGE0 | 3 | p75_sub25 | 2000 | 3 | 0.7313 | 0.0200 | 0.8035 | 0.0695 | [-0.4532, 0.3311] | 0.5147 | 0.0679 |
| Q_EDGE0 | 3 | median_all | 2000 | 3 | 0.9152 | 0.0100 | 0.8035 | -0.1315 | [-0.5560, 0.0809] | 0.6217 | -0.1216 |
| Q_EDGE0 | 3 | h29_prior | 2000 | 3 | 0.6206 | 0.0200 | 0.8035 | 0.2542 | [-0.3588, 0.5609] | 0.5377 | 0.2443 |
| Q_EDGE0 | 4 | median_sub25 | 2000 | 1 | 0.5251 | 0.0200 | 0.2010 | -0.6313 | [NA, NA] | 1.0000 | -0.6194 |
| Q_EDGE0 | 4 | p25_sub25 | 2000 | 1 | 0.4689 | 0.0200 | 0.2010 | -0.5889 | [NA, NA] | 1.0000 | -0.5758 |
| Q_EDGE0 | 4 | p75_sub25 | 2000 | 1 | 0.6069 | 0.0200 | 0.2010 | -0.6794 | [NA, NA] | 1.0000 | -0.6389 |
| Q_EDGE0 | 4 | median_all | 2000 | 1 | 0.7596 | 0.0200 | 0.2010 | -0.7422 | [NA, NA] | 1.0000 | -0.6943 |
| Q_EDGE0 | 4 | h29_prior | 2000 | 1 | 0.5151 | 0.0200 | 0.2010 | -0.6244 | [NA, NA] | 1.0000 | -0.6014 |
| Q_EDGE1 | None | primary | 0 | - | - | - | - | - | - | - | - |

## 2-Stage Settlement-Gated Rollovers (strictly 1c-cliff pool Q)
| tag | K | n | dates | win_rate | mean_prod_ask | mean_fee | ROI | CI_date | p_two_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q_EDGE0 | 2 | 1500 | 10 | 0.8333 | 0.6889 | 0.0200 | 0.1666 | [-0.0214, 0.3190] | 0.0770 |
| Q_EDGE1 | 2 | 0 | - | - | - | - | - | - | - |

## Fill-Conditional Maker Simulation (shadow_sim.parquet; strict L=bid+1c)
- shadow_sim rows=9989, ET dates=10 (10 < 15-date F3 gate => diagnostic only), matched rows=9693, matched dates=10, matched games=433.
| arm | n | n_fill | fill_rate | y_all | y_fill | adv_vs_all | ROI_fill | CI_date_ROI | delta_AS_date | p_two_AS_date |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BASE_MATCHED | 9693 | 2488 | 0.2567 | 0.4929 | 0.5064 | 0.0135 | -0.0184 | [-0.0454, 0.0109] | - | - |
| ASK_GE_0.83_1c | 2149 | 536 | 0.2494 | 0.8860 | 0.8806 | -0.0054 | -0.0062 | [-0.0265, 0.0099] | -0.0081 | 0.5387 |
| ASK_GE_0.83_1c\|EDGE0_pre | 11 | 1 | 0.0909 | 1.0000 | 1.0000 | 0.0000 | 0.1494 | [0.1494, 0.1494] | -0.0135 | 0.0015 |
| ASK_GE_0.83_1c\|EDGE1_pre | 4 | - | - | - | - | - | too_few | - | - | - |
| ASK_GE_0.83_1c\|EDGE2_pre | 1 | - | - | - | - | - | too_few | - | - | - |
| PMODEL_GE_0.83_1c\|EDGE0_pre | 11 | 1 | 0.0909 | 1.0000 | 1.0000 | 0.0000 | 0.1494 | [0.1494, 0.1494] | -0.0135 | 0.0016 |
| ASK_GE_0.83_1c\|EDGE0_fee | 4 | - | - | - | - | - | too_few | - | - | - |

## Multiplicity, Frozen Evaluator & Artifacts
- Formal tests=232, BH q<=0.05=47, Holm p<=0.05=0, B=2000, clustering=game (gid) and ET slate_date.
- frozen_evaluator: status=ran, rows=103419, rc=0, metrics={"n": 103419, "brier": 0.161175155993858, "brier_model": 0.161175155993858, "brier_market": 0.1611645669557818, "brier_skill_vs_market": -6.570326391353021e-05, "log_loss": 0.4906960199591184, "log_loss_market": 0.4906800105675244, "ece_10bin": 0.0035314935815729817, "roi_pre_fee": -0.00017250913734144087, "roi_post_fee": -0.032429940298204736, "hit_rate": 0.4797184269815024, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute: {"result": "PROMOTE_OK", "rc": 0}
- Guardrails: `translated_main_fair` used=0; synthetic ask ROI claims=0; ET slate_date joins; Nov 28-29 excluded; real Kalshi asks; exact ceil fees; DNP excluded; read-only SQLite `?mode=ro` audit only; zero SQLite writes; zero live wiring; maker sim via maker_fill_simulator.py on `fbq404_work/shadow_sim.parquet`; temp prediction dumps deleted.
- Artifacts: `fbq569_strat_fbq561_kelly_mlp_slq061_1c_fee_cliff_combos_rollover.py`, `fbq569_strat_fbq561_kelly_mlp_slq061_1c_fee_cliff_combos_rollover.json`, `fbq569_strat_fbq561_kelly_mlp_slq061_1c_fee_cliff_combos_rollover.md`.
